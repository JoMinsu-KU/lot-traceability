"""Recompute all analyses in this directory and compare their CSV outputs."""

import argparse
import csv
from pathlib import Path

import cylinders
import policy
import stator

HERE = Path(__file__).resolve().parent


def read_csv(file):
    with file.open(encoding="utf-8-sig", newline="") as fp:
        return list(csv.DictReader(fp))


def compare(name, rows):
    expected = read_csv(HERE / name)
    if len(rows) != len(expected):
        raise ValueError(f"{name} row count: {len(rows)} vs {len(expected)}")
    for line, (actual, target) in enumerate(zip(rows, expected), 2):
        if {k: str(v) for k, v in actual.items()} != target:
            raise ValueError(f"{name} mismatch on line {line}: {actual} vs {target}")


def main():
    if not __debug__:
        raise RuntimeError("Use Python with assertions enabled")
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--root", type=Path, default=HERE.parents[1], help="Root of the data release")
    p.add_argument(
        "--full", action="store_true", help="Fetch the two pinned cylinder files and solve all LPs"
    )
    p.add_argument(
        "--regenerate",
        type=Path,
        help="With --full, write fresh CSVs to a new directory without reading the stored R3 tables",
    )
    args = p.parse_args()
    if args.regenerate and not args.full:
        p.error("--regenerate requires --full")
    if args.regenerate and args.regenerate.exists():
        p.error("--regenerate requires a directory that does not yet exist")

    root = args.root.resolve()

    def read(f):
        return read_csv(root / f)

    def deposited(f):
        return read_csv(HERE / f)

    stored = None if args.regenerate else deposited
    tables = stator.calculate(read)
    tables.update(cylinders.calculate(root, read, stored, args.full))
    tables.update(policy.calculate(root, read, stored, args.full))
    if args.regenerate:
        args.regenerate.mkdir(parents=True)
        for name, rows in tables.items():
            with (args.regenerate / name).open("w", encoding="utf-8", newline="") as fp:
                writer = csv.DictWriter(fp, fieldnames=list(rows[0]), lineterminator="\n")
                writer.writeheader()
                writer.writerows(rows)
        print(f"Rebuilt {len(tables)} tables.")
        return

    for name, rows in tables.items():
        # Dual multipliers can differ at alternative optima. The exact
        # inequalities for both solutions have already been tested.
        if name != "dual_weights.csv":
            compare(name, rows)
    print("PASS. Seven tables matched and all stored dual certificates verified.")


if __name__ == "__main__":
    main()
