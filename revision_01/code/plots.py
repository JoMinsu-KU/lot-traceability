"""Recreate the paired public-record comparisons in Fig. 4 from the result tables."""
from itertools import combinations
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "manuscript"
OUT.mkdir(exist_ok=True)
NAVY, TEAL, AMBER = "#19465a", "#157a76", "#d8a65a"
plt.rcParams.update({"font.size": 10.2, "font.family": "DejaVu Sans",
                     "axes.spines.top": False, "axes.spines.right": False,
                     "pdf.fonttype": 42})


def board_counts():
    spi = pd.read_csv(ROOT / "field/projection.csv")
    aoi = pd.read_csv(ROOT / "batches/summary.csv")
    spi = spi.loc[(spi["query"] == "Bad") & (spi.panel == 1)]
    aoi = aoi.loc[(aoi.outcome == "Bad") & (aoi.level == "boards")]
    records = []
    for key in ["PFC", "PF", "PC", "P"]:
        x = spi.loc[(spi.group == (1 if "F" in key else 8)) &
                    (spi.component == int("C" in key))].set_index("part")
        y = aoi.loc[aoi.key == key].set_index("split")
        assert sorted(x.index) == sorted(y.index) == ["testing", "training"]
        assert (x.missing_sites == 0).all() and (y.missed == 0).all()
        assert x.truth_boards.to_dict() == y.truth.to_dict() == {"training": 296, "testing": 136}
        records.append((key, x.possible_boards.sum(), y.possible.sum()))
    result = pd.DataFrame(records, columns=["Key", "SPI", "AOI"]).set_index("Key")
    assert result.SPI.tolist() == [432, 432, 2104, 2104]
    assert result.AOI.tolist() == [432, 432, 582, 1867]
    return result


def cylinder_counts():
    masks = pd.read_csv(ROOT / "ocel/masks.csv", dtype={"positions": str})
    df = masks[masks.side == "bottom"].set_index("positions")
    assert sorted(df.index) == ["".join(k) for k in combinations("123456", 4)]
    assert (df.anomaly_truth == 132).all()
    np.testing.assert_allclose(df["mean"], df.possible / 802)
    assert df.loc[["1234", "1346", "2346", "1256"], "anomaly_possible"].tolist() == [164, 327, 132, 802]
    counts = df.groupby(["mean", "anomaly_possible"]).size()
    assert counts.value_counts().to_dict() == {1: 7, 2: 4}
    return df, counts


def draw():
    boards = board_counts()
    masks, counts = cylinder_counts()
    fig, (a, b) = plt.subplots(1, 2, figsize=(7.05, 2.94), layout="constrained")
    a.set_title("(a) Board inspection", loc="left", fontsize=10.7)
    y = np.arange(len(boards))
    for dy, key, color in [(-.17, "SPI", TEAL), (.17, "AOI", AMBER)]:
        bars = a.barh(y + dy, boards[key], height=.295, label=key, color=color)
        a.bar_label(bars, labels=[f"{n:,}" for n in boards[key]], padding=3,
                    fontsize=9.0, color="#172c32")
    a.set_yticks(y, labels=boards.index)
    a.set(xlabel="Candidate boards", xlim=(0, 2650), ylim=(3.5, -.5))
    a.set_xticks([0, 1000, 2000], labels=["0", "1,000", "2,000"])
    a.legend(frameon=False, loc="upper right", fontsize=9.7, handlelength=1.3)
    a.tick_params(axis="y", length=0, pad=4)
    a.set_axisbelow(True)
    a.grid(axis="x", alpha=.2)

    b.set_title("(b) Cylinder assembly", loc="left", fontsize=10.7)
    b.set_xscale("log")
    b.set(xlim=(.80, 100), ylim=(0, 885), yticks=[0, 200, 400, 600, 800],
          xlabel="Mean candidates per component", ylabel="Candidates for 132 components")
    ticks = [1, 2, 5, 10, 20, 50, 100]
    b.set_xticks(ticks, labels=[str(v) for v in ticks])
    b.minorticks_off()
    b.grid(axis="y", alpha=.2)
    for (mx, ny), multiplicity in counts.items():
        if multiplicity == 2:
            b.scatter(mx, ny, s=86, facecolor="white", edgecolor=NAVY, lw=.9, zorder=3)
        b.scatter(mx, ny, s=25, facecolor=NAVY, edgecolor="none", zorder=4)
    for key, dx, dy, align in [("2346", 1, 15, "left"), ("1346", 0, 17, "center"),
                               ("1234", 8, -5, "left"), ("1256", -1, -14, "right")]:
        row = masks.loc[key]
        b.annotate(key, (row["mean"], row.anomaly_possible),
                   xytext=(dx, dy), textcoords="offset points", ha=align,
                   fontsize=9.3, color=NAVY)
    fig.savefig(OUT / "Fig4.pdf", metadata={"CreationDate": None, "ModDate": None})
    plt.close(fig)


if __name__ == "__main__":
    draw()
