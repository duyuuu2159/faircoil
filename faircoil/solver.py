"""One-round feasibility by bounded backtracking; diversity by multi-start local search."""

from __future__ import annotations

from itertools import combinations
from random import Random
from typing import Any

from .audit import assess, header
from .core import Event, Impossible, SearchLimit

# The last bucket always contains byes, including when it is empty.
Row = list[list[int]]
Record = dict[str, list[Any]]


def _record(event: Event, row: Row) -> Record:
    members = [[event.people[i].id for i in sorted(group)] for group in row]
    return {"groups": members[:-1], "byes": members[-1]}


def _circle(event: Event, rng: Random) -> list[Record]:
    players = list(range(len(event.people)))
    rng.shuffle(players)
    if event.off:
        players.append(-1)
    records = []
    for _ in range(event.rounds):
        groups: Row = []
        resting: list[int] = []
        for i in range(len(players) // 2):
            a, b = players[i], players[-1 - i]
            if min(a, b) == -1:
                resting.append(max(a, b))
            else:
                groups.append([a, b])
        records.append(_record(event, [*groups, resting]))
        players = [players[0], players[-1], *players[1:-1]]
    return records


def _seat(
    event: Event,
    counts: list[list[int]],
    byes: list[int],
    short: list[int],
    rng: Random,
    budget: int,
) -> Row:
    caps = (*event.sizes, event.off)
    off = len(event.sizes)
    row: Row = [[] for _ in caps]
    order = list(range(len(event.people)))
    rng.shuffle(order)
    preferred = set(sorted(order, key=byes.__getitem__)[: event.off])
    order.sort(key=lambda i: -len(event.forbidden[i]))
    visited = 0

    def visit(index: int) -> bool:
        nonlocal visited
        if index == len(order):
            return True
        if visited >= budget:
            raise SearchLimit(
                f"node_limit={budget} reached; feasibility unknown. "
                "Increase node_limit or try a different seed."
            )
        visited += 1
        person = order[index]
        options: list[tuple[int, int, int, float, int]] = []
        empty: set[int] = set()
        for t, group in enumerate(row):
            if len(group) == caps[t]:
                continue
            if t == off:
                options.append((int(person not in preferred), 0, 0, rng.random(), t))
                continue
            # Empty tables of the same capacity are interchangeable: this
            # symmetry reduction preserves all hard-feasibility outcomes.
            if not group:
                if caps[t] in empty:
                    continue
                empty.add(caps[t])
            if not event.forbidden[person].isdisjoint(group):
                continue
            cost = sum(counts[person][other] for other in group)
            small = short[person] if caps[t] < caps[0] else 0
            options.append((int(person in preferred), cost, small, rng.random(), t))
        for *_, table in sorted(options):
            row[table].append(person)
            if visit(index + 1):
                return True
            row[table].pop()
        return False

    if not visit(0):
        raise Impossible(
            f"no seating fits table sizes {event.sizes}, {event.off} byes and avoid pairs "
            f"(exhausted all placements, {visited} search nodes)"
        )
    return row


def _improve(
    event: Event, row: Row, counts: list[list[int]], byes: list[int], short: list[int], rng: Random
) -> None:
    """Accept only feasible swaps that strictly improve the current round."""
    off = len(row) - 1
    small = [int(len(group) < event.sizes[0]) for group in row[:-1]] + [0]
    positions = [(t, k) for t, group in enumerate(row) for k in range(len(group))]

    def delta(group: list[int], old: int, new: int) -> int | None:
        cost = 0
        for p in group:
            if p == old:
                continue
            if p in event.forbidden[new]:
                return None
            cost += counts[new][p] - counts[old][p]
        return cost

    for _ in range(3):
        changed = False
        rng.shuffle(positions)
        for (t, i), (u, j) in combinations(positions, 2):
            if t == u:
                continue
            x, y = row[t][i], row[u][j]
            bye_delta = (int(t == off) - int(u == off)) * (byes[y] - byes[x])
            if bye_delta > 0:
                continue
            left = 0 if t == off else delta(row[t], x, y)
            if left is None:
                continue
            right = 0 if u == off else delta(row[u], y, x)
            if right is None:
                continue
            short_delta = (small[t] - small[u]) * (short[y] - short[x])
            if (bye_delta, left + right, short_delta) < (0, 0, 0):
                row[t][i], row[u][j] = y, x
                changed = True
        if not changed:
            break


def _search(event: Event, rng: Random) -> tuple[list[Record], dict[str, Any]]:
    if not event.off:
        for i, block in enumerate(event.forbidden):
            if len(event.people) - len(block) < event.sizes[-1]:
                raise Impossible(
                    f"{event.people[i].id} has too few allowed partners for "
                    f"the smallest table of {event.sizes[-1]}"
                )
    best: tuple[int, int, int] | None = None
    records: list[Record] = []
    quality: dict[str, Any] = {}
    witness: Row | None = None
    for _ in range(event.attempts):
        counts = [list(x) for x in event.history]
        byes = [0] * len(counts)
        short = byes.copy()
        candidate: list[Record] = []
        for _round in range(event.rounds):
            # Every round has identical hard constraints. A previous witness
            # is therefore safe if a later randomized search runs out of room.
            budget = event.node_limit if witness is None else min(2000, event.node_limit)
            try:
                row = _seat(event, counts, byes, short, rng, budget)
            except SearchLimit:
                if witness is None:
                    raise
                row = [g.copy() for g in witness]
            _improve(event, row, counts, byes, short, rng)
            witness = row
            candidate.append(_record(event, row))
            for p in row[-1]:
                byes[p] += 1
            for group in row[:-1]:
                if len(group) < event.sizes[0]:
                    for p in group:
                        short[p] += 1
                for a, b in combinations(group, 2):
                    counts[a][b] += 1
                    counts[b][a] += 1
        score = assess(event, candidate)
        key = (score["bye_penalty"], score["pair_penalty"], score["short_table_penalty"])
        if best is None or key < best:
            best, records, quality = key, candidate, score
        if best == (0, 0, 0):
            break
    return records, quality


def solve(event: Event) -> dict[str, Any]:
    """Construct a schedule from a parsed event, without using global RNG state."""
    document = header(event)
    rng = Random(event.seed & 0xFFFFFFFF)
    if document["method"] == "circle":
        records = _circle(event, rng)
        quality = assess(event, records)
    else:
        records, quality = _search(event, rng)
    return {**document, "rounds": records, "quality": quality}
