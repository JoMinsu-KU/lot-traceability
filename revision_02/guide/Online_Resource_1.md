# Online Resource 1 · Supplementary analyses

**Which empty-tray records suffice to trace lots in serial assembly with unequal batch sizes?**

Minsu Jo and Namhyun Yoo (joint first authors), Beomseok Kim and Jinhong Yang. Jinhong Yang is the corresponding author.

Paths start at the archive root. The README gives affiliations, software, input versions, reuse terms and replay instructions. The directory numbers denote successive analyses of the same study.

## S1. Reading the released stator record

The six rows in revision_02/method/admissions.csv contain two alternative event times in seconds. Pick rank, order and time in picks.csv define withdrawals. Exclude reference_cup and local_piece from the observer's data. These variables and remaining.csv serve only to score the reconstruction. The anonymous tokens account for all 300 pieces. The released times permit a new timing analysis but cannot authenticate the unreleased controller files.

Use revision_02/demo/stator.html offline to examine alternatives. We analysed 960 clock settings with an unbounded tray and 52 capacities with order information alone. The 32 subsets at each setting give 32,384 views of one run. We did not vary both clock resolution and capacity simultaneously.

In revision_02/cross, a digit identifies the cup **about to open**. In the original schedule files, cut h comes **after** cup h. Thus 235 means cuts 1, 2 and 4. Join cases.csv to bounds.csv by rank_id. Output 5 is inventory. For any cup, the possible list comprises shipped outputs with U positive. The required list comprises those with L positive.

| Arrival record in 120 s bins | 0 records | 1 | 2 | 3 | 4 |
|---|---:|---:|---:|---:|---:|
| Offsets with exact quantities after choosing evidence for the observed export | 56 | 115 | 120 | 120 | 120 |
| Best coverage by one fixed choice | 56 | 74 | 91 | 103 | 120 |

Set 26 is the best fixed pair. Set 35 is needed at offsets 19–23 s. At a limit of three, 236 and 256 each resolve 103 offsets. Only 2356 among sets of size four resolves all 120. An export spanning a different run requires recomputing the intervals. These offsets have no empirical probabilities. We assume omission conveys no evidence and records can be verified individually.

The code in revision_02/method/criteria.py tests the interval conditions. Separate implementations under revision_02/cross and revision_02/audit check assignment bounds and goals. See cross/goals.md for the capacity transitions and the distinction between the sweep and subsequent algebraic checks. Exhaustive tests through seven pieces overlap with tests restricted to two capacities.

## S2. Schedule controls

The original 24 schedules and regular pairs are under runs. The additional design in revision_01/validation/schedules.json uses independent draws over inclusive integer ranges. The last order is shortened when necessary. NumPy default_rng uses seed 1700000 + 100000r + 100n + t for regime r, cup count n in {12, 30, 60} and repetition t from 0 through 39.

| r | Regime | Cup sizes | Order sizes |
|---|---|---:|---:|
| 0 | Baseline | 18–70 | 25–80 |
| 1 | Similar | 45–55 | 45–55 |
| 2 | Large cups | 64–96 | 12–32 |
| 3 | Small cups | 12–32 | 64–96 |

The nominal 10% and 25% budgets, rounded with a minimum of two cuts, are paired within schedule. Gap is the comparator's possible-link count minus the optimum. The rank rule spaces cuts by cup index. The volume rule uses the nearest available cumulative supply to each evenly spaced target. Greedy recomputes the best immediate reduction. See revision_01/validation/stress.csv for selected cuts and revision_01/review/stress_audit_by_budget.csv for independent aggregates.

| Budget | Comparator | Strict DP wins / 480 | Ties | Median gap | Largest gap |
|---|---|---:|---:|---:|---:|
| 10% | Greedy | 274 | 206 | 1 | 79 |
| 10% | Rank | 400 | 80 | 10 | 207 |
| 10% | Volume | 396 | 84 | 9 | 198 |
| 25% | Greedy | 179 | 301 | 0 | 28 |
| 25% | Rank | 418 | 62 | 8 | 75 |
| 25% | Volume | 419 | 61 | 8 | 75 |

