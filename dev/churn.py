#!/usr/bin/env python3
"""Defensive role churn: how often a player's off-ball task label changes.
    .venv/bin/python dev/churn.py 'd10_full_*' ['r3_h8_full_*' ...]"""
import glob, json, os, sys
BASE = os.path.expanduser("~/col333a3")
DEF = ("press", "sweep", "intercept", "cover", "screen", "near")
for pat in sys.argv[1:]:
    sw = cyc = 0
    for d in glob.glob(os.path.join(BASE, "runlogs", "trace", pat, "CAND")):
        for f in glob.glob(os.path.join(d, "*.jsonl")):
            prev = None; pc = None
            for line in open(f):
                r = json.loads(line)
                labs = [n["note"] for n in r.get("notes", []) if n["note"].startswith("man") or n["note"] in DEF]
                if not labs:
                    prev = None; continue
                lab = labs[-1]
                if prev is not None and pc == r["c"] - 1:
                    cyc += 1
                    sw += lab != prev
                prev, pc = lab, r["c"]
    print(f"{pat:<20} defending decisions {cyc:7d}  switches/100 {100.0 * sw / max(1, cyc):5.1f}")
