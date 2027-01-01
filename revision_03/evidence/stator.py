"""Reconstruct the stator experiment and partition continuous clock offsets."""

from collections import Counter
from decimal import Decimal
from functools import cache
from itertools import accumulate, pairwise, product

CUPS = 6
SIZE = 50
TOTAL = CUPS * SIZE
ORDERS = 4
DEMAND = 71
ENDS = [j * DEMAND for j in range(1, ORDERS + 1)] + [TOTAL]
GOALS = "PNQ"
MASKS = range(1 << (CUPS - 1))
CLOCKS = tuple(product(("on_bed", "arrival"), (60, 120, 300)))


def label(mask):
    return "".join(str(i + 2) for i in range(CUPS - 1) if mask >> i & 1) or "-"


def minimum(solutions):
    k = min(mask.bit_count() for mask in solutions)
    choices = [label(m) for m in sorted(solutions) if m.bit_count() == k]
    return k, "|".join(choices)


def rank_vector(earliest, mask, capacity):
    """Return the earliest feasible pick rank at each cup receipt."""
    lower = []
    for i, t in enumerate(earliest):
        rank = max(t, SIZE * (i + 1) - capacity)
        if i and mask & (1 << (i - 1)):
            rank = max(rank, SIZE * i)
        assert 0 <= rank <= i * SIZE
        lower.append(rank)
    return tuple(accumulate(lower, max))


@cache
def bounds(ranks):
    # Split at each admission, shipment boundary and inventory end.
    blocks = []
    for left, right in pairwise(sorted(set(ranks).union(ENDS))):
        stock = SIZE * sum(h <= left for h in ranks) - left
        column = next(j for j, stop in enumerate(ENDS) if left < stop)
        assert stock >= right - left
        blocks.append((left, right - left, stock, column))

    # Isolate each cup. For a minimum, draw its pieces first before the
    # target order, and last within that order. Reverse for a maximum.
    result = []
    for arrival in ranks:
        cells = []
        for target in range(ORDERS + 1):
            cell = []
            for maximize in (False, True):
                tagged = shipped = 0
                for start, demand, stock, order in blocks:
                    if order > target:
                        break
                    if start == arrival:
                        tagged += SIZE
                    if (order == target) == maximize:
                        used = min(demand, tagged)
                    else:
                        used = max(0, demand - (stock - tagged))
                    if order == target:
                        shipped += used
                    tagged -= used
                cell.append(shipped)
            cells.append(tuple(cell))
        result.append(tuple(cells))
    return tuple(result)


def scoring(reference):
    # The reference enters here only. The release ranks and interval
    # calculation above cannot use the individual cup of origin.
    @cache
    def score(ranks, lot=None):
        cells = bounds(ranks)
        triples = [
            (reference[i, j], *cells[i][j])
            for i in (range(CUPS) if lot is None else [lot])
            for j in range(ORDERS)
        ]
        assert all(lo <= v <= hi for v, lo, hi in triples)
        return (
            int(all(v > 0 or hi == 0 for v, lo, hi in triples)),
            int(all(v == 0 or lo > 0 for v, lo, hi in triples)),
            int(all(lo == hi for v, lo, hi in triples)),
        )

    @cache
    def successful(earliest, capacity, lot=None):
        solutions = [set() for _ in GOALS]
        for mask in MASKS:
            flags = score(rank_vector(earliest, mask, capacity), lot)
            for group, ok in zip(solutions, flags):
                if ok:
                    group.add(mask)
        return solutions

    return score, successful


