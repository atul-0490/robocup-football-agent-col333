#!/usr/bin/env python3
"""Print the frames before conceded goals: positions every K cycles + our labels.
    .venv/bin/python dev/goalseq.py <stamp> [--goals 2] [--back 48] [--step 4] [--team CAND]"""
import argparse, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import analyze as A
ap = argparse.ArgumentParser(); ap.add_argument("stamp"); ap.add_argument("--goals", type=int, default=2)
ap.add_argument("--back", type=int, default=48); ap.add_argument("--step", type=int, default=4)
ap.add_argument("--team", default="CAND"); ap.add_argument("--first", type=int, default=0)
a = ap.parse_args()
m = A.load(a.stamp, a.team)
fr_by = {fr["c"]: fr for fr in m["frames"]}
goals = [c for c, b, w in A.restarts(m) if b == "goal" and w == "them"]
for g in goals[a.first:a.first + a.goals]:
    print(f"==== goal at {g}")
    for c in range(g - a.back, g, a.step):
        fr = fr_by.get(c)
        if not fr:
            continue
        s = m["sgn"]; bx, by = fr["ball"][0] * s, fr["ball"][1] * s
        us = sorted((u, p["x"] * s, p["y"] * s) for (sd, u), p in fr["players"].items() if sd == m["side"] and not p["goalie"])
        th = sorted((u, p["x"] * s, p["y"] * s, "K" if p["st"] & 2 else "") for (sd, u), p in fr["players"].items() if sd != m["side"] and not p["goalie"])
        print(f"c{c:5d} ball({bx:6.1f},{by:6.1f})  US " + " ".join(f"{u}:({x:5.1f},{y:5.1f})" for u, x, y in us))
        print(f"{'':26s}THEM " + " ".join(f"{u}:({x:5.1f},{y:5.1f}){k}" for u, x, y, k in th))
        rows = m["trace"].get(c, [])
        print(f"{'':26s}ours " + " | ".join(f"#{r['unum']} " + ",".join(n['note'] for n in r.get('notes', [])) for r in sorted(rows, key=lambda r: r['unum'])))
