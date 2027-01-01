"""Check the integer schedule policies and certify optimality by LP duality."""

from bisect import bisect_right
from collections import Counter, defaultdict
from fractions import Fraction
from itertools import accumulate
from math import comb
import json


def intervals(supply, demand):
    """Count actual links and the intervals that can remove the extra links."""
    end = list(accumulate(supply))
    due = list(accumulate(demand))
    assert end[-2] < due[-1] <= end[-1]
    truth, prior = 0, 0
    weights = Counter()
    for left, right in zip([0] + due, due):
        finished = bisect_right(end, left)
        if left in end:
            prior = finished
        truth += sum(a < right and b > left for a, b in zip([0] + end, end))
        # Every earlier cup since the last forced zero can also reach this
        # order unless a selected cut separates the cup from its start.
        for i in range(prior + 1, finished + 1):
            weights[i, finished] += 1
    return truth, dict(sorted(weights.items()))


def solve(weights, h, budget):
    """Maximize the number of removed extra links using a continuous relaxation."""
    import numpy as np
    from scipy.optimize import linprog
    from scipy.sparse import csr_matrix, eye, hstack, vstack

    p = len(weights)
    inc = np.zeros((p, h))
    for r, (i, j) in enumerate(weights):
        inc[r, i - 1 : j] = 1
    # x >= 0, z <= A x, 0 <= z <= 1, sum(x) <= budget.
    # Clipping x at one cannot reduce feasible coverage.
    mat = vstack(
        [
            hstack([-csr_matrix(inc), eye(p)]),
            csr_matrix([np.r_[np.ones(h), np.zeros(p)]]),
        ]
    ).tocsr()
    fit = linprog(
        np.r_[np.zeros(h), -np.array(list(weights.values()))],
        A_ub=mat,
        b_ub=np.r_[np.zeros(p), budget],
        bounds=[(0, None)] * h + [(0, 1)] * p,
        method="highs",
    )
    assert fit.success, fit.message
    # Validate these integer multipliers against the original inequalities
    # using exact arithmetic below. No floating tolerance is used there.
    coeff = [round(-float(x)) for x in fit.ineqlin.marginals]
    # An interval multiplier above its weight can be clipped to that
    # weight. This only reduces loads and leaves the constant term zero.
    alpha = [min(a, m) for a, m in zip(coeff[:-1], weights.values())]
    return alpha, coeff[-1], -fit.fun


def upper_bound(weights, h, k, alpha, price):
    """Verify the dual certificate for maximum coverage with integer arithmetic."""
    assert len(alpha) == len(weights) and price >= 0
    loads = [0] * h
    constant = 0
    for ((i, j), weight), a in zip(weights.items(), alpha):
        assert 0 <= a <= weight
        constant += weight - a
        for t in range(i - 1, j):
            loads[t] += a
    assert max(loads, default=0) <= price
    return constant + price * k


def schedules(root, read):
    groups = defaultdict(list)
    greedy = {(x["case"], x["k"]): x for x in read("runs/greedy.csv")}
    for row in read("runs/retention.csv"):
        case = row["case"]
        if case.isdigit():
            other = greedy[case, row["k"]]
            assert all(row[x] == other[x] for x in ("optimal", "even", "lots", "orders"))
            groups[case].append({**row, **other})
    assert len(groups) == 24
    for x in json.loads((root / "runs/designs.json").read_bytes()):
        name = str(x["case"])
        if name in groups:
            yield "original", name, x["sizes"], x["draws"], groups.pop(name)
    assert not groups

    for row in read("revision_01/validation/stress.csv"):
        groups[row["seed"]].append(row)
    assert len(groups) == 480
    for x in json.loads((root / "revision_01/validation/schedules.json").read_bytes()):
        name = str(x["seed"])
        yield "stress", name, x["s"], x["d"], groups.pop(name)
    assert not groups


def evaluate(series, name, supply, demand, rows, saved, full):
    n = len(supply)
    h = n - 1
    end = list(accumulate(supply))
    truth, weights = intervals(supply, demand)
    initial = truth + sum(weights.values())
    original = series == "original"
    assert len(rows) == (6 if original else 2)

    def cost(cuts):
        return initial - sum(m for (i, j), m in weights.items() if any(i <= t <= j for t in cuts))

    greedy = []
    available = set(range(1, n))
    uncovered = weights.copy()
    for row in sorted(rows, key=lambda r: int(r["k"])):
        k = int(row["k"])
        sel = list(map(int, row["cuts" if original else "optimal_cuts"].split()))
        assert len(sel) == len(set(sel)) == k and all(1 <= t <= h for t in sel)
        integer = cost(sel)
        assert integer == int(row["optimal" if original else "best"])
        assert truth == int(row["actual"])
        if not original:
            assert initial == int(row["none"])
        stored = saved.pop((series, name, k)) if saved is not None else None
        if stored is not None:
            price = int(stored["price"])
            alpha = [int(a) for a in stored["alpha"].split()]
            assert initial - upper_bound(weights, h, k, alpha, price) == integer
        if full:
            alpha, price, gain = solve(weights, h, k)
            assert abs(initial - gain - integer) < 1e-6
        lower = initial - upper_bound(weights, h, k, alpha, price)
        assert lower == integer, (name, k, lower, integer)
        dual = dict(series=series, case=name, k=k, price=price, alpha=" ".join(map(str, alpha)))

        while len(greedy) < k:
            gains = Counter()
            for (i, j), weight in uncovered.items():
                for t in range(i, j + 1):
                    gains[t] += weight
            chosen = max(available, key=lambda i: (gains[i], -i))
            uncovered = {r: m for r, m in uncovered.items() if not r[0] <= chosen <= r[1]}
            available.remove(chosen)
            greedy.append(chosen)
        assert sorted(greedy) == list(map(int, row["greedy_cuts"].split()))
        assert cost(greedy) == int(row["greedy"])

        rank = cost([round(Fraction(j * n, k + 1)) for j in range(1, k + 1)])
        assert rank == int(row["even"])
        volume = ""
        if not original:
            cuts = []
            for j in range(1, k + 1):
                t = min(
                    (t for t in range(1, n) if t not in cuts),
                    key=lambda t: abs((k + 1) * end[t - 1] - j * end[-1]),
                )
                cuts.append(t)
            volume = cost(cuts)
            assert volume == int(row["volume"])
        missed = sum(m * comb(h - (j - i + 1), k) for (i, j), m in weights.items())
        uniform = truth + missed / comb(h, k)
        result = dict(
            series=series,
            case=name,
            k=k,
            truth=truth,
            none=initial,
            lp_lower=float(lower),
            integer=integer,
            greedy=cost(greedy),
            rank=rank,
            volume=volume,
            uniform=uniform,
        )
        yield result, dual


def calculate(root, read, deposited, full):
    saved = None
    if deposited is not None:
        rows = deposited("dual_weights.csv")
        saved = {(r["series"], r["case"], int(r["k"])): r for r in rows}
        assert len(saved) == len(rows) == 1104
    results, multipliers = [], []
    for args in schedules(root, read):
        for row, dual in evaluate(*args, saved, full):
            results.append(row)
            multipliers.append(dual)
    assert not saved
    assert Counter(x["series"] for x in results) == {"original": 144, "stress": 960}
    print(
        f"Policies: {len(results):,} exact primal/dual matches. New LP solves: {len(results) if full else 0:,}."
    )
    return {"policy_certificates.csv": results, "dual_weights.csv": multipliers}
