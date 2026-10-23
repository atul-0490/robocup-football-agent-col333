#!/usr/bin/env python3
"""Calibrate an agent's shot model on REAL shots (both teams) from kept logs.

    .venv/bin/python dev/shotcal.py dev/snapshots/v12/agent.py --glob 'a2_v12xg_full_*'

For every kick after which the free ball would enter the goal (on target),
rebuild the world from the SHOOTER's side at the cycle after the kick and run
the agent's _goal_p with the real ball velocity (delay 0). Compares the
predicted P(goal) with the outcome (goal within the flight time + 6 cycles).
Both keepers run the same HELIOS goalie code, so the opponent's shots are
valid calibration data for our own.
"""
import argparse, collections, glob, math, os, sys
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import analyze as A, bench as B, shotprobe as S, attack as T  # noqa: E401,E402
from pyrusgeom.geom_2d import Vector2D  # noqa: E402

ap = argparse.ArgumentParser(); ap.add_argument("agent"); ap.add_argument("--glob", required=True)
ap.add_argument("--team", default="CAND")
a = ap.parse_args()
mod = B.load(a.agent)
bins = collections.defaultdict(lambda: [0, 0])
rows = []
for f in sorted(glob.glob(os.path.join(A.BASE, "logs", a.glob + ".rcg"))):
    m = A.load(os.path.basename(f)[:-4], a.team)
    fbc = {}
    for fr in m["frames"]:
        fbc.setdefault(fr["c"], fr)
    goals = [(c, w) for c, b, w in A.restarts(m) if b == "goal"]
    for t in A.touches_of(m):
        if t["kind"] != "kick" or t["goalie"]:
            continue
        fr1 = fbc.get(t["until"] + 1)
        if fr1 is None:
            continue
        s = T.team_view(m, t["who"])
        bx, by, bvx, bvy = (v * s for v in fr1["ball"])
        on, yline, n = T.shot_path(bx, by, bvx, bvy, s)
        if not on:
            continue
        side = m["side"] if t["who"] == "us" else ("r" if m["side"] == "l" else "l")
        if (side, t["unum"]) not in fr1["players"]:
            continue
        wm = S.world_from(fr1, side, s, t["unum"])
        ag = mod.Agent1()
        agent = B.Obj(wm=wm, server_params=B.SP, budget=B.Budget(__import__("time").perf_counter()), memory=B.Obj())
        try:
            ag._prepare(agent)
        except Exception:
            continue
        gk = ag._gk
        field = [o for o in ag._opps if not o.is_goalie]
        ball = Vector2D(bx, by)
        ang = math.degrees(math.atan2(bvy, bvx))
        # _goal_p moves the ball by `speed` first, then decays; the state at c+1
        # is already past the first move, so feed the current speed.
        p = ag._goal_p(ball, ang, math.hypot(bvx, bvy), 0, gk, field)
        scored = any(t["c"] < c <= t["until"] + n + 6 and w == t["who"] for c, w in goals)
        dist = math.hypot(52.5 - bx, by)
        k = min(9, int(p * 10))
        bins[(t["who"], k)][0] += scored
        bins[(t["who"], k)][1] += 1
        rows.append((t["who"], round(p, 2), scored, round(dist, 1), round(math.hypot(bvx, bvy), 2)))
for who in ("them", "us"):
    print(f"{who}: predicted P(goal) bin -> actual goal rate")
    for k in range(10):
        b = bins.get((who, k))
        if b:
            print(f"   p~{k/10:.1f}  n={b[1]:3d}  scored {b[0]/b[1]:.2f}")
tot = [r for r in rows if r[0] == "them"]
if tot:
    print(f"them: n={len(tot)} mean predicted {sum(r[1] for r in tot)/len(tot):.2f}  actual {sum(r[2] for r in tot)/len(tot):.2f}")
    sv = [r for r in tot if r[1] <= mod.P['P_GOAL_SAVED'] + 1e-9]
    print(f"  predicted 'saved' (p<=P_GOAL_SAVED): n={len(sv)}, actually scored {sum(r[2] for r in sv)}; their mean dist {sum(r[3] for r in sv)/max(1,len(sv)):.1f}")
