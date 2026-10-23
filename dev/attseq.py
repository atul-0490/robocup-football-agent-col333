#!/usr/bin/env python3
"""Print our possessions that reach the attacking third, frame by frame.
    .venv/bin/python dev/attseq.py <stamp> [--max 3] [--step 3] [--team CAND]"""
import argparse, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import analyze as A
ap = argparse.ArgumentParser(); ap.add_argument("stamp"); ap.add_argument("--max", type=int, default=3)
ap.add_argument("--step", type=int, default=3); ap.add_argument("--team", default="CAND")
a = ap.parse_args()
m = A.load(a.stamp, a.team)
fbc = {}
for fr in m["frames"]:
    fbc.setdefault(fr["c"], fr)
shown = 0
for s in A.spells(m, A.touches_of(m)):
    if s["who"] != "us" or max(t["x"] for t in s["touches"]) < 17.5:
        continue
    shown += 1
    if shown > a.max:
        break
    print(f"==== our spell {s['start_c']}..{s['end_c']}  end={s['end']}")
    for c in range(s["start_c"], s["end_c"] + 4, a.step):
        fr = fbc.get(c)
        if not fr:
            continue
        sg = m["sgn"]; bx, by = fr["ball"][0] * sg, fr["ball"][1] * sg
        us = sorted((u, p["x"] * sg, p["y"] * sg) for (sd, u), p in fr["players"].items() if sd == m["side"] and not p["goalie"])
        th = sorted((u, p["x"] * sg, p["y"] * sg) for (sd, u), p in fr["players"].items() if sd != m["side"])
        print(f"c{c:5d} ball({bx:5.1f},{by:5.1f}) US " + " ".join(f"{u}:({x:5.1f},{y:5.1f})" for u, x, y in us))
        print(f"{'':24s}THEM " + " ".join(f"{u}:({x:5.1f},{y:5.1f})" for u, x, y in th))
        rows = m["trace"].get(c, [])
        print(f"{'':24s}ours " + " | ".join(f"#{r['unum']} " + ",".join(n['note'] + (f"@{n.get('x')}" if 'x' in n else '') for n in r.get('notes', [])) for r in sorted(rows, key=lambda r: r['unum'])))
