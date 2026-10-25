#!/usr/bin/env python3
"""Learn state values from kept replays. Dev only.

    .venv/bin/python dev/vtable.py --glob 's15_*_full_*' 's17_*_full_*' ... [--horizon 120]

At the start of every touch by one side (the moment a team has the ball at p):
  HAVE[xb][k]: P(that side scores next within HORIZON cycles) - P(the other
               side scores within HORIZON), for touches by US, where k = the
               number of opponent field players goal-side of the ball (0..4);
  LOSE[xb][k]: P(the opponent scores within HORIZON) when THEY win the ball
               from us at p, where k = number of OUR field players goal-side
               of the ball (between it and our goal, 0..4).
xb = ball x in our attacking frame, 7 bins of 15 m. Prints both tables with
counts, as Python literals for the agent.
"""
import argparse
import collections
import glob
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import analyze as A  # noqa: E402

NB = 7


def xbin(x):
    return max(0, min(NB - 1, int((x + 52.5) / 15.0)))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--glob", nargs="+", required=True)
    ap.add_argument("--team", default="CAND")
    ap.add_argument("--horizon", type=int, default=120)
    a = ap.parse_args()
    paths = []
    for g in a.glob:
        paths += sorted(glob.glob(os.path.join(A.BASE, "logs", g + ".rcg")))
    have = collections.defaultdict(lambda: [0, 0, 0])   # n, us, them
    lose = collections.defaultdict(lambda: [0, 0])      # n, them
    nm = 0
    for p in paths:
        try:
            m = A.load(p, a.team)
        except Exception:
            continue
        nm += 1
        sg = m["sgn"]
        fbc = {}
        for fr in m["frames"]:
            fbc.setdefault(fr["c"], fr)
        goals = [(c, w) for c, b, w in A.restarts(m) if b == "goal"]
        touches = A.touches_of(m)
        prev = None
        for t in touches:
            fr = fbc.get(t["c"])
            if fr is None or t["goalie"]:
                prev = t
                continue
            bx = fr["ball"][0] * sg
            later = [w for c, w in goals if t["c"] < c <= t["c"] + a.horizon]
            first = later[0] if later else None
            if t["who"] == "us":
                k = sum(1 for (sd, u), pl in fr["players"].items()
                        if sd != m["side"] and not pl["goalie"] and pl["x"] * sg > bx)
                cell = have[(xbin(bx), k)]
                cell[0] += 1
                cell[1] += first == "us"
                cell[2] += first == "them"
            elif prev is not None and prev["who"] == "us":
                k = sum(1 for (sd, u), pl in fr["players"].items()
                        if sd == m["side"] and not pl["goalie"] and pl["x"] * sg < bx)
                cell = lose[(xbin(bx), k)]
                cell[0] += 1
                cell[1] += first == "them"
            prev = t
    print(f"# {nm} matches, horizon {a.horizon}")
    print("# HAVE: P(we score first) - P(they score first); rows x bin (our goal -> theirs), cols opp goal-side 0..4")
    for xb in range(NB):
        print(f"x{xb}: " + "  ".join(
            f"{(have[(xb, k)][1] - have[(xb, k)][2]) / have[(xb, k)][0]:+.3f}({have[(xb, k)][0]})"
            if have[(xb, k)][0] else "   -   " for k in range(5)))
    print("# LOSE: P(they score) after they win it from us; cols = our field players goal-side 0..4")
    for xb in range(NB):
        print(f"x{xb}: " + "  ".join(
            f"{lose[(xb, k)][1] / lose[(xb, k)][0]:.3f}({lose[(xb, k)][0]})"
            if lose[(xb, k)][0] else "   -   " for k in range(5)))
    hv = {k: (round((v[1] - v[2]) / v[0], 3), v[0]) for k, v in sorted(have.items())}
    lv = {k: (round(v[1] / v[0], 3), v[0]) for k, v in sorted(lose.items())}
    print("V_HAVE_TAB = " + repr(hv))
    print("V_LOSE_TAB = " + repr(lv))


if __name__ == "__main__":
    main()
