#!/usr/bin/env python3
"""One table per arena round: GD and restart numbers for every arm. Dev only.

    .venv/bin/python dev/arms.py r2 [--ctl ctl] [--opp full] [--no-rcg]

GD rows come from dev/results/<prefix>_<arm>_<opp>.jsonl (Δ vs the control
arm with the unpaired SE, z = Δ / SE). Restart columns come from the kept
replays logs/<prefix>_<arm>_<opp>_*.rcg (dev/restarts.py):
  theirKO  their kick-offs: share of sequences that end in their goal
  theirSP  their kick-in / free kick / corner / goal kick: same
  ourSP    our kick-in / free kick / corner / goal kick: share kept >= 30
           cycles, and share of sequences that end in their goal
"""
import argparse
import glob
import math
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import batch  # noqa: E402
import restarts as R  # noqa: E402


def restart_cols(files):
    rows = []
    for f in files:
        try:
            res = R.analyse(f, "CAND")
        except Exception:
            continue
        if res:
            rows += res["events"]
    sp = ("kickin", "freekick", "corner", "goalkick")
    ko = [r for r in rows if r["taker"] == "them" and r["type"] == "kickoff"]
    tsp = [r for r in rows if r["taker"] == "them" and r["type"] in sp]
    osp = [r for r in rows if r["taker"] == "us" and r["type"] in sp]

    def frac(n, d):
        return f"{n / d:.2f}" if d else "  - "
    ga = lambda g: sum(1 for r in g if r.get("end_goal") == "them")
    kept = sum(1 for r in osp if r["keep"] >= 30)
    return (f"theirKO {frac(ga(ko), len(ko))} ({len(ko):>3})  theirSP {frac(ga(tsp), len(tsp))} ({len(tsp):>3})  "
            f"ourSP kept30 {frac(kept, len(osp))} GA {frac(ga(osp), len(osp))} ({len(osp):>3})")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("prefix")
    ap.add_argument("--ctl", default="ctl")
    ap.add_argument("--opp", default="full")
    ap.add_argument("--no-rcg", action="store_true")
    ap.add_argument("--arms", help="comma-separated arm names (default: every file with the prefix)")
    a = ap.parse_args()
    pat = os.path.join(batch.RESULTS, f"{a.prefix}_*_{a.opp}.jsonl")
    want = set(a.arms.split(",")) if a.arms else None
    arms = {}
    for p in sorted(glob.glob(pat)):
        name = re.sub(rf"^{re.escape(a.prefix)}_(.*)_{re.escape(a.opp)}\.jsonl$", r"\1", os.path.basename(p))
        if want is None or name in want:
            arms[name] = batch.stats(batch.load(p))
    if a.ctl not in arms:
        sys.exit(f"no control arm {a.ctl!r} in {sorted(arms)}")
    c = arms[a.ctl]
    order = [a.ctl] + sorted((k for k in arms if k != a.ctl), key=lambda k: -arms[k]["GD"])
    for k in order:
        s = arms[k]
        if k == a.ctl:
            delta = "      control      "
        else:
            d = s["GD"] - c["GD"]
            se = math.sqrt(s["SE"] ** 2 + c["SE"] ** 2)
            delta = f"Δ {d:+.2f} ± {se:.2f} z {d / se:+.1f}"
        line = (f"{k:<7} N={s['N']:<3} GD {s['GD']:+.2f} ± {s['SE']:.2f}  GF {s['GF']:.2f} GA {s['GA']:.2f}  "
                f"{delta}  fouls {s['fouls']:.2f} Y {s['yellow']}  p99 {s['cpu_p99_max']:.0f}ms")
        if not a.no_rcg:
            files = sorted(glob.glob(os.path.join(batch.REPO, "logs", f"{a.prefix}_{k}_{a.opp}_*.rcg")))
            line += "  | " + restart_cols(files)
        print(line, flush=True)


if __name__ == "__main__":
    main()
