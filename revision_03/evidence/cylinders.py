"""Rebuild the paired cylinder comparison from group sizes and tag counts."""

from collections import Counter, defaultdict
from itertools import combinations
import csv
import hashlib
import io
import json
import urllib.request

MASKS = tuple("".join(items) for items in combinations("123456", 4))


def download(root):
    specs = json.loads((root / "revision_02/fields/pinned_inputs.json").read_bytes())

    def fetch(key):
        spec = specs[key]
        assert spec["url"].startswith("https://raw.githubusercontent.com/HannesJoern/")
        with urllib.request.urlopen(spec["url"], timeout=60) as response:
            data = response.read()
        if hashlib.sha256(data).hexdigest() != spec["sha256"]:
            raise ValueError(f"Checksum mismatch for {key}")
        return list(csv.DictReader(io.StringIO(data.decode("utf-8-sig")), delimiter=";"))

    parts = [a["part_id_cylinder_bottom"] for a in fetch("assembly")]
    tags = [a["part_id"] for a in fetch("anomalies")]
    assert len(parts) == len(set(parts)) == 802 and len(tags) == len(set(tags)) == 151
    assert all(len(x) == 6 and x.isdigit() for x in parts)
    matched = set(tags).intersection(parts)
    assert len(matched) == 132

    hist = []
    for mask in MASKS:

        def group(x):
            return "".join(x[int(pos) - 1] for pos in mask)

        counts = Counter(group(x) for x in parts)
        flags = Counter(group(x) for x in matched)
        bins = Counter((size, flags[g]) for g, size in counts.items())
        for (size, flagged), n in sorted(bins.items()):
            hist.append(dict(digits=mask, size=size, tagged=flagged, groups=n))
    return hist


def calculate(root, read, deposited, full):
    hist = download(root) if full else deposited("mask_histograms.csv")
    cells = defaultdict(dict)
    for r in hist:
        size, tagged, n = (int(r[k]) for k in ("size", "tagged", "groups"))
        assert n > 0 and size > 0 and 0 <= tagged <= size
        table = cells[r["digits"]]
        assert (size, tagged) not in table
        table[size, tagged] = n
    assert set(cells) == set(MASKS)

    original = {
        r["positions"]: r
        for r in read("revision_02/fields/cylinder_bounds.csv")
        if r["scope"] == "all" and r["positions"] in MASKS
    }
    result = []
    for mask in MASKS:
        table = cells[mask]
        assert sum(size * n for (size, _), n in table.items()) == 802
        assert sum(tagged * n for (_, tagged), n in table.items()) == 132
        full_mean = sum(size * size * n for (size, _), n in table.items()) / 802
        subset_mean = sum(size * tagged * n for (size, tagged), n in table.items()) / 132
        possible = sum(size * n for (size, tagged), n in table.items() if tagged)
        required = sum(size * n for (size, tagged), n in table.items() if size == tagged)
        assert required <= 132 <= possible
        source = original[mask]
        assert int(source["groups"]) == sum(table.values())
        assert round(full_mean, 8) == float(source["mean_single"])
        assert (required, possible) == (int(source["required"]), int(source["possible"]))
        result.append(
            dict(
                digits=mask,
                single_802=full_mean,
                single_132=subset_mean,
                possible_132=possible,
                required_132=required,
            )
        )
    print(f"Cylinders: {len(result)} masks, 802 queries and 132 matched queries.")
    return {"cylinder_comparison.csv": result, "mask_histograms.csv": hist}
