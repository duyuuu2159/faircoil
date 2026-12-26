> **Development has moved.** [Open the maintained project](https://github.com/duyuuu2159/opensource-lab/tree/main/kits/faircoil). This repository preserves the original versions and history.

# FairCoil

[简体中文](README.zh-CN.md) · [Algorithm & scorecard](docs/ALGORITHM.md) · [Example event](examples/book-club.json)

**A seating plan people can actually follow.** Give FairCoil your roster, past pairings and people who cannot share a table. Get one schedule per round, cut-out route cards per person and a machine-checkable account of who met whom. Built for reading groups, classroom rotations and tabletop nights.

![Round one of the 14-person demonstration](docs/preview.png)

In the [included demo](docs/plan.json), 14 readers rotate through four rounds, with four tables of three and two byes each round. All 48 pair meetings are new, nobody sits out twice, and neither prohibited pair shares a table. Those are measured results for this input, not a general guarantee.

## Start offline

Add `--lang zh` after `plan` or `verify` for Chinese quality summaries and next steps on stderr. JSON and other exports stay unchanged. Exit 3 is proven infeasibility; 4 is an inconclusive search.

Python 3.10+, **no runtime dependencies**. Run from this checkout or install the wheel with `python -m pip install --no-deps path/to/file.whl`. No account, server, API key, or web fonts.

```console
python -m faircoil plan examples/book-club.json -o schedule.json
python -m faircoil plan examples/book-club.json -o schedule.md
python -m faircoil verify examples/book-club.json schedule.json
python -m faircoil plan examples/book-club.json -o tables.html
python -m faircoil plan examples/book-club.json -o seats.csv
```

Open [the sample HTML](docs/print.html) locally and print the round sheets; cut along the dotted lines on the route cards. Table numbers appear below each round label. **休** means a bye. This layout uses Chinese and English labels, with system fonts. Large rosters or long names can span pages.

- `-o` creates **new files only**; choose a new path to rerun. Format follows the extension, or use `--format json|csv|html|markdown`. `.md` and `.markdown` both work. Without `-o`, JSON goes to stdout by default. Use `-` in place of one input to read stdin.
- JSON is the lossless interchange format. The [CSV](docs/assignments.csv) has one row per participant per round, UTF-8 BOM on disk, and an apostrophe before ID/name values beginning with common spreadsheet formula markers. Import columns as text for fidelity.
- Markdown is a compact chat/issue-friendly round table, with the seed and pair-quality counts. Duplicate display names include their IDs. Names and titles are escaped for Markdown tables; the output still contains personal data, so check it before sharing.
- HTML is a standalone, escaped, script-free document. It shows IDs to distinguish identical display names. Outputs still contain personal data: share them carefully. The original avoid list and historical weights are not embedded in exports.
- Fix the roster order, seed, event settings, Python version and FairCoil version for reproducibility. Override `--seed` on both commands when comparing candidates.

## Describe your event

```json
{
  "title": "Thursday exchange",
  "participants": [{"id":"p01","name":"林夏"}, "Mina", "Ari", "Bea", "Jo"],
  "rounds": 3,
  "group_size": 2,
  "byes": 1,
  "seed": 42,
  "avoid": [["p01","Ari"]],
  "history": [["Jo","Mina",3]]
}
```

| Field | Meaning |
|---|---|
| `participants` | 1–120 names or `{"id":"unique","name":"display"}`. Plain names double as IDs. Text fields are 1–100 characters; no edge whitespace or control characters. |
| `groups` or `group_size` | Exactly one. A table count, or a maximum size from 1 to 120. Tables are nonempty and differ in size by at most one. Ten people with maximum size four become 4/3/3. Singletons are allowed; use explicit byes when needed. |
| `rounds` / `byes` | 1–100 rounds (default 1). 0 to roster size minus one rest slots **per round** (default 0). |
| `avoid` | Hard separation, expressed as ID pairs. Resting together is not a meeting. |
| `history` | `[id,id,weight]` rows, where weight is 0–1,000,000 prior meetings or equivalent penalty units. Each list rejects duplicate unordered pairs. |
| `seed` / `attempts` | Signed 32-bit seed (0); 1–100 candidate schedules (8). Larger searches can be much slower. |
| `node_limit` | 1–500,000 nodes (25,000) for the initial feasibility search, not a wall-clock timeout. |

## Inspect the trade-offs

For unblocked pairs with zero historical costs and at most one bye, the [circle construction](examples/round-robin.json) covers every pair once per cycle. All other plans use **heuristics**. Among candidates, FairCoil minimizes repeated byes first, then weighted pair collisions, then repeated smaller-table seats. Hard constraints can limit fairness. No global optimality claim is made.

`verify` checks the event header, each round's coverage, constraints and all scores without rerunning the solver. It does not authenticate the file or prove how it was created. [Read the exact metrics](docs/ALGORITHM.md).

| Exit | Meaning |
|---|---|
| 0 | Created or verified successfully |
| 2 | Malformed input, failed audit, or file error |
| 3 | Proven impossible, e.g. [three mutually incompatible readers at two tables](examples/impossible.json) |
| 4 | Search budget spent before finding a solution: **feasibility unknown**. Increase `node_limit` or change the seed. |

## Python API

```python
from faircoil import parse, solve, verify
from faircoil.export import as_html, as_markdown

event = parse({"participants": ["Jo", "Lea", "Kai", "Rin"], "groups": 2, "rounds": 3})
schedule = solve(event)
assert verify(event, schedule)["unique_pairs"] == 6
html = as_html(schedule)
markdown = as_markdown(schedule)
```

## Contribute

Run `python -m unittest discover -s tests -v`. The suite checks small instances against an exhaustive reference, seeded properties, CLI exits, output safety and the sample documents. Optional development checks: `ruff check faircoil tests`, `ruff format --check faircoil tests`, `mypy faircoil` and `python -m build --wheel` after installing those tools. CI is configured for Python 3.10, 3.12 and 3.14 on Windows and Ubuntu. [MIT license](LICENSE).
