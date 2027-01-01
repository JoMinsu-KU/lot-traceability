# Which empty observations add information?

## Replay and interpretation

Run the following from the extracted research root with NumPy and SciPy installed. The first command reads the reduced stator ledger and the R1 timing ranks, writes the R2 CSVs, checks the results by transportation linear programming, and writes execution.json. The second command independently checks each interval and each reconstruction goal by a stock calculation. It prints counts and does not modify inputs or outputs.

~~~powershell
python -B revision_02/cross/cross.py
python -B revision_02/cross/goal_check.py
~~~

The design in [protocol.md](protocol.md) was fixed before the crossed analysis. The checks in [goal_check.py](goal_check.py), including the explanation of the capacity transitions below, were developed after the initial sweep. They are post-analysis verification. We used one simulated run under alternative recording rules. A clock offset is one tested alignment of a bin, with no estimated probability attached.

All numbers in the result-set strings denote the cup **about to open**. Thus 235 represents observations before B02, B03 and B05, equivalent to cuts after cups 1, 2 and 4. A dash is the empty set. A vertical bar separates equally small solutions. Bit 0 of the integer mask represents the observation before B02 and bit 4 represents the observation before B06. Goal P excludes all additional candidates, N proves all actual links, and Q fixes all shipped quantities. The three goals are scored separately. The reference is used in scoring.

- [inputs.csv](inputs.csv) contains 960 clock specifications and 52 order-only specifications. The value 300 in the capacity column equals the entire supply and cannot bind. Order-only cases carry −1 for seconds and phase. [ledger.csv](ledger.csv) contains the six cups and the withheld allocation, with the fifth column of truth representing residual stock.
- [cases.csv](cases.csv) records all 32 observation subsets per specification. Join rank_id to [ranks.csv](ranks.csv) for the six earliest release ranks and to [bounds.csv](bounds.csv) for the 30 cell intervals, including output 5 as the residual. Width and the three goals omit that output.
- [minima.csv](minima.csv) lists every minimum set for each goal and specification. [capacity_summary.csv](capacity_summary.csv) gives the order-only baseline and how much more evidence each goal requires.
- [time_summary.csv](time_summary.csv) gives the offset histogram for each minimum and all minimum sets common to every offset at that recording precision. [fixed.csv](fixed.csv) lists how many offsets a preselected set covers. [frequency.csv](frequency.csv) counts offsets in which each observation belongs to every minimum set, at least one minimum set, or a fraction of tied minima summed over offsets. The last convention apportions each tie equally.

## Operational difference between a fixed and an adaptive request

At 60 s the timestamps suffice under both definitions. At 120 s with the deposition timestamp, 31 of 120 offsets need no further observations for P, 41 need one, 40 need two and eight need three. All 120 offsets already meet N. Q needs zero, one, two or three observations at 4, 56, 42 and 18 offsets. The individual P minima use the observations before B02, B03 and B05 at 48, 48 and 49 offsets, respectively. Q adds the observation before B06 at 49 offsets. The fixed choices covering all offsets are 235 for P and 2356 for Q.

For the 120 s arrival timestamp, every offset admits a solution of size at most two for each goal, in fact for Q alone. With a choice fixed beforehand, the best pair covers 103 of 120 offsets for P and 91 of 120 for Q. Even three preselected records cover at most 103 offsets for Q. Thus an investigator who can request additional evidence after seeing a particular export has different needs from a designer who must configure the same observations for all alignments. The fixed choices remain 235 and 2356. At 300 s, N requires either 34 or 35 to cover all offsets for each timestamp.

## Mechanism behind the capacity transitions

Let \(\delta=B-50\) denote spare capacity, in pieces. The number of observations needed to establish the nine actual links varies even after the candidate count has reached 16. Each cell lower bound below is checked in goal_check.py at all 52 order-only capacities.

| Capacity B | Minimum sets for N | Minimum set for P | Minimum set for Q |
|---|---|---|---|
| 50 | none | none | none |
| 51–53 | none | 235 | 2356 |
| 54–57 | 3 or 4 or 5 | 235 | 2356 |
| 58–70 | 34 or 35 | 235 | 2356 |
| 71–78 | 35 | 235 | 2356 |
| 79–100 and 300 | 235 | 235 | 2356 |

