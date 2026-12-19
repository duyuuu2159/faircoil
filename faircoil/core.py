"""Input contract and validation. Internally people are numbered in roster order."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any
from unicodedata import category


class FairCoilError(ValueError):
    """Invalid input or an invalid schedule."""


class Impossible(FairCoilError):
    """A complete search or necessary condition excluded every seating."""


class SearchLimit(FairCoilError):
    """We ran out of search budget. Feasibility remains unknown."""


@dataclass(frozen=True)
class Person:
    id: str
    name: str


@dataclass(frozen=True)
class Event:
    title: str
    people: tuple[Person, ...]
    sizes: tuple[int, ...]
    rounds: int
    seed: int
    attempts: int
    node_limit: int
    forbidden: tuple[frozenset[int], ...]
    history: tuple[tuple[int, ...], ...]

    @property
    def off(self) -> int:
        return len(self.people) - sum(self.sizes)


def _integer(value: Any, label: str, low: int, high: int) -> int:
    if type(value) is not int or not low <= value <= high:
        raise FairCoilError(f"{label} must be an integer in [{low}, {high}]")
    return value


def _text(value: Any, label: str) -> str:
    if (
        not isinstance(value, str)
        or not 1 <= len(value) <= 100
        or value.strip() != value
        or any(category(c) in {"Cc", "Cs", "Zl", "Zp"} for c in value)
    ):
        raise FairCoilError(
            f"{label}: expected 1–100 characters, no edge whitespace or control characters"
        )
    return value


def _array(value: Any, label: str) -> list[Any]:
    if not isinstance(value, list):
        raise FairCoilError(f"{label} must be an array")
    return value


def _participant(value: Any, position: int) -> Person:
    field = f"participants[{position}]"
    if isinstance(value, str):
        name = _text(value, field)
        return Person(name, name)
    if not isinstance(value, dict) or set(value) != {"id", "name"}:
        raise FairCoilError(f"{field}: expected a name or an object with id and name")
    return Person(_text(value["id"], field + ".id"), _text(value["name"], field + ".name"))


def parse(data: Any) -> Event:
    """Parse a JSON-like object. Do not silently ignore unknown constraint keys."""
    if not isinstance(data, dict):
        raise FairCoilError("the event must be an object")
    keys = {
        "title",
        "participants",
        "group_size",
        "groups",
        "rounds",
        "byes",
        "seed",
        "attempts",
        "node_limit",
        "avoid",
        "history",
    }
    unknown = set(data) - keys
    if unknown:
        raise FairCoilError("unknown field(s): " + ", ".join(sorted(map(str, unknown))))
    roster = _array(data.get("participants"), "participants")
    n = len(roster)
    if not 1 <= n <= 120:
        raise FairCoilError("expected 1–120 participants")
    people = tuple(_participant(p, i) for i, p in enumerate(roster))
    lookup = {p.id: i for i, p in enumerate(people)}
    if len(lookup) != n:
        raise FairCoilError("participant IDs must be unique")
    active = n - _integer(data.get("byes", 0), "byes", 0, n - 1)
    if ("group_size" in data) == ("groups" in data):
        raise FairCoilError("provide exactly one of group_size or groups")
    if "group_size" in data:
        size = _integer(data["group_size"], "group_size", 1, 120)
        count = (active + size - 1) // size
    else:
        count = _integer(data["groups"], "groups", 1, active)
    base, larger = divmod(active, count)
    sizes = (base + 1,) * larger + (base,) * (count - larger)

    blocked: list[set[int]] = [set() for _ in people]
    prior = [[0] * n for _ in people]
    for key, width in (("avoid", 2), ("history", 3)):
        seen: set[tuple[int, int]] = set()
        for i, pair in enumerate(_array(data.get(key, []), key)):
            where = f"{key}[{i}]"
            if not isinstance(pair, list) or len(pair) != width:
                raise FairCoilError(f"{where}: expected an array of length {width}")
            a, b = (_text(x, where) for x in pair[:2])
            if a not in lookup or b not in lookup or a == b:
                raise FairCoilError(f"{where}: use two distinct, known participant IDs")
            x, y = sorted((lookup[a], lookup[b]))
            if (x, y) in seen:
                raise FairCoilError(f"{where}: duplicate unordered pair")
            seen.add((x, y))
            if key == "avoid":
                blocked[x].add(y)
                blocked[y].add(x)
            else:
                prior[x][y] = prior[y][x] = _integer(pair[2], where + " count", 0, 1_000_000)
    return Event(
        _text(data.get("title", "FairCoil"), "title"),
        people,
        sizes,
        _integer(data.get("rounds", 1), "rounds", 1, 100),
        _integer(data.get("seed", 0), "seed", -(2**31), 2**31 - 1),
        _integer(data.get("attempts", 8), "attempts", 1, 100),
        _integer(data.get("node_limit", 25_000), "node_limit", 1, 500_000),
        tuple(frozenset(row) for row in blocked),
        tuple(tuple(row) for row in prior),
    )
