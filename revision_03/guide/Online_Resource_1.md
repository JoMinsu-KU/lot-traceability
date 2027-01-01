# Online Resource 1. Supplementary analyses

**Minimum empty-tray records for lot traceability in serial assembly with unequal batch sizes**

Minsu Jo and Namhyun Yoo (joint first authors), Beomseok Kim and Jinhong Yang. Correspondence to Jinhong Yang, Inje University, Gimhae-si, Gyeongsangnam-do, Republic of Korea (jinhong@inje.ac.kr).

*The International Journal of Advanced Manufacturing Technology* · [Data and code v1.3.0](https://github.com/JoMinsu-KU/lot-traceability/releases/tag/v1.3.0)

Use Python 3.12 from the archive root. After installing the packages listed in the README, run `python -B revision_03/reproduce.py --full --output ../article`. This command retrieves the original public records, checks their hashes and creates six figures, six article tables and nine supplementary tables. Choose a new output folder. The offline check excludes the board analysis. See revision_05/README.md for the 16-stack trials.

## S1. Stator assembly and selection of depletion records

The six rows of `revision_02/method/admissions.csv` give alternative admission times in seconds. Deposition at S08 and arrival at S09 define two separate inventory boundaries. Each order corresponds to one core. Withdrawal rank, order and time are in `revision_02/method/picks.csv`. The anonymous fields `reference_cup` and `local_piece` and the file `remaining.csv` serve only to score the reconstruction. They account for 284 shipped sheets and 16 left in the tray. The released times permit a new timing analysis. The original controller files remain with the authors.

In `revision_02/cross/`, join `cases.csv` and `bounds.csv` on `rank_id`. Outputs 1–4 are cores and output 5 is inventory. A positive upper bound makes a core possible. A positive lower bound makes it required. P excludes every additional candidate, N establishes every reference link and Q fixes every shipped quantity. A digit denotes the cup about to open. Thus 235 means observations immediately before B02, B03 and B05, corresponding to cuts 1, 2 and 4 in the schedule files. A dash denotes the empty set.

### Scope of the inquiry

With order records alone, the required observations depend on the cups under investigation. Each cell below gives the smallest set for that goal. See `revision_03/evidence/lot_minima.csv` for all six cups.

| Inquiry | P | N | Q |
|---|---|---|---|
| B01 | 2 | – | 2 |
| B02 | 3 | 2 | 23 |
| All cups | 235 | 235 | 2356 |

The observation before B02 places all 50 sheets from B01 in core C1. For B02 it proves contributions to both C1 and C2. The observation before B03 excludes later destinations for B02. Exact reconciliation for B02 requires both observations. The all-cup criterion applies to all shipped cells simultaneously.

### Clock alignment and the time of selection

The separate sweeps comprise 960 clock settings with nonbinding capacity and 52 capacities with order information alone. The 32 subsets of five observations give 32,384 views of one simulation. Table 3 counts integer-second offsets from zero to one second below the bin width. Its common 60 s row is expanded to six rows in the CSV. Section S6 reports the additional joint analysis.

| Exact quantities with a 120 s arrival record | 0 records | 1 | 2 | 3 | 4 |
|---|---:|---:|---:|---:|---:|
| Offsets covered when the alignment is known at selection | 56 | 115 | 120 | 120 | 120 |
| Offsets covered by the best fixed set | 56 | 74 | 91 | 103 | 120 |

The supplier may inspect the alignment before exporting the selected records. A later request requires continued access to the detailed log. If the same choice must be made before the alignment is known, 26 is the best pair. At offsets 19–23 s, both observations in 35 are indispensable. Sets 236, 256 and 356 tie at three records. Only 2356 covers all 120 offsets with four records. See `revision_03/evidence/fixed_choices.csv`. Each observation is assumed verifiable at equal cost. Omission carries no evidence.

The interval criteria are implemented in `revision_02/method/criteria.py`. Separate calculations in `revision_02/cross/` and `revision_02/audit/` check the bounds and goal decisions. The small-ledger tests over the physical capacity range overlap with the tests at two selected capacities. The interactive example in `revision_02/demo/stator.html` runs offline.

## S2. Schedule comparisons and optimality

The original 24 schedules and regular pairs are in `runs/`. The additional 480 schedules in `revision_01/validation/schedules.json` use independent integer draws over the inclusive ranges below. The last order is shortened when necessary. NumPy `default_rng` uses seed `1700000 + 100000*r + 100*n + t` for regime r, cup count n in {12, 30, 60} and repetition t from 0 through 39.

| r | Regime | Cup sizes | Order sizes |
|---|---|---:|---:|
| 0 | Baseline | 18–70 | 25–80 |
| 1 | Similar | 45–55 | 45–55 |
| 2 | Large cups | 64–96 | 12–32 |
| 3 | Small cups | 12–32 | 64–96 |

Each schedule uses two budgets, 10% and 25% of the available cuts, rounded to the nearest integer with a minimum of two. The gap counts possible links under the comparator minus the optimum. Rank spacing uses cup indices. Volume spacing selects the available cumulative supply closest to each evenly spaced target. Greedy selection recomputes the best immediate reduction at each step. The paired results are in `revision_01/validation/stress.csv`.

| Budget | Comparator | Strict DP wins / 480 | Ties | Median gap | Largest gap |
|---|---|---:|---:|---:|---:|
| 10% | Greedy | 274 | 206 | 1 | 79 |
| 10% | Rank | 400 | 80 | 10 | 207 |
| 10% | Volume | 396 | 84 | 9 | 198 |
| 25% | Greedy | 179 | 301 | 0 | 28 |
| 25% | Rank | 418 | 62 | 8 | 75 |
| 25% | Volume | 419 | 61 | 8 | 75 |

For small cups at the higher budget, greedy selection tied the optimum on 119 of 120 schedules. The observed maxima give no general approximation guarantee.

We separately bounded the number of removable links by allowing fractional selection in the interval coverage problem. Subtracting the resulting upper bound from the initial count gives a lower bound on the number of remaining links. The selected integer cuts attained that bound for all 24 × 6 original and 480 × 2 additional cases. The 1,104 results and dual certificates are in `revision_03/evidence/policy_certificates.csv` and `dual_weights.csv`. The certificates can be verified with integer arithmetic.

## S3. Hinge packing with recurring tags

The sOCEL 2.0 simulation contains 290 boxes of ten hinges and seven remaining items on each side. Each hinge has both leaf types. Pooling preserves incoming counts by coil and individual box demand while making all receipts available at the beginning of the block. A coil tag may recur. This experiment checks quantity bounds for repeated tags. See `runs/hinge_summary.csv` and `runs/hinge_cells.csv`.

| Leaf | Boxes pooled | Reference links | Possible | Required |
|---|---:|---:|---:|---:|
| Male | 1 | 336 | 336 | 336 |
| Male | 5 | 336 | 390 | 275 |
| Male | 10 | 336 | 410 | 260 |
| Female | 1 | 340 | 340 | 340 |
| Female | 5 | 340 | 385 | 265 |
| Female | 10 | 340 | 420 | 250 |

## S4. Board inspection and reporting units

We grouped inspection records from the PHME Data Challenge (Giordano and Trevisan, 2022, version ff5c954d, CC BY-NC-SA 4.0) by retained identifiers. Table S6 reports our calculations. The solder paste inspection (SPI) files contain 5,985,382 training and 2,586,072 testing rows. We omitted one missing board code. All 1,978 positive alerts matched a site. Automated optical inspection (AOI) comprises 31,617 training and 13,684 testing alerts. The splits share no panels.

| Decision key | SPI possible | AOI possible | AOI required |
|---|---:|---:|---:|
| Panel, board, position | 432 | 432 | 432 |
| Panel, board | 432 | 432 | 432 |
| Panel, position | 2,104 | 582 | 384 |
| Panel | 2,104 | 1,867 | 68 |

The AOI roster records the number of alerts per board and position. The SPI roster allows repeated decisions at a site. Keeping only panel and position adds 150 candidate boards (34.7%) under AOI and 1,672 (387.0%) under SPI relative to the 432 reference boards. These counts locate recorded decisions.

Each aggregate export omits `OperatorLabel`, `RepairLabel`, row order and alternative join keys. Permuting the input left the aggregate tables unchanged. Keeping the repair code linked to the board recovered all 432 boards. The literal code `NA` marked all 43,323 Good calls and none of the 1,978 Bad calls. We evaluated each masking rule separately. Combining exports could reveal additional information. See `revision_02/fields/methods.md`.

In a separate SPI experiment, each of 263 positive panels has eight candidate boards per relevant designator. Selecting a panel exports all its board fields together. One quarter of the positive rows in each split, rounded down, gives budgets of 339 training and 155 testing board fields. The optimum leaves 587 + 245 = 832 possible boards for positive rows, 296 + 138 = 434 for deduplicated placements and 296 + 136 = 432 for affected-board lists. A bitmap uses eight bits per panel and leaves 532 + 282 = 814 candidates at three ideal bits per available board field. These representations support different inquiries. Costs omit headers, transfer, review and authentication. The release omits PHME data and intermediate tables. With `--keep-work ../local-run`, the replay writes both budget tables under `../local-run/revision_01/field/`.

## S5. Cylinder components and material changes

The CiP acquisition files contain 802 assembly rows. The benchmark publication describes 847 units. Among 151 tagged cylinder bottoms, 132 joined the assembly records. Coverage by class was 91/99, 37/41 and 4/11. The joint inquiry applies to the matched subset. See `revision_02/fields/cylinder_coverage.csv`.

We treated each assembly row as a distinct anonymous target. We withheld the original pairing of bottom and rod IDs, row order and alternative joins. The candidate pool remained at 802 rows. Figure 5b averages single-part inquiries over all 802 assembled bottoms and counts joint candidates for the 132 matched tags. Restricting the single-part average to these 132 gives the second mean below.

| Retained positions | Mean over 802 | Mean over 132 | Joint possible | Joint required |
|---|---:|---:|---:|---:|
| 1234 | 3.71 | 3.46 | 164 | 107 |
| 1346 | 2.31 | 2.61 | 327 | 7 |
| 2346 | 1.00 | 1.00 | 132 | 132 |

Positions 2346 identified each assembly uniquely in this sample. The reversal for 1234 and 1346 persists for either mean. All 15 choices are in `revision_03/evidence/cylinder_comparison.csv`.

The saw log records material changes at 14:46 on 27 September and 11:00 on 7 October 2022 in the source clock. No dated bottom scan falls within 60 s of either event. The table gives candidate assemblies among 801 dated records. One additional undated row could add one candidate to each inquiry.

| Export | Before first change | Between changes | After second change |
|---|---:|---:|---:|
| Both changes | 336 | 225 | 240 |
| First only | 336 | 465 | 465 |
| Second only | 561 | 561 | 240 |
| Neither | 801 | 801 | 801 |
| Scan day only | 343 | 256 | 240 |

These windows indicate possible temporal exposure. Neither physical archive records a verified empty tray. See `revision_01/ocel/change_audit.json` and `change_results.csv`.

## S6. Additional timing and capacity analyses

### Continuous clock offsets

Using the published decimal timestamps, we partitioned each offset range wherever an event changed bins. We evaluated the left endpoint of each half-open interval. The six combinations of marker and bin width gave 1,728 intervals per goal. All 18 combinations of marker, width and goal retained the same worst-case minimum and the same smallest fixed sets as the integer-second analysis.

With 300 s deposition bins, no integer offset achieved Q without additional evidence. Offsets from 66.682945806242 s inclusive to 66.966889028095 s exclusive did so. At 66.8 s the earliest admission ranks were (0, 50, 100, 142, 200, 250). The interval spans about 0.284 s. Its duration and the integer offset counts carry no empirical probabilities. See `revision_03/evidence/phase_summary.csv` and `continuous_intervals.csv`.

### Joint timing and tray capacity

We crossed the 960 integer clock settings with 52 assumed capacities (50 through 100 sheets and a nonbinding 300). The resulting 49,920 conditions each used all 32 subsets, giving 1,597,440 subset evaluations. Preferential withdrawal of each tagged cup gave the same 4,792,320 goal decisions as the interval tests. This exploratory analysis reuses the original four cores and includes the nonbinding clock sweep.

A 50-sheet capacity forced an empty tray at every refill. Above 50 sheets, every tested capacity preserved the successful subsets for P and Q from the nonbinding case. Capacity still affected N. At 60 and 120 s every alignment established N without further evidence. At 300 s the result depended on both the admission marker and spare space.

| Assumed capacity (sheets) | Deposition offsets with N and no added records / 300 | Arrival offsets with N and no added records / 300 | Smallest fixed sets for N |
|---|---:|---:|---|
| 50–53 | 300 | 300 | – |
| 54 | 208 | 240 | 3, 4 or 5 |
| 55–57 | 196 | 228 | 3, 4 or 5 |
| 58–100 and 300 | 125 | 156 | 34 or 35 |

The last column gives alternatives for either marker. For example, 34 means observations immediately before B03 and B04. See `revision_03/joint/design.md` and `revision_03/joint/joint_summary.csv`. From the archive root use `python -B revision_03/joint/joint.py` for this comparison and `python -B revision_03/evidence/check.py` for the accompanying checks. Adding `--full` to the latter retrieves the pinned cylinder inputs and resolves the linear programs.

## Acknowledgements

This work was supported in part by the Institute of Information and Communications Technology Planning and Evaluation (IITP)—Innovative Human Resource Development for Local Intellectualization Program grant funded by Korean Government Ministry of Science and ICT (MSIT) under Grant (IITP-2026-RS-2024-00436773).
