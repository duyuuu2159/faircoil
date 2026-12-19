"""Recompute assignment validity and quality; no solver state or scores are trusted."""

from __future__ import annotations

from collections import Counter
from itertools import combinations
from typing import Any

from .core import Event, FairCoilError


def _pairs(n: int) -> int:
    return n * (n - 1) // 2


def assess(event: Event, rounds: Any) -> dict[str, Any]:
    if not isinstance(rounds, list) or len(rounds) != event.rounds:
        raise FairCoilError(f"expected {event.rounds} rounds")
    roster = {p.id: i for i, p in enumerate(event.people)}
    byes = [0] * len(roster)
    short = byes.copy()
    together: Counter[tuple[int, int]] = Counter()
    met: list[set[int]] = [set() for _ in roster]
    for number, row in enumerate(rounds, 1):
        where = f"round {number}"
        if not isinstance(row, dict) or set(row) != {"groups", "byes"}:
            raise FairCoilError(f"{where}: expected groups and byes")
        groups = row["groups"]
        if not isinstance(groups, list) or len(groups) != len(event.sizes):
            raise FairCoilError(f"{where}: wrong table count")
        seen: set[str] = set()
        for table, (members, size) in enumerate(
            zip([*groups, row["byes"]], (*event.sizes, event.off), strict=True), 1
        ):
            if not isinstance(members, list) or len(members) != size:
                raise FairCoilError(f"{where}, slot {table}: expected {size} members")
            for pid in members:
                if not isinstance(pid, str) or pid not in roster or pid in seen:
                    raise FairCoilError(f"{where}, slot {table}: repeated or unknown participant")
                seen.add(pid)
            people = [roster[x] for x in members]
            if table > len(groups):
                for x in people:
                    byes[x] += 1
                continue
            if size < event.sizes[0]:
                for x in people:
                    short[x] += 1
            for a, b in combinations(sorted(people), 2):
                if b in event.forbidden[a]:
                    raise FairCoilError(f"{where}, table {table}: violates avoid")
                together[a, b] += 1
                met[a].add(b)
                met[b].add(a)
        if len(seen) != len(roster):
            raise FairCoilError(f"{where}: incomplete roster")
    prior_cost = sum(event.history[a][b] * count for (a, b), count in together.items())
    meetings = sum(together.values())
    new = sum(event.history[a][b] == 0 for a, b in together)
    return {
        "bye_penalty": sum(map(_pairs, byes)),
        "pair_penalty": prior_cost + sum(map(_pairs, together.values())),
        "short_table_penalty": sum(map(_pairs, short)),
        "prior_cost": prior_cost,
        "pair_meetings": meetings,
        "unique_pairs": len(together),
        "new_pairs": new,
        "repeat_meetings": meetings - new,
        "max_pair_meetings": max(together.values(), default=0),
        "bye_spread": max(byes) - min(byes),
        "short_table_spread": max(short) - min(short),
        "by_person": {
            pid: {"byes": byes[i], "short_tables": short[i], "distinct_partners": len(met[i])}
            for pid, i in roster.items()
        },
    }


def _matches(expected: Any, actual: Any) -> bool:
    """JSON booleans and floats must not impersonate integer scores or seeds."""
    if type(expected) is not type(actual):
        return False
    if isinstance(expected, dict):
        return expected.keys() == actual.keys() and all(
            _matches(v, actual[k]) for k, v in expected.items()
        )
    if isinstance(expected, list):
        return len(expected) == len(actual) and all(
            _matches(a, b) for a, b in zip(expected, actual, strict=True)
        )
    return bool(expected == actual)


def header(event: Event) -> dict[str, Any]:
    paired = event.off <= 1 and event.sizes[0] == event.sizes[-1] == 2
    unconstrained = not any(event.forbidden) and not any(map(any, event.history))
    return {
        "format": "faircoil.plan.v1",
        "title": event.title,
        "seed": event.seed,
        "method": "circle" if paired and unconstrained else "heuristic",
        "participants": {p.id: p.name for p in event.people},
        "table_sizes": list(event.sizes),
    }


def verify(event: Event, document: Any) -> dict[str, Any]:
    """Check the event header, constraints and reported metrics, not provenance or optimality."""
    expected = header(event)
    if not isinstance(document, dict) or set(document) != set(expected) | {"rounds", "quality"}:
        raise FairCoilError("invalid plan fields")
    for field, value in expected.items():
        if not _matches(value, document[field]):
            raise FairCoilError(f"plan does not match event field {field}")
    scores = assess(event, document["rounds"])
    if not _matches(scores, document["quality"]):
        raise FairCoilError("plan quality does not match recomputed metrics")
    return scores
