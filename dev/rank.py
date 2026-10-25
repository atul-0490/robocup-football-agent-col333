#!/usr/bin/env python3
"""Rank arms against a pooled control. Dev only.
    .venv/bin/python dev/rank.py --ctl t18_ctlA_full t18_ctlB_full s17_foulz_full --arms 't18_*_full'
Prints N, GD +- SE, GF, GA, fouls/m, Y/m, and delta +- SE vs the pooled control."""
import argparse, glob, json, math, os
HERE = os.path.dirname(os.path.abspath(__file__))

def rows(tag):
    p = os.path.join(HERE, "results", tag + ".jsonl")
    out = []
    if os.path.exists(p):
        for l in open(p):
            r = json.loads(l)
            if r.get("valid"):
                out.append(r)
    return out

def st(rs):
    n = len(rs)
    if n == 0:
        return None
    g = [r["gd"] for r in rs]
    m = sum(g) / n
    sd = math.sqrt(sum((x - m) ** 2 for x in g) / max(1, n - 1))
    fouls = sum(r.get("cand_rules", {}).get("foul_charge", 0) for r in rs) / n
    y = sum(r.get("cand_rules", {}).get("yellow", 0) for r in rs) / n
    return dict(n=n, m=m, se=sd / math.sqrt(n), gf=sum(r["gf"] for r in rs) / n,
                ga=sum(r["ga"] for r in rs) / n, fouls=fouls, y=y,
                w=sum(1 for x in g if x > 0), d=sum(1 for x in g if x == 0))

ap = argparse.ArgumentParser()
ap.add_argument("--ctl", nargs="+", required=True)
ap.add_argument("--arms", nargs="+", required=True)
a = ap.parse_args()
ctl = st([r for t in a.ctl for r in rows(t)])
print(f"control pooled: N={ctl['n']} GD {ctl['m']:+.2f} ± {ctl['se']:.2f}  GF {ctl['gf']:.2f} GA {ctl['ga']:.2f}")
tags = []
for pat in a.arms:
    for p in sorted(glob.glob(os.path.join(HERE, "results", pat + ".jsonl"))):
        t = os.path.basename(p)[:-6]
        if t not in tags and t not in a.ctl:
            tags.append(t)
res = []
for t in tags:
    s = st(rows(t))
    if s:
        d = s["m"] - ctl["m"]
        sed = math.sqrt(s["se"] ** 2 + ctl["se"] ** 2)
        res.append((d, t, s, sed))
for d, t, s, sed in sorted(res, reverse=True):
    print(f"{t:28s} N={s['n']:3d} GD {s['m']:+.2f} ± {s['se']:.2f}  GF {s['gf']:.2f} GA {s['ga']:.2f}  "
          f"W/D {s['w']}/{s['d']}  fouls {s['fouls']:.2f} Y {s['y']:.2f}  Δ {d:+.2f} ± {sed:.2f}  z {d/sed:+.1f}")