def load_inputs(read):
    admissions = read("revision_02/method/admissions.csv")
    picks = read("revision_02/method/picks.csv")
    remaining = read("revision_02/method/remaining.csv")
    assert [int(a["cup"]) for a in admissions] == list(range(1, CUPS + 1))
    assert len(picks) == ORDERS * DEMAND
    assert len(picks) + len(remaining) == TOTAL
    tokens = {(int(x["reference_cup"]), int(x["local_piece"])) for x in picks + remaining}
    assert tokens == set(product(range(1, CUPS + 1), range(1, SIZE + 1)))
    reference = Counter((int(x["reference_cup"]) - 1, int(x["order"]) - 1) for x in picks)
    for x in remaining:
        reference[int(x["reference_cup"]) - 1, ORDERS] += 1
    stamps = [(int(x["order"]), Decimal(x["pick"])) for x in picks]
    assert [order for order, _ in stamps] == [i // DEMAND + 1 for i in range(len(picks))]
    order_only = tuple((int(a["order"]) - 1) * DEMAND for a in admissions)

    @cache
    def clock(marker, width, phase):
        events = [(order, (stamp + phase) // width) for order, stamp in stamps]
        return tuple(
            sum(t < (int(a["order"]), (Decimal(a[marker]) + phase) // width) for t in events)
            for a in admissions
        )

    def partition(marker, width):
        times = [stamp for _, stamp in stamps] + [Decimal(a[marker]) for a in admissions]
        # Decimal uses signed remainders. Keep all offsets in [0,width).
        pts = {Decimal(0), Decimal(width)} | {(width - t % width) % width for t in times}
        return [(a, b, clock(marker, width, a)) for a, b in pairwise(sorted(pts))]

    return reference, order_only, clock, partition


def check_original(read, reference, order_only, clock, score, successful):
    """Compare all discrete designs with the recorded results by their keys."""
    expected = {
        (mark, width, offset, TOTAL): clock(mark, width, offset)
        for mark, width in CLOCKS
        for offset in range(width)
    }
    for capacity in [*range(50, 101), TOTAL]:
        expected["order", -1, -1, capacity] = order_only

    def key(row):
        return (row["marker"], int(row["seconds"]), int(row["phase"]), int(row["capacity"]))

    ranks = {}
    for row in read("revision_02/cross/ranks.csv"):
        identifier = row["rank_id"]
        assert identifier not in ranks
        ranks[identifier] = tuple(int(row["r" + str(i + 1)]) for i in range(CUPS))
    assert len(set(ranks.values())) == len(ranks) == 2273
    seen = set()
    used = set()
    for row in read("revision_02/cross/cases.csv"):
        design = key(row)
        mask = int(row["mask"])
        assert mask in MASKS and (design, mask) not in seen
        seen.add((design, mask))
        rank = rank_vector(expected[design], mask, design[-1])
        assert rank == ranks[row["rank_id"]]
        used.add(row["rank_id"])
        assert score(rank) == tuple(int(row[g]) for g in GOALS)
    assert len(seen) == len(expected) * len(MASKS) == 32384
    assert used == ranks.keys()

    cells = set()
    for row in read("revision_02/cross/bounds.csv"):
        identifier = row["rank_id"]
        i, j = int(row["cup"]) - 1, int(row["output"]) - 1
        assert i in range(CUPS) and j in range(ORDERS + 1)
        assert (identifier, i, j) not in cells
        cells.add((identifier, i, j))
        assert int(row["actual"]) == reference[i, j]
        assert bounds(ranks[identifier])[i][j] == (int(row["L"]), int(row["U"]))
    assert len(cells) == len(ranks) * CUPS * (ORDERS + 1) == 68190

    minima = set()
    for row in read("revision_02/cross/minima.csv"):
        design = key(row)
        goal = GOALS.index(row["goal"])
        assert (design, goal) not in minima
        minima.add((design, goal))
        group = successful(expected[design], design[-1])[goal]
        assert minimum(group) == (int(row["k"]), row["sets"])
    assert len(minima) == len(expected) * len(GOALS) == 3036
    print(f"Stator: {2*len(cells):,} endpoints, {3*len(seen):,} decisions, {len(minima):,} minima.")


def per_lot(reference, order_only, successful):
    result = []
    base = bounds(order_only)
    for lot in [*range(CUPS), None]:
        indexes = range(CUPS) if lot is None else [lot]
        domain = [(i, j) for i in indexes for j in range(ORDERS)]
        row = dict(
            cup="all" if lot is None else f"B{lot+1:02d}",
            reference=sum(reference[i, j] > 0 for i, j in domain),
            possible=sum(base[i][j][1] > 0 for i, j in domain),
            required=sum(base[i][j][0] > 0 for i, j in domain),
        )
        for goal, group in zip(GOALS, successful(order_only, TOTAL, lot)):
            row[goal], row[goal + "_sets"] = minimum(group)
        result.append(row)
    return result


def calculate(read):
    reference, order_only, clock, partition = load_inputs(read)
    score, successful = scoring(reference)
    check_original(read, reference, order_only, clock, score, successful)
    all_fixed = {
        (i["marker"], int(i["seconds"]), i["goal"], int(i["mask"])): int(i["success"])
        for i in read("revision_02/cross/fixed.csv")
    }
    all_minima = {
        (i["marker"], int(i["seconds"]), i["goal"]): (int(i["fixed_k"]), i["fixed_sets"])
        for i in read("revision_02/cross/time_summary.csv")
    }
    intervals, summaries, choices = [], [], []
    for marker, width in CLOCKS:
        parts = partition(marker, width)
        for gi, goal in enumerate(GOALS):
            rows = [successful(clock(marker, width, t), TOTAL)[gi] for t in range(width)]
            adaptive = [minimum(x)[0] for x in rows]
            fixed_k, fixed_sets = minimum(set.intersection(*rows))
            assert all_minima.pop((marker, width, goal)) == (fixed_k, fixed_sets)
            coverage = {m: sum(m in group for group in rows) for m in MASKS}
            for mask, n in coverage.items():
                assert all_fixed.pop((marker, width, goal, mask)) == n
            if (marker, width, goal) == ("arrival", 120, "Q"):
                for b in range(CUPS):
                    opts = [m for m in MASKS if m.bit_count() == b]
                    most = max(coverage[m] for m in opts)
                    choices.append(
                        dict(
                            budget=b,
                            adaptive=sum(k <= b for k in adaptive),
                            fixed=most,
                            all_best="|".join(label(m) for m in opts if coverage[m] == most),
                        )
                    )

            common = set(MASKS)
            lengths = [Decimal(0)] * CUPS
            for left, right, earliest in parts:
                family = successful(earliest, TOTAL)[gi]
                common &= family
                k, labels = minimum(family)
                lengths[k] += right - left
                intervals.append(
                    dict(
                        marker=marker,
                        bin_s=width,
                        goal=goal,
                        start_inclusive_s=left,
                        end_exclusive_s=right,
                        ranks=" ".join(map(str, earliest)),
                        k=k,
                        minimum_sets=labels,
                    )
                )
            assert sum(lengths) == width
            k_all, sets_all = minimum(common)
            summaries.append(
                dict(
                    marker=marker,
                    bin_s=width,
                    goal=goal,
                    integer_no_evidence=adaptive.count(0),
                    real_no_evidence_seconds=lengths[0],
                    integer_maximum=max(adaptive),
                    real_maximum=max(i for i, duration in enumerate(lengths) if duration),
                    integer_fixed_k=fixed_k,
                    integer_sets=fixed_sets,
                    real_fixed_k=k_all,
                    real_sets=sets_all,
                    **{"real_s_k" + str(i): v for i, v in enumerate(lengths)},
                )
            )
    assert not all_fixed and not all_minima
    print(f"Clocks: {len(intervals)//len(GOALS):,} continuous offset regions per goal.")
    return {
        "phase_summary.csv": summaries,
        "continuous_intervals.csv": intervals,
        "fixed_choices.csv": choices,
        "lot_minima.csv": per_lot(reference, order_only, successful),
    }
