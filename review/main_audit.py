"""Recompute period, retention and hinge results without importing primary code."""
from bisect import bisect_left, bisect_right
from collections import Counter, defaultdict
from functools import lru_cache
from hashlib import sha256
from itertools import accumulate, chain
from math import gcd
from pathlib import Path
import csv
import json
from xml.etree import ElementTree
import zipfile

import numpy as np


REVIEW = Path(__file__).resolve().parent
RUNS = REVIEW.parent / "runs"


def csv_rows(name):
    with (RUNS / name).open(newline="", encoding="utf-8") as stream:
        return list(csv.DictReader(stream))


def csv_ints(row, keys):
    return [int(row[key]) for key in keys]


def grid():
    rows = csv_rows("periods.csv")
    expect = {(c, q) for c in range(9, 39) for q in range(9, 39)} | {(50, 71)}
    seen = set()
    for row in rows:
        c, q = csv_ints(row, ("cup", "product"))
        assert (c, q) not in seen
        seen.add((c, q))
        d = gcd(c, q)
        N = c * q // d
        lots, orders = range(0, N, c), range(0, N, q)
        realized = len(set(lots) | set(orders))
        possible = sum(bisect_left(lots, j + q) for j in orders)
        assert csv_ints(row, ("gcd", "lots", "orders", "actual", "possible", "excess")) == [
            d, len(lots), len(orders), realized, possible, possible - realized]
    assert seen == expect
    return {"rows": len(rows), "confirmatory": len(rows) - 1, "deviations": 0}


def retention():
    histories = json.loads((RUNS / "designs.json").read_bytes())
    rows = defaultdict(list)
    for row in csv_rows("retention.csv"):
        rows[row["case"]].append(row)
    randoms = defaultdict(list)
    greedies = {(r["case"], int(r["k"])): r for r in csv_rows("greedy.csv")}
    for row in csv_rows("random_controls.csv"):
        randoms[row["case"], int(row["k"])].append(row)
    checked_controls = checked_optima = 0
    benefit_at_four = []
    for hist in histories:
        name, sizes, demand = hist["case"], hist["sizes"], hist["draws"]
        supply_rank, draw_rank = list(accumulate(sizes, initial=0)), list(accumulate(demand, initial=0))
        shipped, n = draw_rank[-1], len(sizes)
        expected_open = [bisect_right(draw_rank[1:], s) for s in supply_rank[:-1]]
        assert expected_open == hist["opened"]
        # Exact inventory resets are shared cumulative boundaries. A tag in lot i can
        # survive until the earlier of the next forced reset and the next chosen cut.
        common = sorted(set(supply_rank) & set(draw_rank))
        common.append(supply_rank[-1] + 1)
        next_reset = [common[bisect_right(common, x)] for x in supply_rank[:-1]]
        @lru_cache(None)
        def cost(a, b):
            total = 0
            for i in range(a, b):
                last = min(shipped, supply_rank[b], next_reset[i])
                total += max(0, bisect_left(draw_rank[:-1], last) - expected_open[i])
            return total
        def scored(cuts):
            seq = [0, *cuts, n]
            assert seq == sorted(set(seq))
            return sum(cost(a, b) for a, b in zip(seq, seq[1:]))
        # Vector min-plus convolution in the number of edges of the layered DAG.
        weights = np.full((n + 1, n + 1), 10**9, dtype=int)
        for a in range(n):
            for b in range(a + 1, n + 1):
                weights[a, b] = cost(a, b)
        v = np.full(n + 1, 10**7, dtype=int)
        v[0] = 0
        minima = {}
        for segments in range(1, n + 1):
            v = (v[:, None] + weights).min(axis=0)
            minima[segments - 1] = v[-1]
        observed_budgets = {int(row["k"]) for row in rows[name]}
        assert observed_budgets == {k for k in (0, 1, 2, 4, 8, n - 1) if k < n}
        assert len(observed_budgets) == len(rows[name])
        true_links = len({x for x in chain(supply_rank, draw_rank) if x < shipped})
        selected = []
        greedy_prefix = {0: []}
        while len(selected) < n - 1:
            new = min((scored(sorted(selected + [i])), i) for i in range(1, n) if i not in selected)[1]
            selected = sorted(selected + [new])
            greedy_prefix[len(selected)] = selected
        for row in rows[name]:
            k, optimal, even = csv_ints(row, ("k", "optimal", "even"))
            assert len(row["cuts"].split()) == k
            assert minima[k] == scored(list(map(int, row["cuts"].split()))) == optimal
            assert scored([round(j*n/(k + 1)) for j in range(1, k + 1)]) == even
            assert csv_ints(row, ("lots", "orders", "actual", "all_pairs")) == [
                n, len(demand), true_links, n * len(demand)]
            controls = randoms[name, k]
            assert sorted(int(r["rep"]) for r in controls) == list(range(128))
            values = []
            for r in controls:
                cuts = list(map(int, r["cuts"].split()))
                assert len(cuts) == k
                score = scored(cuts)
                assert score == int(r["possible"])
                values.append(score)
            assert len(values) == 128
            assert [min(values), max(values)] == csv_ints(row, ("random_min", "random_max"))
            assert sum(values) / len(values) == float(row["random_mean"])
            greedy = greedies.pop((name, k))
            assert list(map(int, greedy["greedy_cuts"].split())) == greedy_prefix[k]
            gv = scored(greedy_prefix[k])
            assert csv_ints(greedy, ("optimal", "greedy", "even", "greedy_minus_optimal", "even_minus_greedy")) == [
                optimal, gv, even, gv-optimal, even-gv]
            if name.isdigit() and k == 4:
                benefit_at_four.append(even - optimal)
            checked_controls += len(values)
            checked_optima += 1
    assert len(rows) == len(histories) == 26 and len(benefit_at_four) == 24 and not greedies
    return {"histories": len(histories), "optima": checked_optima, "random_rows": checked_controls,
            "greedy_rows": checked_optima,
            "irregular_k4_even_minus_optimal": benefit_at_four}


