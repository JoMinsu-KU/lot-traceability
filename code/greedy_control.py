"""Compare retained record sets at equal cost and replay invalid evidence examples."""
from collections import Counter
import csv
import json
from pathlib import Path

import numpy as np

from bounds import Ledger, margins
from main import cost_at, segment_costs


RUNS = Path(__file__).resolve().parents[1] / "runs"


def greedy_paths(cost, wanted):
    n = len(cost) - 1
    available = set(range(1, n))
    cuts = []
    paths = {0: (int(cost[0, n]), ())}
    for k in range(1, max(wanted) + 1):
        score, boundary = min(
            (cost_at(cost, sorted([*cuts, pos])), pos) for pos in available
        )
        available.remove(boundary)
        cuts.append(boundary)
        if k in wanted:
            paths[k] = (score, tuple(sorted(cuts)))
    return paths


def compare():
    designs = json.loads((RUNS / "designs.json").read_text())
    with (RUNS / "retention.csv").open(newline="") as handle:
        original = list(csv.DictReader(handle))
    assert len(designs) == 26
    assert {d["case"] for d in designs} == {r["case"] for r in original}
    output = []
    for design in designs:
        case = design["case"]
        reference = [row for row in original if row["case"] == case]
        ledger = Ledger(design["sizes"], design["opened"], design["draws"])
        budgets = {int(row["k"]) for row in reference}
        assert len(budgets) == len(reference)
        selected = greedy_paths(segment_costs(ledger), budgets)
        for row in reference:
            k = int(row["k"])
            score, cuts = selected[k]
            assert len(cuts) == k
            _, hi = margins(ledger, cuts)
            assert np.count_nonzero(hi[:, :-1]) == score
            optimum = int(row["optimal"])
            assert optimum <= score
            output.append(dict(
                case=case, lots=len(ledger.sizes), orders=len(ledger.draws),
                k=k, optimal=optimum, greedy=score, even=int(row["even"]),
                greedy_minus_optimal=score-optimum,
                even_minus_greedy=int(row["even"])-score,
                greedy_cuts=" ".join(map(str, cuts))
            ))
    assert len(output) == len(original)
    return output


def replay(events):
    tray = set()
    already_opened = set()
    logged = []
    memberships = []
    empty_on_open = []
    for event in events:
        action, label, *pieces = event
        if action == "open":
            assert label not in already_opened and not tray.intersection(pieces)
            assert all(item[0] == label for item in pieces)
            empty_on_open.append(not tray)
            logged.append(len(memberships))
            already_opened.add(label)
            tray.update(pieces)
        elif action == "take":
            assert len(set(pieces)) == len(pieces) and tray.issuperset(pieces)
            tray.difference_update(pieces)
        elif action == "finish":
            memberships.append(pieces)
        else:
            raise ValueError(action)
    consumed = [p for a, _, *pieces in events if a == "take" for p in pieces]
    assert consumed == [p for pieces in memberships for p in pieces]
    assert not tray
    counts = np.array([[sum(item[0] == source for item in items)
                        for items in memberships] for source in ("A", "B")])
    return logged, empty_on_open, counts


def faults():
    bad = Ledger([2, 3], [0, 1], [3, 2])
    try:
        margins(bad)
    except ValueError as exc:
        reason = str(exc)
    else:
        raise AssertionError("prefix deficit was accepted")
    assert reason == "inventory deficit"
    good = Ledger([2, 3], [0, 0], [3, 2])
    plain_lo, plain_hi = margins(good)
    with_lo, with_hi = margins(good, [1])
    A = ["open", "A", "A1", "A2"]
    B = ["open", "B", "B1", "B2", "B3"]
    # The finish record is deliberately separate from physical opening and withdrawal.
    histories = {
        "empty_before_B": [
            A, ["take", "1", "A1", "A2"], B, ["take", "1", "B1"],
            ["finish", "1", "A1", "A2", "B1"],
            ["take", "2", "B2", "B3"], ["finish", "2", "B2", "B3"],
        ],
        "A2_remains_before_B": [
            A, ["take", "1", "A1"], B, ["take", "1", "B1", "B2"],
            ["finish", "1", "A1", "B1", "B2"],
            ["take", "2", "A2", "B3"], ["finish", "2", "A2", "B3"],
        ],
    }
    witnesses = []
    for name, events in histories.items():
        opened, flags, counts = replay(events)
        assert opened == good.opened and list(counts.sum(axis=0)) == good.draws
        assert list(counts.sum(axis=1)) == good.sizes
        assert np.all(plain_lo[:, :-1] <= counts) and np.all(counts <= plain_hi[:, :-1])
        misses = np.argwhere((counts > 0) & (with_hi[:, :-1] == 0))
        missed_cells = [[("A", "B")[i], int(j + 1)] for i, j in misses]
        assert flags[1] == (name == "empty_before_B")
        assert missed_cells == ([] if flags[1] else [["A", 2]])
        witnesses.append(dict(history=name, events=events, empty_at_opening=flags,
                              counts=counts.tolist(), missed_positive_links=missed_cells,
                              true_links=int(np.count_nonzero(counts))))
    return dict(
        invalid=dict(ledger=vars(bad), first_order_available=2, first_order_demand=3,
                     final_net_inventory=0, rejected=True, reason=reason),
        compatible=dict(ledger=vars(good), rows=["A", "B"], columns=[1, 2],
                        no_certificate_lower=plain_lo[:, :-1].tolist(),
                        no_certificate_upper=plain_hi[:, :-1].tolist(),
                        with_empty_before_B_lower=with_lo[:, :-1].tolist(),
                        with_empty_before_B_upper=with_hi[:, :-1].tolist(),
                        histories=witnesses),
    )


if __name__ == "__main__":
    rows = compare()
    controls = faults()
    with (RUNS / "greedy.csv").open("w", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=rows[0].keys())
        writer.writeheader()
        writer.writerows(rows)
    (RUNS / "fault_controls.json").write_text(json.dumps(controls, indent=2) + "\n")
    inner = [r for r in rows if 0 < r["k"] < r["lots"] - 1]
    gaps = [r["greedy_minus_optimal"] for r in inner]
    print("rows", len(rows), "nontrivial", len(inner), "gaps", dict(sorted(Counter(gaps).items())))
