"""Constraint, quality and independent exhaustive-reference checks."""

from itertools import combinations, permutations
from math import comb
from random import Random
from unittest import TestCase

from faircoil import FairCoilError, Impossible, SearchLimit, parse, solve, verify
from faircoil.audit import assess


def event(n=8, **kwargs):
    return parse({"participants": list(map(str, range(n))), "groups": 2, **kwargs})


class ValidationTests(TestCase):
    def test_malformed_events(self):
        for invalid in (
            None,
            [],
            {},
            {"participants": [], "groups": 1},
            {"participants": ["A"], "groups": 1, "group_size": 2},
            {"participants": ["A"]},
        ):
            with self.subTest(value=invalid), self.assertRaises(FairCoilError):
                parse(invalid)

    def test_malformed_rosters(self):
        for roster in (
            "ab",
            [""],
            ["\u0000"],
            [" A"],
            [None],
            ["A", "A"],
            [5],
            [{}],
            [{"id": False, "name": "x"}],
            [{"id": "a", "name": []}],
            ["a", {"id": "a", "name": "b"}],
            ["\ud800"],
            ["a" * 101],
            list(map(str, range(121))),
        ):
            with self.subTest(roster=roster), self.assertRaises(FairCoilError):
                event(participants=roster)

    def test_bad_numbers_and_unknown_fields(self):
        for field, value in (
            ("rounds", True),
            ("seed", 3.0),
            ("byes", 8),
            ("byes", -1),
            ("groups", 0),
            ("groups", 9),
            ("rounds", 101),
            ("attempts", 0),
            ("node_limit", None),
            ("seed", 2**31),
            ("avoid_pairs", []),
        ):
            with self.subTest(field=field, value=value), self.assertRaises(FairCoilError):
                event(**{field: value})

    def test_malformed_pairs(self):
        for avoid in (
            "ab",
            ["01"],
            [["0", "0"]],
            [["0", "1"], ["1", "0"]],
            [["0", "8"]],
            [["0", "1", 2]],
        ):
            with self.subTest(avoid=avoid), self.assertRaises(FairCoilError):
                event(avoid=avoid)
        for history in (
            [["0", "1"]],
            [["0", "1", True]],
            [["0", "1", -1]],
            [["0", "1", 1], ["1", "0", 2]],
            [["0", "1", 1.2]],
        ):
            with self.subTest(history=history), self.assertRaises(FairCoilError):
                event(history=history)