Under the higher budget with small cups, greedy tied the optimum on 119 of 120 schedules. The observed maximum gap supplies no general approximation bound.

## S3. Hinge packing with recurring tags

The sOCEL 2.0 simulation contains 290 boxes of ten hinges each, with seven items left per side. Each hinge has both leaf types. In each pooling block we preserve incoming counts by coil and individual box demand, making the pooled receipts available at the start of the block. Compare runs/hinge_summary.csv and runs/hinge_cells.csv. A coil tag can recur and cannot be treated as a cup opened once.

| Leaf | Boxes pooled | Reference links | Possible | Required |
|---|---:|---:|---:|---:|
| Male | 1 | 336 | 336 | 336 |
| Male | 5 | 336 | 390 | 275 |
| Male | 10 | 336 | 410 | 260 |
| Female | 1 | 340 | 340 | 340 |
| Female | 5 | 340 | 385 | 265 |
| Female | 10 | 340 | 420 | 250 |

## S4. Board decisions and reporting units

The PHME 2022 archive contains 5,985,382 training and 2,586,072 testing SPI rows. One missing board code was omitted in site matching. All 1,978 positive alerts matched a site. AOI comprises 31,617 training and 13,684 testing alerts. The splits share no panels.

| Decision key | SPI possible | AOI possible | AOI required |
|---|---:|---:|---:|
| Panel, board, position | 432 | 432 | 432 |
| Panel, board | 432 | 432 | 432 |
| Panel, position | 2,104 | 582 | 384 |
| Panel | 2,104 | 1,867 | 68 |

The AOI roster encodes how many alerts each board actually received. The SPI roster allows repeat decisions at a site. With only panel and position the AOI candidate set grows by 150 boards (34.7%) and the SPI set by 1,672 (387.0%). Both comparisons use 432 as denominator. The literal repair code NA completely separates Good from Bad. See revision_02/fields/methods.md for removal of both row-level decisions and repair outcomes, alternative joins and the permutation control. Each masking rule was evaluated separately. Combining exports could disclose additional information.

In a separate SPI experiment each of 263 positive panels has eight candidate boards at each relevant designator. Export all board fields of a selected panel together. Allocate one quarter of the number of positive rows in each split, rounded down, giving 339 training and 155 testing board fields. The optimum leaves 587 + 245 = 832 possible boards for positive-row records, 296 + 138 = 434 for deduplicated placements and 296 + 136 = 432 for affected-board lists. A bitmap uses eight bits per panel and leaves 532 + 282 = 814 at three ideal bits per available board field. Costs omit headers, transport, review and authentication. The representations support different downstream questions. See revision_01/field/board_budget.csv and budget.csv for the frontiers and controls.

## S5. Cylinder joining and material changes

Use revision_02/fields/cylinder_coverage.csv for the denominator of each tag class and cylinder_bounds.csv for all four-digit masks. The 132 matched parts come from 151 tagged bottoms. Only four of eleven parts in the third class matched. This limits transfer of the joint result to missing parts. The 802 assembly rows in the acquisition files differ from the 847 units described in the benchmark publication.

An exploratory inquiry used new-material events in the saw log at 14:46 on 27 September and 11:00 on 7 October 2022, in the source clock. The windows contain 336, 225 and 240 dated bottom scans. No scan falls within 60 s of a marker. The table gives possible assemblies among 801 dated records. One additional undated assembly could add one candidate to each separate inquiry.

| Export | Before first marker | Between markers | After second marker |
|---|---:|---:|---:|
| Both markers | 336 | 225 | 240 |
| First marker only | 336 | 465 | 465 |
| Second marker only | 561 | 561 | 240 |
| Neither marker | 801 | 801 | 801 |
| Scan day only | 343 | 256 | 240 |

The log records a material change without a measured zero-stock state. Each scan window indicates possible temporal exposure only. See revision_01/ocel/change_audit.json and change_results.csv. Neither physical archive supplies ground truth for the simulated tray interlock.

The root README identifies the sources of adapted tables and the attribution and share-alike conditions for sOCEL and PHME.
