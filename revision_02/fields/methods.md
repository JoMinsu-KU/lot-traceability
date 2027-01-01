# Observation rules for the two physical records

## PCB alert roster

We constructed two separate count tables from each published split. The roster contained PanelID (P), FigureID (F), ComponentID (C) and the number of alerts at each PFC site. The second table gave the number of operator Bad calls at each PC key, with zero for absent keys. The recipient received neither row-level label (OperatorLabel or RepairLabel), row order, alert identifiers, machine or pin identifiers, AOI code, or any alternative link. Sorting each table by its retained fields after aggregation removed dependence on the original ordering. Independently permuting the source rows before export produced byte-identical tables. Each retained-key variant was evaluated in isolation.

Within a key containing m alerts and b positive calls, a board contributing h alerts has between max(0,b+h−m) and min(b,h) positive calls. These limits are attained by allocating positive calls first outside or inside that board. Since each alert belongs to exactly one key, the per-board minima and maxima add across keys. A positive maximum gives a possible board and a positive minimum gives a required board. We verified the board sets by enumerating all assignments in 24,164 of the 24,201 PC groups, those containing at most 12 alerts. The analytical bounds cover all groups. The reference operator labels served only to form the aggregate decision table and score the results.

| Decision key or control | Required boards | Possible boards |
|---|---:|---:|
| PFC | 432 | 432 |
| PF | 432 | 432 |
| PC | 384 | 582 |
| P | 68 | 1,867 |
| RepairLabel retained with PF on each alert | 432 | 432 |

The PC analysis produced 262 required and 390 possible boards among 296 reference boards in training, and 122 required and 192 possible among 136 reference boards in testing. No panel occurred in both splits. With only the 432 reference boards as the denominator, the possible list increased by 150. Each board is counted once. This query locates recorded decisions, with no claim about subsequent quality or recall outcomes.

**Leakage control.** The [official field definition](https://phm-europe.org/data-challenge-2022) associates the literal repair code NA with Good. The files contained 43,323 Good decisions, all coded NA. All 1,978 Bad calls had another code, comprising 204 FalseScrap, 1,477 NotPossibleToRepair and 297 NotYetClassified records. Classifying by repair-code availability alone reproduced all 45,301 operator labels and exactly 432 affected boards. Hiding OperatorLabel alone therefore leaves the inquiry fully answerable when the repair field remains associated with each board. The 582-board result applies only to the specified aggregate export.

## Cylinder component codes

In the [CiP acquisition files](https://github.com/HannesJoern/interq_data_acquisition_public/tree/53cebcb638cb48b93d1f11c45f851a539994e71d/meta/data), 132 of 151 distinct anomaly-tagged bottoms joined 802 assembly records. The joined subset comprised 91 of 99 short parts, 37 of 41 unevenly clamped parts and 4 of 11 other process errors. The corresponding unmatched counts were 8, 4 and 7. Inferences apply to the joined records only. The particularly low coverage in the third class limits any claim about the entire anomaly list.

We withheld combined cylinder identifiers, original row order and all alternative joins. Bottoms agreeing on the retained code digits could be assigned freely among assembly rows in their group. A group with at least one tagged bottom contributes all its assemblies to the possible set. All are required only if every group member is tagged. Positions 1, 2, 3 and 4 left 164 possible and 107 required assemblies. Positions 1, 3, 4 and 6 reduced the mean single-part list from 3.71 to 2.31 but produced 327 possible and only seven required assemblies in the joint inquiry. This reversal concerns one observed set of tags. Neither record system supplies a physical depletion certificate.

## Reproduction and attribution

Run `python -B field_audit.py` from this directory using Python 3.12 and requests. The input manifest pins four public objects by URL and SHA-256. The two AOI archives can be supplied via PHME_DATA or the existing ~/.cache/pilam_phme2022 directory. Otherwise they are fetched in memory. CiP inputs are fetched directly. The program checks the inputs against the R1 manifests when available. It writes seven aggregate CSV files and verified.json. The intermediate tables are re-created in memory during replay. The file aoi_export_digests.csv records their digests and omits individual keys. To inspect aoi_board_histograms.csv, sum the boards with hi greater than zero for possible boards and those with lo greater than zero for required boards within the selected key and split. This histogram includes all alert-bearing boards, including those with both bounds zero.

The PHME results are grouped and redacted calculations derived from Giordano D and Trevisan M (2022), [PHME Data Challenge](https://github.com/PHME-Datachallenge/Data-Challenge-2022/tree/ff5c954d4fe6ce041ca9f166d39b6d0b9aa8e8ec), European Conference of the Prognostics and Health Management Society, under [CC BY-NC-SA 4.0](https://creativecommons.org/licenses/by-nc-sa/4.0/). No original data files are distributed here.