class SolverTests(TestCase):
    def test_max_table_size_balances_remainder(self):
        e = parse({"participants": list("abcdefghij"), "group_size": 4})
        self.assertEqual(e.sizes, (4, 3, 3))
        self.assertEqual(event(11, byes=2, groups=4).sizes, (3, 2, 2, 2))

    def test_single_participant(self):
        e = event(1, groups=1, rounds=3)
        result = solve(e)
        self.assertEqual(verify(e, result)["pair_meetings"], 0)
        self.assertEqual(result["rounds"][0], {"groups": [["0"]], "byes": []})

    def test_pair_cycles_all_sizes(self):
        for n in range(2, 25):
            e = event(n, groups=n // 2, byes=n % 2, rounds=n - 1 + n % 2)
            doc = solve(e)
            self.assertEqual(doc["method"], "circle")
            q = verify(e, doc)
            self.assertEqual(q["unique_pairs"], comb(n, 2))
            self.assertEqual(q["repeat_meetings"], 0)
            self.assertEqual(q["bye_spread"], 0)

    def test_pair_cycle_wrap(self):
        e = event(5, byes=1, rounds=10)
        q = verify(e, solve(e))
        self.assertEqual(
            (q["pair_meetings"], q["unique_pairs"], q["max_pair_meetings"]), (20, 10, 2)
        )
        self.assertEqual(q["pair_penalty"], 10)
        self.assertEqual(q["bye_penalty"], 5)

    def test_same_seed_reproducibility(self):
        e = event(13, rounds=5, byes=1, groups=4, seed=-40, avoid=[["0", "2"]])
        self.assertEqual(solve(e), solve(e))

    def test_extra_attempts_cannot_worsen_objective(self):
        kwargs = {"groups": 3, "rounds": 7, "byes": 2, "avoid": [["0", "1"], ["2", "3"]]}
        scores = [solve(event(13, attempts=a, **kwargs))["quality"] for a in (1, 4)]
        keys = ("bye_penalty", "pair_penalty", "short_table_penalty")
        self.assertLessEqual(tuple(scores[1][k] for k in keys), tuple(scores[0][k] for k in keys))

    def test_weighted_history(self):
        e = event(4, history=[["0", "1", 90], ["2", "3", 10]])
        doc = solve(e)
        self.assertEqual(doc["method"], "heuristic")
        self.assertEqual(verify(e, doc)["pair_penalty"], 0)

    def test_unavoidable_weight_is_counted_each_round(self):
        e = event(2, groups=1, rounds=4, history=[["1", "0", 3]])
        q = verify(e, solve(e))
        self.assertEqual(q["prior_cost"], 12)
        self.assertEqual(q["pair_penalty"], 12 + 6)
        self.assertEqual(q["repeat_meetings"], 4)
        self.assertEqual(q["new_pairs"], 0)

    def test_avoid_with_single_table_can_use_byes(self):
        e = event(4, groups=1, byes=1, rounds=6, avoid=[["0", "1"]])
        doc = solve(e)
        verify(e, doc)
        self.assertTrue(all(r["byes"][0] in {"0", "1"} for r in doc["rounds"]))

    def test_avoid_does_not_apply_to_byes(self):
        e = event(3, groups=1, byes=2, rounds=3, avoid=[["0", "1"], ["1", "2"], ["2", "0"]])
        self.assertEqual(verify(e, solve(e))["bye_spread"], 0)

    def test_impossible_by_degree(self):
        with self.assertRaisesRegex(Impossible, "too few"):
            solve(event(3, groups=1, avoid=[["0", "1"]]))

    def test_impossible_by_exhaustion(self):
        with self.assertRaisesRegex(Impossible, "exhausted"):
            solve(event(6, avoid=[["0", "1"], ["1", "2"], ["0", "2"]]))

    def test_limit_is_not_proof(self):
        with self.assertRaisesRegex(SearchLimit, "unknown"):
            solve(event(7, node_limit=1))

    def test_small_instances_against_brute_force(self):
        rng = Random(4201)
        for trial in range(100):
            n = rng.randrange(3, 8)
            byes = rng.randrange(0, 3)
            groups = rng.randint(1, n - byes)
            ids = list(map(str, range(n)))
            avoid = [list(pair) for pair in combinations(ids, 2) if rng.random() < 0.43]
            e = event(n, groups=groups, byes=byes, avoid=avoid, attempts=1, seed=trial)
            slots = [t for t, size in enumerate(e.sizes) for _ in range(size)] + [-1] * byes

            def legal(order, slots=slots, avoid=avoid):
                table = dict(zip(order, slots, strict=True))
                return all(table[a] == -1 or table[a] != table[b] for a, b in avoid)

            expected = any(legal(order) for order in permutations(ids))
            with self.subTest(trial=trial, expected=expected):
                if expected:
                    verify(e, solve(e))
                else:
                    with self.assertRaises(Impossible):
                        solve(e)

    def test_random_balanced_rosters(self):
        rng = Random(88)
        for trial in range(60):
            n = rng.randrange(1, 25)
            off = rng.randrange(n)
            size = rng.randint(1, n - off)
            rounds = rng.randint(1, 8)
            e = event(n, groups=size, byes=off, rounds=rounds, seed=trial, attempts=2)
            doc = solve(e)
            score = verify(e, doc)
            self.assertLessEqual(score["bye_spread"], 1)
            self.assertEqual(score["pair_meetings"], rounds * sum(comb(s, 2) for s in e.sizes))
            self.assertEqual(sum(p["byes"] for p in score["by_person"].values()), off * rounds)
            for row in doc["rounds"]:
                flat = [pid for group in row["groups"] for pid in group] + row["byes"]
                self.assertCountEqual(flat, list(map(str, range(n))))


class AuditTests(TestCase):
    def test_catches_violations(self):
        e = event(4, avoid=[["0", "1"]])
        for bad in (
            [],
            [{}],
            [{"groups": [["0", "1"], ["2", "3"]], "byes": []}],
            [{"groups": [["0", "2"], ["1", "2"]], "byes": []}],
            [{"groups": [["1", "2"], ["0", "x"]], "byes": []}],
            [{"groups": [["1", "2"], ["0", "3"]], "byes": ["3"]}],
            [{"groups": [["1"], ["0", "2", "3"]], "byes": []}],
        ):
            with self.subTest(bad=bad), self.assertRaises(FairCoilError):
                assess(e, bad)

    def test_rejects_wrong_header(self):
        e = event()
        result = solve(e)
        for field, value in (
            ("seed", False),
            ("method", "exact"),
            ("participants", {}),
            ("extra", 0),
        ):
            with self.subTest(field=field), self.assertRaises(FairCoilError):
                verify(e, {**result, field: value})

    def test_rejects_forged_metrics(self):
        e = event()
        result = solve(e)
        for value in (True, 0.0, -1):
            result["quality"]["bye_penalty"] = value
            with self.assertRaisesRegex(FairCoilError, "quality"):
                verify(e, result)
