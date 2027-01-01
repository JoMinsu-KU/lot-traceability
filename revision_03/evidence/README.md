# Additional checks on lot inquiries, clock alignment and record selection

These calculations use the released observations and schedules. They examine the same production histories under alternative information conditions. They add no independent production runs.

## Reproduction

Run from the root of the research archive with Python 3.12 and assertions enabled.

~~~sh
python -B -S revision_03/evidence/check.py
~~~

This command needs only the standard library. It reconstructs the stator results, computes the cylinder statistics from anonymous group counts and verifies the schedule certificates with integer arithmetic. It reads the archive without changing it.

~~~sh
python -m pip install -r revision_01/requirements.txt
python -B revision_03/evidence/check.py --full
~~~

The full check also retrieves two public CiP files, checks their SHA-256 hashes and solves 1,104 linear programs with SciPy. Both modes check seven tables against the stored rows. The eighth table contains dual multipliers. Multiple solutions can attain the same optimum, so the program tests their feasibility and objective value. A discrepancy raises an error.

To recreate all eight files in a **new** directory without reading any deposited CSV in this directory, run the command below. This mode still reads the source records and previously computed schedules listed in the following sections.

~~~sh
python -B revision_03/evidence/check.py --full --regenerate rebuilt_evidence
~~~

The optional argument `--root PATH` points to another copy of the data release. The checks in this directory complement the complete replay described in the [archive instructions](../../README.md).

## The scope of an inquiry

[stator.py](stator.py) reads the six admissions, 284 picks and 16 remaining pieces from [the stator record](../../revision_02/method/). Order and timestamp determine the earliest feasible admission rank. A truthful empty observation fixes that rank at cumulative supply before the cup. Capacity constrains how early a whole cup can enter. The stock calculation uses the earliest feasible ranks and treats one cup at a time as the target. To minimize its contribution to a given order, the calculation draws from that cup first before the order and last within it. Reversing the priorities gives the maximum. The cup and piece labels serve only to verify the input and score the result.

P excludes extra destinations, N proves every reference link and Q fixes the shipped quantities. The stock check includes the inventory column. The three scores exclude that column. Across 32,384 cases, the program checks all 2,273 rank vectors, 136,380 interval endpoints, 97,152 goal decisions, 3,036 minimum families, 576 fixed coverage counts and 18 common minima against the [discrete results](../../revision_02/cross/).

[lot_minima.csv](lot_minima.csv) restricts each inquiry to one cup or to the entire ledger. The observer knows the opening order, the order in progress and the quantities. There is no clock or binding capacity information. Columns `reference`, `possible` and `required` refer to the baseline without additional observations. Each digit in a solution identifies the cup about to open. A dash means no observations. A vertical bar separates tied choices.

For B01 alone the observation before B02 suffices to settle the quantities. For B02 alone, excluding all extra destinations requires the observation before B03, while proving both reference destinations requires the observation before B02. Establishing the quantities requires both records. For the entire ledger, P and N each require 235 and Q requires 2356.

## When the clock alignment becomes known

An observation can be chosen after the alignment becomes known, including at export if the sender can inspect the alignment at that point. If a later inquiry determines the choice, the detailed evidence must remain available until then. A fixed policy selects one set before the alignment is known. Only that set can be used across all alignments.

[fixed_choices.csv](fixed_choices.csv) compares these policies for Q at the arrival marker with 120 s bins. The adaptive count includes each integer offset whose minimum is within the budget. The fixed count is the highest coverage for a single selection of that size. All tied choices are listed. Additional truthful observations preserve success. The best fixed pair covers 91 of 120 offsets. At three observations, 236, 256 and 356 each cover 103 offsets. Only 2356 among the four-observation sets covers all 120.

For a timestamp t, offset φ and bin width w, the bin index is floor((t + φ)/w). Orders break ties across orders. An admission may precede withdrawals in the same bin and order. The two definitions of admission are deposition (`on_bed`) and arrival (`arrival`). They are evaluated separately. There is no extra travel-time constraint. Each record uses one common clock, with no drift. This analysis holds capacity at total supply. The separate capacity sweep uses order information alone.

Every index is constant between successive offsets at which an event crosses a bin boundary. Partition [0, w) at these boundaries using the published decimal timestamps and evaluate each left endpoint. The exposed record is constant throughout each half-open region. Adjacent regions can share the same feasible ranks. There are 291 deposition regions and 285 arrival regions at each of the three resolutions. This gives 1,728 regions for each goal.