def hinge():
    archive = REVIEW / "hinge.zip"
    with zipfile.ZipFile(archive) as z:
        root = ElementTree.parse(z.open("socel2_hinge.xml")).getroot()
    objs = root.find("objects")
    objtypes = {o.get("id"): o.get("type") for o in objs}
    ancestor = {o.get("id"): [r.get("object-id") for r in o.findall("objects/relationship")
                               if r.get("qualifier") == "created from"] for o in objs}
    labels = sorted(i for i in objtypes if objtypes[i] == "SteelCoil")
    def coil(leaf):
        current = leaf
        for required in ["FormedPart", "SteelSheet", "SteelCoil"]:
            [current] = ancestor[current]
            assert objtypes[current] == required
        return current
    admissions, packs = [], []
    members = {}
    for seq, ev in enumerate(root.find("events")):
        kind = ev.get("type")
        if kind not in {"AssembleHinge", "PackHinges"}:
            continue
        refs = [(r.get("qualifier"), r.get("object-id")) for r in ev.findall("objects/relationship")]
        [obj_id] = [o for q, o in refs if q == "output"]
        if kind == "AssembleHinge":
            assert objtypes[obj_id] == "Hinge"
            leaves = {}
            for side in ["male", "female"]:
                [leaf] = [o for q, o in refs if q == "input" and objtypes[o] == side.capitalize() + "Part"]
                leaves[side] = coil(leaf)
            assert obj_id not in members
            members[obj_id] = leaves
            admissions.append((ev.get("time"), seq, obj_id))
        else:
            assert Counter(ancestor[obj_id]) == Counter(o for q, o in refs if q == "input")
            packs.append((ev.get("time"), seq, obj_id))
    admissions.sort()
    packs.sort()
    assert {box for _, _, box in packs} == {o for o in objtypes if objtypes[o] == "HingePack"}
    # Derive buffer sizes by timestamp search, separate from event traversal used for scoring.
    atimes = [t for t, _, h in admissions]
    cut_ranks = [bisect_right(atimes, t) for t, _, box in packs]
    draws = [len(ancestor[box]) for _, _, box in packs]
    cumul = list(accumulate(draws))
    stocks = [r - issued for r, issued in zip(cut_ranks, cumul)]
    assert min(stocks) == max(stocks) == 0
    used = list(chain.from_iterable(ancestor[box] for _, _, box in packs))
    assert len(used) == len(set(used))
    ids_admitted = [h for _, _, h in admissions]
    assert set(used) == set(ids_admitted[:cumul[-1]])
    # Because every fine block ends at zero inventory, block-level extrema equal the
    # Fréchet cell bounds for an unrestricted nonnegative integer matching table.
    expected_cells, expected_sums = {}, {}
    for side in ["male", "female"]:
        def cnt(ids):
            return Counter(members[h][side] for h in ids)
        for width in [1, 5, 10]:
            stats = Counter()
            for start in range(0, len(packs), width):
                end = min(start + width, len(packs))
                first = cut_ranks[start - 1] if start else 0
                last = cut_ranks[end - 1]
                block = cnt(ids_admitted[first:last])
                total = last - first
                assert total == sum(draws[start:end])
                for j in range(start, end):
                    box = packs[j][2]
                    real = cnt(ancestor[box])
                    fifo = cnt(ids_admitted[cumul[j]-draws[j]:cumul[j]])
                    for tag in labels:
                        lower = max(0, block[tag] + draws[j] - total)
                        upper = min(block[tag], draws[j])
                        v, f = real[tag], fifo[tag]
                        expected_cells[side, width, box, tag] = (v, lower, upper, f)
                        stats.update({"actual": v > 0, "possible": upper > 0, "necessary": lower > 0,
                                      "strict_errors": not lower <= v <= upper, "fifo_missing": v > 0 and f == 0,
                                      "fifo_extra": f > 0 and v == 0, "fifo_wrong_counts": f != v})
            stats.update({"coils": len(labels), "boxes": len(packs), "packed": len(used),
                          "remaining": len(admissions) - len(used)})
            expected_sums[side, width] = stats
    for row in csv_rows("hinge_cells.csv"):
        key = (row["side"], int(row["width"]), row["box"], row["coil"])
        assert list(expected_cells.pop(key)) == csv_ints(row, ("truth", "lo", "hi", "fifo"))
    assert not expected_cells
    for row in csv_rows("hinge_summary.csv"):
        stats = expected_sums.pop((row["side"], int(row["width"])))
        assert all(v == int(row[k]) for k, v in stats.items())
    assert not expected_sums
    return {"archive_sha256": sha256(archive.read_bytes()).hexdigest(), "coil_source": "XML object relationships",
            "admissions": len(admissions), "packs": len(packs), "empty_after_pack": stocks.count(0),
            "remaining": len(admissions)-len(used), "matched_cells": len(csv_rows("hinge_cells.csv")),
            "matched_summary_rows": 6, "admission_pack_equal_timestamps":
                sum(t in set(atimes) for t, _, _ in packs),
            "residual_by_coil": {s: Counter(members[h][s] for h in ids_admitted[cumul[-1]:])
                                 for s in ["male", "female"]}}


