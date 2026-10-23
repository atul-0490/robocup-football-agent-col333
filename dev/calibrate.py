#!/usr/bin/env python3
"""Predicted P (from note p=) vs what happened next, per action type and zone.
    .venv/bin/python dev/calibrate.py --glob 'e6_v6_full_*'
'kept' = the next touch (not the same player within 3 cycles) is ours, or the
same player still has it after a dribble/hold. Restarts/no touch within 40
cycles are excluded."""
import argparse, collections, glob, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import analyze as A
ap = argparse.ArgumentParser(); ap.add_argument("--glob", required=True); ap.add_argument("--team", default="CAND")
a = ap.parse_args()
cal = collections.defaultdict(lambda: [0, 0])
for f in sorted(glob.glob(os.path.join(A.BASE, "logs", a.glob + ".rcg"))):
    m = A.load(os.path.basename(f)[:-4], a.team)
    tch = A.touches_of(m)
    for c, rows in m["trace"].items():
        for r in rows:
            for n in r.get("notes", []):
                if n.get("note") not in ("pass", "dribble", "hold", "pass-hold", "clear") or n.get("p") is None:
                    continue
                nxt = next((t for t in tch if t["c"] > c + 1 and not (t["who"] == "us" and t["unum"] == r["unum"] and t["c"] <= c + 3)), None)
                if nxt is None or nxt["c"] > c + 40:
                    continue
                z = A.zone(r["ball"][0])
                k = (n["note"], z, min(9, int(n["p"] * 10)))
                cal[k][0] += nxt["who"] == "us"; cal[k][1] += 1
for k in sorted(cal):
    if cal[k][1] >= 8:
        print(f"  {k[0]:<9} {k[1]:<7} p~{k[2]/10:.1f}  n={cal[k][1]:4d}  kept={cal[k][0]/cal[k][1]:.2f}")
