"""Exact whole-panel export sensitivity. Costs are ideal field/payload counts."""
from pathlib import Path
import csv
import numpy as np
from scipy.optimize import Bounds, LinearConstraint, milp
from pcb import P, F, C, roster

OUT = Path(__file__).resolve().parents[1] / 'field'


def complete_packets(split):
    alarms, sites, _, _ = roster(split)
    positives = alarms.loc[alarms.OperatorLabel == 'Bad', [P, F, C]]
    panel_set = set(positives[P])
    # Match observed positive locations, with no imputed figure labels.
    roster_slice = sites[sites[P].isin(panel_set)]
    joined = positives.merge(roster_slice, on=[P, F, C], how='inner', validate='m:1')
    assert len(joined) == len(positives)
    support = roster_slice.groupby([P, C])[F].nunique().to_dict()
    costs = {'row': [], 'placement': [], 'board': [], 'bitmap': []}
    savings = []
    for panel, group in joined.groupby(P):
        if any(support[panel, c] != 8 for c in group[C].unique()):
            continue
        row_values = list(map(int, group[F]))
        placement_values = [f for f, c in set(zip(row_values, group[C]))]
        board_values = sorted(set(row_values))
        bitmap = sum(1 << (f - 1) for f in board_values)
        assert 0 < bitmap <= 255
        decoded = [f for f in range(1, 9) if bitmap & (1 << (f - 1))]
        assert sorted(set(placement_values)) == board_values == decoded
        costs['row'].append(len(row_values))
        costs['placement'].append(len(placement_values))
        costs['board'].append(len(board_values))
        costs['bitmap'].append(8)
        savings.append(8 - len(board_values))
    return costs, savings


def exact_frontier(costs, savings):
    # Minimal cost to eliminate exactly v boards. Each panel packet used at most once.
    frontier = {0: 0}
    for cost, value in zip(costs, savings):
        for v, c in list(frontier.items()):
            next_value = v + value
            next_cost = c + cost
            if next_value not in frontier or next_cost < frontier[next_value]:
                frontier[next_value] = next_cost
    return frontier


def independently_solve(costs, savings, capacity):
    prices = np.asarray(costs, dtype=float)
    values = np.asarray(savings, dtype=float)
    solution = milp(-values, integrality=np.ones_like(prices),
                    bounds=Bounds(0, 1),
                    constraints=LinearConstraint(prices[None,:], 0, capacity),
                    options={'mip_rel_gap': 0.0})
    assert solution.success
    chosen = np.rint(solution.x)
    assert prices @ chosen <= capacity and np.allclose(solution.x, chosen)
    return int(values @ chosen)


def compare(split, original):
    costs, savings = complete_packets(split)
    n = sum(costs['row'])
    total = len(savings) * 8
    result = []
    for representation, prices in costs.items():
        bitmap = representation == 'bitmap'
        frontier = exact_frontier(prices, savings)
        for percent in (0, 25, 50, 75, 100):
            k = n * percent // 100
            capacity = 3*k if bitmap else k
            value = max(v for v, c in frontier.items() if c <= capacity)
            assert value == independently_solve(prices, savings, capacity)
            record = original[split, percent]
            assert len(savings) == int(record['eligible_panels'])
            assert n == int(record['eligible_rows']) and k == int(record['k'])
            assert total - sum(savings) == int(record['full'])
            if representation == 'row':
                assert total - value == int(record['optimal'])
            result.append(dict(split=split, pct=percent, row_field_cap=k,
                representation=representation, cost_unit='bit' if bitmap else 'FigureID',
                effective_cap=capacity, complete_export_cost=sum(prices),
                min_cost_for_optimum=frontier[value], positive_panels=len(savings),
                positive_rows=n, exact_boards=total-sum(savings), all_candidates=total,
                possible_boards=total-value, extra_boards=sum(savings)-value,
                verified_by_milp=1))
    return result


if __name__ == '__main__':
    with (OUT/'budget.csv').open(encoding='utf8', newline='') as f:
        original = {(r['split'],int(r['pct'])):r for r in csv.DictReader(f)}
    records = []
    for split in ('training','testing'):
        records.extend(compare(split, original))
    with (OUT/'board_budget.csv').open('w', encoding='utf8', newline='') as f:
        writer = csv.DictWriter(f, fieldnames=records[0].keys())
        writer.writeheader()
        writer.writerows(records)
    for r in records:
        if r['pct'] in (25, 50):
            print(r['split'], r['pct'], r['representation'], r['complete_export_cost'],
                  r['min_cost_for_optimum'], r['possible_boards'])