def capacity():
    """Exact unit-action DP over ALL possible opening times; no earliest-opening reduction."""
    hist = next(h for h in json.loads((RUNS / "designs.json").read_bytes()) if h["case"] == "archive")
    sizes = hist["sizes"]
    opened = hist["opened"]
    supply_rank = np.cumsum([0, *sizes])
    demand_rank = np.cumsum([0, *hist["draws"], sum(sizes)-sum(hist["draws"])])
    cells = {(int(r["capacity"]), int(r["lot"])-1, int(r["output"])-1): csv_ints(r, ("lo", "hi"))
             for r in csv_rows("capacity_cells.csv")}
    summaries = {int(r["capacity"]): r for r in csv_rows("capacity.csv")}
    cases = list(range(49, 101))
    checked = 0
    for limit in cases:
        if any(s > limit for s in sizes):
            assert summaries[limit]["feasible"] == "False"
            continue
        shipped_bounds = []
        for tag, amount in enumerate(sizes):
            # With sign +1/-1 respectively obtain the maximum/minimum in each bin.
            # Keep a (lot count, tagged stock, statistic) state. Tag is the chosen
            # suspect source only. All other physical units are interchangeable.
            outputs = len(demand_rank) - 1
            shape = (len(sizes)+1, amount+1, 2*outputs)
            state = np.full(shape, -2000, dtype=int)
            state[0, 0, :] = 0
            for rank in range(int(supply_rank[-1])):
                next_state = np.full_like(state, -2000)
                target = bisect_right(demand_rank[1:], rank)
                gain = np.zeros(2*outputs, dtype=int)
                gain[target], gain[outputs+target] = 1, -1
                for i in range(len(sizes)+1):
                    total = supply_rank[i] - rank
                    if total < 0 or total > limit:
                        continue
                    if i < len(sizes) and total+sizes[i] <= limit:
                        opening_bin = opened[i]
                        if demand_rank[opening_bin] <= rank <= demand_rank[opening_bin+1]:
                            if i == tag:
                                np.maximum(state[i+1, amount], state[i, 0], out=state[i+1, amount])
                            else:
                                np.maximum(state[i+1], state[i], out=state[i+1])
                    if total:
                        k = min(total, amount+1)  # taking one non-tag requires total > tagged
                        np.maximum(next_state[i, :k], state[i, :k], out=next_state[i, :k])
                        np.maximum(next_state[i, :-1], state[i, 1:]+gain, out=next_state[i, :-1])
                state = next_state
            assert np.min(state[-1, 0]) > -1000
            for j in range(outputs):
                assert cells[limit, tag, j] == [-state[-1, 0, outputs+j], state[-1, 0, j]]
                if j < outputs-1:
                    shipped_bounds.append(cells[limit, tag, j])
                checked += 1
        summary = summaries[limit]
        assert csv_ints(summary, ("possible", "necessary", "width")) == [
            sum(hi > 0 for lo, hi in shipped_bounds),
            sum(lo > 0 for lo, hi in shipped_bounds),
            sum(hi-lo for lo, hi in shipped_bounds)]
    return {"capacities_checked": cases, "infeasible": [49], "cell_bounds_verified": checked,
            "method": "unit-action DP allowing every capacity-feasible within-bin opening rank"}


if __name__ == "__main__":
    checked = {"natural_periods": grid(), "checkpoint_retention": retention(), "hinge_ocel": hinge(),
               "tray_capacity": capacity()}
    path = REVIEW / "main_audit.json"
    path.write_text(json.dumps(checked, indent=2) + "\n", encoding="utf-8")
    print(path.name, json.dumps(checked))
