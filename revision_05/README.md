# Suspect-lot tracing in simulated stator assembly

## Reproduce the analyses

Install the dependencies listed in the repository README. Run these commands from the repository root with Python assertions enabled. Choose a new output directory for each command.

```sh
python -B revision_05/reproduce.py --output ../new-results
python -B revision_03/reproduce.py --full --output ../article
```

The first command checks the additional experiments and produces Table 6 and Fig. 6. The second runs the full article analysis, including downloads from the public manufacturing repositories. This directory contains reduced simulation records, code and reference results. Reproduction starts with those records. The private simulator adapters, controller, robot models and site geometry are excluded. Isaac Sim is unnecessary for the public analysis.

## Reconstruct the order sequence

Four headless Isaac Sim 4.5 runs started with a loaded delivery, an empty tray and 24 available cups of 50 sheets each. We used seed 40715 in all runs. The S08 robot admitted whole cups in order. The delay applied before every third cup, starting with cup 3.

| Folder under `data/` | S08 joint speed limit (rad/s) | Added delay (s) |
|---|---:|---:|
| nominal | 1.08 | 0 |
| slow | 0.45 | 0 |
| pause | 1.08 | 90 |
| both | 0.45 | 90 |

S09 separated sheets one at a time. At S10 each order ended with a count and height check on a stack of 71 sheets. After each check the model removed the stack logically and advanced the clock by 120 simulated seconds. Downstream processing was outside the simulation. The 16 orders consumed 1,136 sheets from 23 cups and left 14 sheets in the tray. The four runs vary event times on a single order design.

To reconstruct the reference allocation, assign withdrawal rank `r` (starting at 1) to cup `1 + floor((r-1)/50)` and order `1 + floor((r-1)/71)`. Record the order of the first withdrawal from each cup. For timing analyses use the archived event times, which cannot be derived from the counts alone.

| File in each run | Role |
|---|---|
| `cups.csv` | Opening order, S08 release and S09 arrival in seconds, tray balance, verification and selection indicators. An observation belongs to the incoming cup immediately after the empty state. |
| `picks.csv` | Withdrawal order, rank, sheet key, source lot and simulated time. Source identities supply the reference and the fully linked comparators. |
| `stacks.csv` | Order timing, count, height in metres, remaining sheets and cumulative cups opened. |
| `exposures.csv` | Reference sheet counts for occupied lot–order pairs. |
| `meta.json` | Run settings, source fingerprints, simulator build and balance checks. |

## Rebuild and test the investigation lists

The order-only investigator knows quantities, the opening sequence and the order in progress at each opening. A verified refill establishes that every earlier sheet has left the tray. The investigator cannot otherwise assume a withdrawal priority or a continuous interlock. The trusted-interlock comparator uses a guarantee of depletion before every refill and requires no individual observations.

- **Record selection.** At S08 the selective observer records a verified zero before a refill if the current order is nonfinal and still needs 1–49 sheets. A separate evaluation log covers all 22 refills. The 15 selected observations precede cups 2, 3, 5, 6, 8, 9, 10, 12, 13, 15, 16, 18, 19, 20 and 22. Adding cup 23 fixes quantities including residual inventory.
- **Independent checks.** `oracle.py` compares integer-flow bounds with bounds derived from cumulative withdrawals. The 19 cases per run include removing each selected observation in turn. In `results/oracle_cases.csv`, P excludes extra links, N proves all reference links and Q fixes quantities. The inventory column is separate from shipped orders.
- **Alerts.** `alerts.py` tests each of 23 source lots and all 253 distinct pairs. A stack is exposed if it contains at least one sheet from any flagged lot. Count a stack once within an alert. Across single-lot alerts, order information admits 201 lot–stack links per run. The selected records identify the 38 reference links without omissions. These counts sum across inquiries about the same 16 stacks. See `results/query_lists.csv`, `scope.csv` and `prefixes.csv`.
- **Comparators.** The experiment covers individual sheets, aggregate lot–order counts, all refills, even spacing, greedy selection, selected refills, the additional quantity record and the trusted interlock. Greedy and the selected set coincide here. `matched_budget.csv` covers all 170,544 subsets of size 15. See [the measurement plan](measurement_plan.md) for the binary layout. The common ledger takes 214 bytes. Each optional row adds 6 bytes. The bitmap, compressed and JSON comparisons measure alternative encodings.

## Clock, latency and gauge checks

**Clock alignment.** `clock_ablation.py` retains opening orders and groups S09 arrivals and withdrawals into synchronized bins of 60, 120, 300 or 600 seconds. For each width, add every integer offset from zero through width minus one before flooring the time divided by the width. Picks in earlier bins precede admission. A tied pick can follow admission. `results/clock_phases.csv` records the minimum selection at each offset. `clock_summary.csv` also gives the union needed before the offset is known. The 1,080 offsets per run are sensitivity checks.

**Local query timing.** `latency.py` summarizes archived wall-clock measurements in `data/timing/`. Each run used three warm-up blocks and 25 measured blocks with randomized order. The median and 95th percentile describe block means in microseconds per query. Building a complete index and querying once, searching one lot directly and looking up an existing index are separate operations. To repeat the benchmark on another host, use fresh directories outside the repository.

```sh
python -B revision_05/latency.py revision_05/data ../local-summary --measure ../local-timings
```

New timings depend on the machine. The reported measurements exclude network transfers, file access, source serialization and physical inspection.

**S10 stress test.** `alerts.py` checks `data/gauge.csv` against nominal sheet assignments. For each suspect lot add 10, 30 or 60 micrometres per affected sheet to the 26,390 micrometre baseline. Apply the inclusive 24,800–26,500 micrometre band. The 16 unperturbed controls and 69 single-lot scenarios over 16 stacks give 1,120 checks. A virtual stroke takes 0.62 seconds down, 0.24 seconds at contact and 0.62 seconds back. The estimate in `results/gauge_summary.csv` sums these strokes over the listed stacks and averages across 23 alerts. Exposure alone does not imply rejection. This exploratory test models neither material deformation nor handling and queueing delays. It cannot establish plant inspection times or savings.

See [the experiment protocol](protocol.md) and [the exploratory gauge protocol](gauge_protocol.md) for the scope of the simulations.
