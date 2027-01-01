"""S09 clock ablation for serial assembly, with order information always retained.

Run python clock_ablation.py DATA OUT on the nominal, slow, pause and both
subdirectories of DATA. For the archived four-core control, pass its method
directory (admissions.csv and picks.csv) as DATA. No simulator or third-party
packages are needed for this secondary analysis.

Every admission is placed after all earlier-order picks and all picks in
strictly earlier bins. Admissions in one bin retain their sequence and may
precede picks tied with them. A retained empty state delays that admission
to the cumulative previous supply rank. No capacity or FIFO rule is assumed.
Offset counts are a sensitivity analysis, not independent production runs.
"""
import argparse
from bisect import bisect_left
from collections import Counter
import csv
from decimal import Decimal, ROUND_FLOOR
from functools import lru_cache
import hashlib
from itertools import accumulate
import json
from pathlib import Path


CUP, CORE = 50, 71
WIDTHS = (60, 120, 300, 600)
SCENARIOS = ("nominal", "slow", "pause", "both")


def read(path):
    with path.open(encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


def write(path, rows):
    with path.open("w", encoding="utf8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=rows[0], lineterminator="\n")
        w.writeheader()
        w.writerows(rows)


def floorsecond(t):
    # Exactly equivalent to flooring after adding an integer offset when
    # computing membership of half-open integer-width bins.
    return int(t.to_integral_value(rounding=ROUND_FLOOR))


def flag(s):
    if s.lower() not in ("0", "1", "true", "false"):
        raise ValueError("Invalid indicator: " + s)
    return s.lower() in ("1", "true")


def label(cuts):
    # Internal index h = number of preceding cups. Report incoming cup h+1.
    return " ".join(str(h + 1) for h in sorted(cuts)) or "-"


def load(folder, legacy):
    raw = folder / ("admissions.csv" if legacy else "cups.csv")
    events = folder / "picks.csv"
    cups, picks = read(raw), read(events)
    k = len(picks) // CORE
    n = len(cups)
    assert len(picks) == CORE * k and CUP * (n-1) < len(picks) <= CUP * n
    assert (n, k) == ((6, 4) if legacy else (23, 16))
    order = tuple(int(c["order"]) for c in cups)
    assert order == tuple(i*CUP//CORE + 1 for i in range(n))
    assert [int(c["cup" if legacy else "lot"]) for c in cups] == list(range(1, n+1))
    # Scoring only. The receiver below sees no sheet identifiers or source labels.
    truth = [0]*n
    for rank, p in enumerate(picks):
        lot = int(p["reference_cup" if legacy else "lot"])
        j = int(p["order"])
        assert int(p["rank"]) == rank+1 and j == rank//CORE+1
        assert lot == rank//CUP+1, "Reference must follow depletion at replenishment"
        truth[lot-1] |= 1 << (j-1)
    times = [Decimal(p["pick" if legacy else "time_s"]) for p in picks]
    arrivals = [Decimal(c["arrival" if legacy else "arrival_s"]) for c in cups]
    assert sorted(times) == times and sorted(arrivals) == arrivals
    assert all(a <= times[i*CUP] for i, a in enumerate(arrivals))
    corners = {h for h in range(1, n)
               if h*CUP % CORE and h*CUP//CORE+1 < k
               and (h*CUP//CORE+1)*CORE < (h+1)*CUP}
    selected = corners if legacy else {h for h, c in enumerate(cups) if flag(c["selected"])}
    assert selected == corners and 0 not in selected
    if not legacy:
        assert all(flag(cups[h]["verified"]) and Decimal(cups[h]["balance"]) == 0
                   for h in selected)
    hashes = {p.name: hashlib.sha256(p.read_bytes()).hexdigest() for p in (raw, events)}
    return (order, tuple(map(floorsecond, times)), tuple(map(floorsecond, arrivals)),
            tuple(truth), selected, k, hashes)


def analyse(folder, scenario, legacy=False):
    order, picks, arrivals, truth, selected, cores, hashes = load(folder, legacy)
    n = len(order)
    supply = tuple(i*CUP for i in range(n))
    start = tuple((b-1)*CORE for b in order)

    def project(raw, cuts):
        return tuple(accumulate((supply[h] if h in cuts else v
                                 for h, v in enumerate(raw)), max))

    @lru_cache(maxsize=16384)
    def reachable(ranks):
        """One bit per reachable destination. Check via a second allocation rule."""
        assert all(start[i] <= t <= supply[i] for i, t in enumerate(ranks))
        assert tuple(sorted(ranks)) == ranks
        # An unobserved boundary also proves emptiness if all preceding
        # material is consumed before the next admission can take place.
        last = cores
        result = [0]*n
        for i in reversed(range(n)):
            if i+1 < n and ranks[i+1] == supply[i+1]:
                last = (supply[i+1] + CORE-1)//CORE
            result[i] = (1 << last) - (1 << (order[i]-1))

        # Independent check. To keep one tagged sheet available as late as
        # possible, issue all untagged stock first between successive arrivals.
        # Any pick in a span can receive a tag in some feasible assignment
        # while one survives. The last issue in a span may consume that tag.
        end = ranks[1:] + (len(picks),)
        spans = [(1 << ((v-1)//CORE+1)) - (1 << (u//CORE)) if v > u else 0
                 for u, v in zip(ranks, end)]
        for i in range(n):
            remaining, possible = CUP, 0
            for h in range(i, n):
                possible |= spans[h]
                remaining = min(remaining, (h+1)*CUP - end[h])
                if not remaining:
                    break
            assert possible == result[i], (i, ranks, possible, result[i])
            assert not truth[i] & ~possible, "Missed a true receiving order"
        return tuple(result)

    def count(masks):
        return sum(row.bit_count() for row in masks)

    order_only = count(reachable(start))
    assert reachable(project(start, selected)) == truth
    assert reachable(supply) == truth
    nt = count(truth)
    phases, summaries = [], []
    for width in WIDTHS:
        hist = Counter()
        fixed = set()
        counts, after = [], []
        for phase in range(width):
            # First second of the arrival bin, expressed on the original clock.
            # bisect_left leaves every tied pick available after the admission.
            raw = tuple(max(lo, bisect_left(picks, (a+phase)//width*width-phase))
                        for lo, a in zip(start, arrivals))
            no_obs = reachable(raw)
            needed = {h for h in selected if raw[h] < supply[h]}
            adapted = reachable(project(raw, needed))
            full = reachable(project(raw, selected))
            assert adapted == full == truth
            # Leave out one required cut while giving the receiver EVERY other
            # cut. An extra link even then proves that no substitute can suffice.
            for h in needed:
                strict = supply[:h] + (raw[h],) + supply[h+1:]
                assert count(reachable(strict)) > nt
            assert (no_obs == truth) == (not needed)
            fixed.update(needed)
            hist[len(needed)] += 1
            counts.append(count(no_obs))
            after.append(count(full))
            phases.append(dict(scenario=scenario, bin_s=width, phase_s=phase,
                               true_pairs=nt, pairs_no_records=counts[-1],
                               extra_no_records=counts[-1]-nt, pairs_selected=after[-1],
                               extra_selected=after[-1]-nt, min_k=len(needed),
                               needed_before_lots=label(needed),
                               prior_picks=" ".join(map(str, raw))))
        summaries.append(dict(scenario=scenario, bin_s=width, offsets=width, lots=n,
                              cores=cores, true_pairs=nt, order_only_pairs=order_only,
                              selected_k=len(selected), exact_offsets_no_records=hist[0],
                              min_pairs_no_records=min(counts),
                              mean_pairs_no_records=round(sum(counts)/width, 8),
                              max_pairs_no_records=max(counts),
                              worst_extra_no_records=max(counts)-nt,
                              min_k=min(hist), mean_k=round(sum(hist.elements())/width, 8),
                              max_k=max(hist), fixed_k=len(fixed), fixed_before_lots=label(fixed),
                              exact_offsets_selected=after.count(nt), max_pairs_selected=max(after),
                              adaptive_histogram=" ".join(f"{h}={hist[h]}" for h in sorted(hist))))
    audit = dict(inputs=hashes, tested_phases=len(phases),
                 selected_before_lots=label(selected), verified_indispensability=True,
                 verified_against_untagged_first=True, omitted_true_pairs=0,
                 rank_computations=reachable.cache_info().misses)
    return phases, summaries, audit


def main():
    if not __debug__:
        raise SystemExit("Enable Python assertions for all independent checks.")
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("data", type=Path)
    parser.add_argument("out", type=Path)
    args = parser.parse_args()
    legacy = (args.data/"admissions.csv").is_file()
    phases, summaries, audit = [], [], {}
    for name in (("four_core_control",) if legacy else SCENARIOS):
        folder = args.data if legacy else args.data/name
        rows, summary, checks = analyse(folder, name, legacy)
        phases.extend(rows)
        summaries.extend(summary)
        audit[name] = checks
    if legacy:
        assert [s["adaptive_histogram"] for s in summaries[:3]] == [
            "0=60", "0=74 1=41 2=5", "0=31 1=72 2=72 3=125"]
    args.out.mkdir(parents=True, exist_ok=True)
    write(args.out/"clock_phases.csv", phases)
    write(args.out/"clock_summary.csv", summaries)
    (args.out/"clock_audit.json").write_text(json.dumps(audit, indent=2)+"\n", encoding="utf8")
    print(f"Verified {len(phases)} S09 clock settings across {len(audit)} traces.")


if __name__ == "__main__":
    main()
