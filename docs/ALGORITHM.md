# How FairCoil decides

One event has a fixed roster, fixed table capacities and the same separation rules in every round. A participant appears exactly once per round, including those taking a bye. A bye is **not** a table; it never causes a pairing, a short-table seat or a separation violation.

## Scorecard

For each person i, count byes Bᵢ and seats Sᵢ at tables smaller than the round's largest table. For each unordered pair (i,j), count in-event meetings Mᵢⱼ and prior weight Hᵢⱼ. Let C(x) = x(x−1)/2.

The three minimization criteria are compared **lexicographically** in this order:

1. `bye_penalty` = Σ C(Bᵢ). With a fixed total number of byes this minimizes their concentration.
2. `pair_penalty` = Σ [Hᵢⱼ Mᵢⱼ + C(Mᵢⱼ)]. Meeting for the fourth time with zero history adds 3, not 1. Prior weight 2 makes the first meeting cost 2 and the next one 3.
3. `short_table_penalty` = Σ C(Sᵢ). Smaller tables can mean fewer opportunities to meet people.

These are costs, **not** literal repeat counts. The other fields describe what happened:

| Metric | Definition |
|---|---|
| `prior_cost` | Σ Hᵢⱼ Mᵢⱼ, already included in `pair_penalty` |
| `pair_meetings` | Σ Mᵢⱼ; a table of four contributes six |
| `unique_pairs` | Number of distinct pairs seated together in this schedule |
| `new_pairs` | Unique pairs with zero prior weight |
| `repeat_meetings` | `pair_meetings − new_pairs`, including meetings with positive history |
| `max_pair_meetings` | Largest in-event pair count, or zero |
| `bye_spread` / `short_table_spread` | Maximum minus minimum count across participants |
| `by_person` | Per-ID byes, short table seats, and unique in-event partners regardless of history |

## Feasibility and optimization

**Circle.** For tables of two, no restricted pairs, zero effective history and zero or one bye, permute participants by seed, append a dummy for a bye, fix one position, rotate all others and match opposite slots. A complete cycle is N−1 rounds for an even roster or N for an odd one. Each real pair meets exactly once and the dummy assigns one bye to each person over an odd-roster cycle. Additional cycles repeat.

**General search.** Order participants by decreasing number of restrictions, using seeded tie breaks. Prefer resting people with fewer past byes. Use depth-first backtracking over feasible placements ordered by incremental costs. Equal-capacity empty tables are interchangeable, so only the first is tried. A bye slot remains distinct even when its capacity coincides with a table. Stop after finding a feasible seating. Then scan swaps in random order for up to three passes, accepting only feasible strict improvements of the current round's cost tuple.

Each full schedule is a separate attempt. Recompute the complete score and keep the best tuple, breaking ties by retaining the earlier result. Stop early at (0,0,0). A swap is local and future rounds are unknown, so a good result is **not a certificate of global optimality**. Increasing `attempts` keeps earlier attempts as a prefix for the same seed.

**Proof versus timeout.** If nobody can rest and a participant has too few permitted partners even for the smallest table, the event is infeasible. Otherwise, exhausting all legal placements in one round proves infeasibility because hard constraints do not change by round. Reaching `node_limit` without a first seating proves nothing: the command returns 4. Later rounds have a known fallback because a previous seating remains hard-feasible; their backtracking budget is capped at the smaller of 2,000 and `node_limit` before reusing a seating and attempting swaps. No preferred pairing or bye distribution is ever treated as a hard restriction.

**Costs.** The solver holds quadratic pair history; finding a feasible seating can be exponential even when symmetry is reduced. Each local pass scans O(N²) swaps and checks the affected tables. For large rosters, begin with few attempts before increasing the quality budget.

## Independent checks

`verify(event, schedule)` checks the format, title, seed, method selection, roster, capacities, full per-round assignments and every score. It rejects duplicated IDs, omitted people, wrong table sizes, bad byes, incompatible pairs and forged counts. It does **not** validate the RNG trace, prove authenticity, reconstruct the original input, or certify optimality. Events with different restrictions can legitimately accept the same schedule. Keep the original event file for audit.