Here "none" means that no additional observations are needed. Before certification, the lower bound for cup B03 in core C3 is \([8-2\delta]_+\). Up to the point at which it vanishes, the preceding order can take \(\delta\) extra B03 pieces and \(\delta\) can remain after C3. A single observation before B03 blocks the earlier transfer. One before B04 or B05 blocks the later transfer. Each alone raises the bound to \([8-\delta]_+\). Blocking both transfers fixes the lower bound at eight. This explains the transitions at capacities 54 and 58.

The other two changing lower bounds are \([29-\delta-\min(8,\delta)]_+\) for B02 in C2 and \([37-\delta-\min(16,\delta)]_+\) for B05 in C4. Both first vanish at capacity 71. Only the pair 35 of the previously sufficient minimum pairs now works. Even with 35, the B02 contribution to C2 has lower bound \([29-\delta]_+\), which reaches zero at capacity 79. The observation before B02 then becomes necessary as well. For two observations with unbounded stock, 25 and 35 both leave ten possible and eight required links, but their sums of interval widths are 64 and 148 pieces.

## Independent algebraic check

Use cuts after cup \(h\) in the following derivation. Let \(r_i\) be the earliest number of pieces already withdrawn before admitting cup \(i\) with the given evidence, including any physical capacity. Set \(r_{n+1}=A_n\), where \(A_h\) is cumulative supply. The greatest number of pieces of cup \(i\) that can be unused after \(t\) withdrawals is

\[
C_i(t)=\min\{s_i,\min_{h\ge i}(A_h-\min(t,r_{h+1}))\}.
\]

At the last withdrawal before the next opening, or at \(t\) if earlier, remaining stock gives each upper bound. Before cup \(i\) arrives the expression equals its size. Once it arrives, always taking another piece when available leaves as many pieces of \(i\) as possible. From one arrival to the next this count decreases only if total stock falls below the previous retained count, giving the running minimum. Conversely, taking the tag first permits \(H_i(t)=\min(s_i,[t-r_i]_+)\) withdrawals of it. In order \((u,v]\) the attainable bounds are

\[
L=[s_i-C_i(v)-H_i(u)]_+,\qquad
U=\min\{C_i(u),[v-\max(u,r_i)]_+\}.
\]

The upper bound saves the tag and then draws it first. The lower bound uses it first up to \(u\) and last thereafter. Bottlenecks at or before \(u\) cannot demand any extra tagged draw when the earlier draws already attain \(H_i(u)\).

For a reference positive cell, take the earliest ranks before selecting additional observations. Write \(a=s_i-H_i(u)\) and \(c=C_i(v)\). A selected earlier cut \(k<i\) can increase the count that must remain at \(u\) to at least \(a_k=s_i-\min(s_i,[u-A_k]_+)\). Use all earlier cuts here. A cut earlier than the immediate predecessor can still delay the admission of cup \(i\). The new value of \(a\) is the maximum of its baseline and the \(a_k\) from selected earlier cuts. Such earlier cuts cannot decrease \(c\) as \(A_h-A_k\ge s_i\) for all \(h\ge i\). A later cut \(h\ge i\) with \(A_h\le v\) sets \(c\) to zero. For a boundary with \(A_h>v\), the next cup cannot open before the end of this product in the given opening bins, so that later cut cannot decrease \(c\).

It follows that proving this reference cell positive requires hitting each applicable interval below.

1. If \(a=0\), hit the earlier cuts with \(a_k>0\).
2. If \(a\le c\), hit the union of earlier cuts with \(a_k>c\) and later cuts with \(A_h\le v\).

Each earlier set is a suffix of the cuts before cup \(i\) and the later set begins at cut \(i\) when nonempty. Taking both conditions over every positive cell yields the N test. Testing P uses the last cup end strictly within each nonfinal product ending with stock. Exclude any such cut already forced by the opening ranks. Every remaining corresponding opening can still move one withdrawal earlier because the ranks are integral. Applying this P test with an additional residual demand column yields Q. For P and Q the common choice is the union of the individually indispensable cuts. For N take all required intervals across offsets and hit them together.

Across 2,273 distinct rank vectors the stock calculation agreed with all 68,190 cell intervals. The independent criteria agreed with all 97,152 goal comparisons across 32,384 cases and 291,456 individual tests of required reference links. These checks use alternative computations on the same underlying records.
