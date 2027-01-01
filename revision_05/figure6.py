"""Generate the two-panel vector figure for the prospective S08-S10 trials.

    python figure6.py DATA_ROOT RESULTS_DIR DESTINATION.pdf

No input values are inferred from a previous figure or fitted to its positions.
"""
import argparse
import csv
from pathlib import Path

import matplotlib as mpl
mpl.use("Agg")
from matplotlib import pyplot as plt
from matplotlib.lines import Line2D
from matplotlib.patches import Patch, Rectangle


INK, GRAPHITE, GREY = "#191919", "#383838", "#595959"
FILL = "#BEBEBE"
STYLE = {
    "font.family": "DejaVu Sans", "font.size": 8.5, "axes.labelsize": 9,
    "axes.edgecolor": GRAPHITE, "axes.linewidth": .65, "axes.spines.top": False,
    "axes.spines.right": False, "axes.axisbelow": True, "xtick.labelsize": 8.1,
    "ytick.labelsize": 8.1, "legend.fontsize": 8.1, "legend.frameon": False,
    "pdf.fonttype": 42, "ps.fonttype": 42, "hatch.linewidth": .55,
}


def read(path):
    with path.open(encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


def panel_a(ax, data):
    cups = read(data/"nominal"/"cups.csv")
    picks = read(data/"nominal"/"picks.csv")
    opened = {int(row["lot"]): int(row["order"]) for row in cups}
    selected = [int(row["lot"]) for row in cups if int(row["selected"])]
    links = {(int(row["lot"]), int(row["order"])) for row in picks}
    n, m = len(cups), max(j for i, j in links)
    assert (n, m, len(picks)) == (23, 16, 1136)
    assert set(opened) == set(range(1, n+1)) and len(selected) == 15
    # Without timing or observations, later orders remain candidates until
    # supply and demand first coincide. There is no such internal coincidence.
    assert not set(range(50, 50*n, 50)).intersection(range(71, 71*m, 71))
    candidates = {(i, j) for i, start in opened.items() for j in range(start, m+1)}
    assert links <= candidates and (len(links), len(candidates)) == (38, 201)
    extras = candidates - links
    for i, j in sorted(candidates):
        fill = INK if (i, j) in links else FILL
        ax.add_patch(Rectangle((i-.5, j-.5), 1, 1, edgecolor="white", lw=.65,
                               facecolor=fill))
    ax.plot(selected, [m+1.06]*len(selected), "v", color=INK, ms=3.5,
            markeredgewidth=.4, clip_on=False)
    ax.set(xlim=(.5, n+.5), ylim=(.5, m+.5), xlabel="Incoming cup",
           ylabel="Assembled stack", xticks=range(1, n+1, 2),
           yticks=[1, 4, 7, 10, 13, 16])
    ax.tick_params(length=2.4, pad=2.6)
    ax.legend(handles=[
        Patch(facecolor=INK, label=f"Reference pairs ({len(links)})"),
        Patch(facecolor=FILL, label=f"Extra pairs ({len(extras)})"),
        Line2D([], [], marker="v", ms=3.5, markeredgewidth=.4, color=INK,
               linestyle="none", label=f"Selected refills ({len(selected)})"),
    ], loc="lower right", borderpad=0, borderaxespad=.5, handlelength=.92,
       handletextpad=.45, labelspacing=.45)
    return len(links), len(candidates)


def panel_b(ax, results, linked, possible):
    rows = read(results/"clock_summary.csv")
    summary = {(r["scenario"], int(r["bin_s"])): r for r in rows}
    widths = [60, 120, 300, 600]
    assert len(summary) == len(rows) == 16
    for row in rows:
        assert int(row["true_pairs"]) == int(row["max_pairs_selected"]) == linked
        assert int(row["selected_k"]) == 15
        assert int(row["order_only_pairs"]) == possible
        assert int(row["offsets"]) == int(row["exact_offsets_selected"]) == int(row["bin_s"])
    ax.set(xticks=range(4), xticklabels=widths, xlabel="Clock bin width (s)",
           ylabel="Mean candidate pairs", xlim=(-.52, 3.52),
           ylim=(0, 120), yticks=[0, 20, 40, 60, 80, 100, 120])
    ax.tick_params(length=2.4, pad=2.6)
    ax.grid(axis="y", lw=.48, color="#CDCDCD")
    bars = []
    for key, offset, fill, hatch, title in (
        ("nominal", -.216, GRAPHITE, None, "Nominal"),
        ("pause", .216, "white", "////", "Added wait"),
    ):
        values = [float(summary[key, w]["mean_pairs_no_records"]) for w in widths]
        container = ax.bar([i+offset for i in range(len(widths))], values, width=.348,
                           facecolor=fill, edgecolor=INK, lw=.6, hatch=hatch, label=title)
        ax.bar_label(container, labels=[f"{x:g}" if x.is_integer() else f"{x:.1f}"
                                        for x in values], fontsize=8, padding=2)
        bars.append(container)
    reference = ax.axhline(linked, color=GREY, lw=.95, ls=(0, (3, 2)),
                           label=f"With 15 records ({linked} pairs)", zorder=1.5)
    ax.legend(handles=[*bars, reference], loc="upper left", handlelength=1.5,
              borderpad=.2, borderaxespad=.4, handletextpad=.5, labelspacing=.45,
              frameon=True, framealpha=1, facecolor="white", edgecolor="none")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("data", type=Path)
    parser.add_argument("results", type=Path)
    parser.add_argument("pdf", type=Path)
    args = parser.parse_args()
    if not __debug__:
        parser.error("Use Python without -O")
    if args.pdf.suffix.lower() != ".pdf":
        parser.error("Please supply a PDF destination")
    with mpl.rc_context(STYLE):
        fig, (a, b) = plt.subplots(1, 2, figsize=(174/25.4, 70/25.4))
        fig.subplots_adjust(left=.069, right=.993, top=.878, bottom=.186, wspace=.305)
        for ax, letter in ((a, "a"), (b, "b")):
            ax.text(.0, 1.078, f"({letter})", ha="left", va="bottom", fontweight="bold",
                    transform=ax.transAxes, fontsize=9)
        linked, possible = panel_a(a, args.data)
        panel_b(b, args.results, linked, possible)
        args.pdf.parent.mkdir(parents=True, exist_ok=True)
        fig.savefig(args.pdf, metadata={"CreationDate": None, "ModDate": None})
        plt.close(fig)
    print(f"{args.pdf.name}: {linked} reference links, {possible-linked} extra pairs")


if __name__ == "__main__":
    main()
