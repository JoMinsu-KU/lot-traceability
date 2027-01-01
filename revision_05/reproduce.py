"""Verify the 16-stack study using recorded simulator events and CPU timings."""
import argparse
import csv
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import shutil

ROOT = Path(__file__).resolve().parent
def read(f):
    with f.open(encoding="utf-8-sig", newline="") as fp:
        return list(csv.DictReader(fp))

def main():
    if not __debug__:
        raise SystemExit("Assertions are required")
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, help="Directory for Table6.csv and Fig6.pdf")
    args = parser.parse_args()
    with TemporaryDirectory(prefix="stator-") as scratch:
        tmp = Path(scratch)
        fresh = tmp/"results"
        fresh.mkdir()
        for script in ("alerts", "oracle", "clock_ablation", "latency"):
            subprocess.run([sys.executable, "-B", str(ROOT/(script+".py")), str(ROOT/"data"), str(fresh)], check=True)
        ref = ROOT/"results"
        files = sorted(f.name for f in fresh.iterdir())
        assert files == sorted(f.name for f in ref.iterdir())
        for name in files:
            if name.endswith(".json"):
                assert json.loads((fresh/name).read_bytes()) == json.loads((ref/name).read_bytes()), name
            else:
                assert (fresh/name).read_text("utf-8-sig") == (ref/name).read_text("utf-8-sig"), name
        print("PASS. Recomputed",len(files),"study files from event records and timings.", flush=True)
        if not args.output:
            return
        scope = read(fresh/"scope.csv")
        timed = {(r["policy"],r["mode"]):r for r in read(fresh/"latency_summary.csv")}
        names = {"order":"Orders only", "pieces":"Piece IDs", "edges":"Pair counts", "all":"All refills",
                 "spaced":"Even spacing", "greedy":"Greedy", "selected":"Selected", "quantities":"Exact counts", "trusted":"Trusted rule"}
        with (tmp/"Table6.csv").open("w", encoding="utf-8",newline="") as f:
            writer=csv.writer(f,lineterminator="\n")
            writer.writerow(["Policy","Extra rows","Bytes","Listed","Build median (us)","Build p95 (us)","Direct median (us)","Index median (us)"])
            for policy,label in names.items():
                rows = [(r["optional_rows"],r["bytes"],r["candidates"]) for r in scope if r["policy"]==policy and r["alert_lots"]=="1"]
                assert len(rows)==4 and len(set(rows))==1
                build,direct,indexed=[timed[policy,mode] for mode in ("build_query","direct","indexed")]
                writer.writerow([label,*rows[0],format(float(build["median_us"]),".2f"),format(float(build["p95_us"]),".2f"),
                                 format(float(direct["median_us"]),".2f"),format(float(indexed["median_us"]),".4f")])
        subprocess.run([sys.executable,"-B",str(ROOT/"figure6.py"),str(ROOT/"data"),str(fresh),str(tmp/"Fig6.pdf")],check=True)
        args.output.mkdir(parents=True,exist_ok=True)
        for name in ("Table6.csv","Fig6.pdf"):
            if (args.output/name).exists():
                raise FileExistsError(args.output/name)
        for name in ("Table6.csv","Fig6.pdf"):
            shutil.copyfile(tmp/name,args.output/name)
        print("Wrote Table6.csv and Fig6.pdf to",args.output)
if __name__ == "__main__":
    main()
