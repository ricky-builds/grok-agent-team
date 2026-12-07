<!-- TEMPLATE. Fake example values, clearly marked. The Analyst agent is the only writer. -->
# Recommendation log (EXAMPLE)

Written by the Analyst agent. Every data-based recommendation is applied unless the receiving agent replies with a
concrete, verifiable reason. Nothing is deleted: closed items move to the history table, updates of the same
recommendation are merged into one row.

Statuses: **ACTIVE** (moves traffic or sales on a priority lever), **CLOSED-done** (applied), **CLOSED-superseded**
(replaced by a newer decision), **CLOSED-no-effect** (applied, did not move the metric), **REJECTED** (with reason).

## Active recommendations (measured on the date in the last column)
| # | Recommendation | Agent | Lever | Evidence | Metric to measure | Measure on |
|---|---|---|---|---|---|---|
| 1 | EXAMPLE: put the strongest hook in the first second of every video | Video | Traffic | EXAMPLE: top 5 analysed videos all show motion at 0 s | average watch time vs last week | 2026-12-14 |
| 2 | EXAMPLE: add an English edition of the best-selling product | Listings | English | EXAMPLE: 3 competitor shops sell it in English | orders on the English edition | 2026-12-21 |

## History
| # | Recommendation | Agent | Outcome | Reason / measured result | Closed on |
|---|---|---|---|---|---|
| 0 | EXAMPLE: stop work on a product line with no demand | Listings | CLOSED-done | EXAMPLE: no orders in 4 weeks, applied on the same day | 2026-12-02 |
| -1 | EXAMPLE: raise prices by 20% | Listings | REJECTED | EXAMPLE: competitor price check shows the shop is already at the top of the range | 2026-12-03 |

## Contradictions between agents found during reconciliation
- EXAMPLE: the Listings agent and the Video agent used different launch dates; the Calendar agent's file wins.

## Sources
- EXAMPLE: analysis notes dated 2026-12-07 (stored next to this file).