- [continuous_intervals.csv](continuous_intervals.csv) reports all 5,184 region–goal combinations. The ranks precede the addition of the selected observations.
- [phase_summary.csv](phase_summary.csv) compares integer offsets with continuous offsets. The columns `real_s_k0` through `real_s_k5` measure total duration in seconds for each minimum count. Durations have no assigned probability. The worst adaptive count and all minimum fixed sets agree between the two designs for every marker, width and goal.

At 300 s, no integer offset under deposition gives P or Q without further observations. Both goals hold without further observations on [66.682945806242, 66.966889028095) s. The six ranks there are 0, 50, 100, 142, 200 and 250. This interval contains no integer second.

## Paired queries on cylinder bottoms

[cylinders.py](cylinders.py) uses the [CiP acquisition data of Jourdan and colleagues](https://github.com/HannesJoern/interq_data_acquisition_public/tree/53cebcb638cb48b93d1f11c45f851a539994e71d) and the [pinned file hashes](../../revision_02/fields/pinned_inputs.json). The 802 distinct assembly rows contain 132 of the 151 tagged bottoms. We treat each row as an anonymous assembly. Original part pairings and row order cannot be used as alternative keys. All 15 choices of four out of six positions are examined.

[mask_histograms.csv](mask_histograms.csv) lists the number of groups with each combination of size n and matched tag count f. Each row aggregates groups without publishing their identifiers. For a given choice of positions, the mean candidate count for a single inquiry is the sum of n² over groups divided by 802. Restricting the inquiries to matched tags gives the sum of nf divided by 132. In both calculations all 802 assemblies remain eligible candidates. The joint inquiry admits every assembly in a group with f > 0 and requires every assembly in a group with f = n.

[cylinder_comparison.csv](cylinder_comparison.csv) gives both means and both joint counts. Positions 2346 uniquely identify every assembly in this sample. These results concern identifier loss. The source data do not establish depletion of a tray.

## Certificates for the schedule comparison

[policy.py](policy.py) reads the [24 original schedules](../../runs/designs.json) at six budgets and the [480 additional schedules](../../revision_01/validation/schedules.json) at two budgets. The selected positions come from [retention.csv](../../runs/retention.csv), [greedy.csv](../../runs/greedy.csv) and [stress.csv](../../revision_01/validation/stress.csv). In these files a position h is a cut **after** cup h. This convention differs by one from the labels used in the stator tables.

For each extra candidate, the code identifies the interval of cuts that excludes it. At the start of an order let j be the number of exhausted cups in the reference history. For a previously exhausted cup i after the last forced zero, the interval is [i, j]. Group equal intervals and give each interval I a weight w(I) equal to its multiplicity. Let x(h) measure selection of cut h and z(I) measure coverage of interval I.

The continuous relaxation maximizes the sum of w(I)z(I) subject to 0 ≤ z(I) ≤ 1, z(I) ≤ Σ x(h) over h in I, x(h) ≥ 0 and Σ x(h) ≤ K. Clipping a selection at one preserves all coverage. The original integer selection gives a feasible lower bound on the number of excluded candidates.

[dual_weights.csv](dual_weights.csv) supplies a nonnegative price λ and one coefficient a(I) per interval, in increasing lexicographic order of (i, j). The checker verifies 0 ≤ a(I) ≤ w(I) and Σ a(I) ≤ λ over intervals containing each cut. Multiplying the coverage constraints by a(I) and the unit upper bounds by w(I) − a(I) yields an upper bound of Kλ + Σ [w(I) − a(I)] on excluded candidates. Subtracting this bound from the baseline number of possible links gives a lower bound on remaining candidates.

[policy_certificates.csv](policy_certificates.csv) compares this lower bound with the actual number remaining under the selected integer positions. They agree in every case. The full run obtains multipliers from HiGHS and rounds them to integers. Both modes verify the resulting inequalities and objective values exactly using integer arithmetic. This certifies the reported selections under the interval model. The proof of the interval representation is a separate step.

The other columns give the reference count, baseline, greedy result, equally spaced cut positions, volume-based result where applicable, and the uniform-subset expectation. The latter weights each extra interval by the fraction of size-K subsets disjoint from it. Budgets on a given schedule are paired conditions.
