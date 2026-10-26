#!/usr/bin/env python3
"""Imitation data from kept replays: what would our candidate generator have
offered at each of the reference team's kicks, and which offer matches the
kick it actually made? Dev only (numpy allowed here, never in agent.py).

    .venv/bin/python dev/imitate.py extract --agent dev/snapshots/v22/agent.py \
        --glob 's15_stamnd_full_*' --out /tmp/imit.jsonl
    .venv/bin/python dev/imitate.py fit /tmp/imit.jsonl

extract: for every kick burst by the opponent ("them") in each replay, the
world is rebuilt from the kicker's point of view (mirrored so he attacks +x;
his team = "teammates", ours = "opponents"), our agent's candidate
generators run on it, and every candidate is written with its features. The
label is the candidate whose intended first ball velocity is closest to the
ball velocity after the burst (angle and speed), if close enough.
fit: conditional-logit ranking (softmax over the candidates of a decision),
reports how often our current Q and the fitted model pick the labelled one.
"""
import argparse
import glob
import json
import math
import os
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import analyze as A  # noqa: E402
import bench as B  # noqa: E402
from pyrusgeom.geom_2d import Vector2D  # noqa: E402

SP = B.SP
KINDS = ("shoot", "pass", "dribble", "knock", "hold", "clear")


def kick_rate(px, py, body, bx, by):
    d = math.hypot(bx - px, by - py)
    dir_diff = abs(((math.degrees(math.atan2(by - py, bx - px)) - body) + 180.0) % 360.0 - 180.0)
    dist = max(0.0, d - SP.player_size - SP.ball_size)
    r = SP.kick_power_rate * (1.0 - 0.25 * dir_diff / 180.0 - 0.25 * dist / SP.kickable_margin)
    return max(0.0, r)


def build_world(fr, side, unum, cycle):
    """World as the opponent kicker `unum` of `side` sees it, mirrored to attack +x."""
    sg = 1.0 if side == "l" else -1.0
    rot = 0.0 if side == "l" else 180.0
    bx, by, bvx, bvy = [v * sg for v in fr["ball"]]
    ball = Vector2D(bx, by)

    def mk(u, p):
        o = B.Obj(uniform_number=u, is_goalie=p["goalie"],
                  position=Vector2D(p["x"] * sg, p["y"] * sg),
                  velocity=Vector2D(p["vx"] * sg, p["vy"] * sg),
                  body_direction=((p["body"] + rot + 180.0) % 360.0) - 180.0,
                  ball_reach_steps=10, type_id=0, is_tackling=False, is_kicking=False)
        return o
    mates, opps, me = [], [], None
    for (sd, u), p in fr["players"].items():
        o = mk(u, p)
        if sd == side:
            if u == unum:
                me = o
            else:
                mates.append(o)
        else:
            opps.append(o)
    if me is None:
        return None
    mp = me.position
    d_ball = mp.dist(ball)
    me.__dict__.update(is_kickable=d_ball < SP.kickable_area, stamina=float(fr["players"][(side, unum)].get("stamina", 8000.0)),
                       stamina_capacity=130000.0, effort=1.0, recovery=1.0,
                       kick_rate=kick_rate(mp.x(), mp.y(), me.body_direction, bx, by),
                       tackle_probability=0.0, foul_probability=0.0, card=0, dist_from_ball=d_ball)
    for p in mates + opps:
        p.dist_from_self = p.position.dist(mp)
        p.dist_from_ball = p.position.dist(ball)
    field_opps = [o for o in opps if not o.is_goalie]
    xs = sorted((o.position.x() for o in opps), reverse=True)
    offside = max([0.0, bx] + xs[1:2])
    it = B.Obj(self_reach_steps=0, first_teammate_reach_steps=20, first_opponent_reach_steps=20,
               second_opponent_reach_steps=30, first_teammate_id=0, first_opponent_id=0)
    wm = B.Obj(cycle=cycle, self=me, ball=B.Obj(position=ball, velocity=Vector2D(bvx, bvy), dist_from_self=d_ball),
               teammates=mates, opponents=opps, offside_line_x=offside, our_defense_line_x=-30.0,
               their_defense_line_x=offside,
               kickable_teammate_existance=any(p.dist_from_ball < SP.kickable_area for p in mates if not p.is_goalie),
               kickable_opponent_existance=any(p.dist_from_ball < SP.kickable_area for p in field_opps),
               our_team_score=0, their_team_score=0, intercept_table=it, game_mode_type=2,
               our_goalie_uniform_number=1, their_goalie_uniform_number=1, last_kicker_uniform_number=0)
    return wm


def candidates(mod, wm):
    ag = mod.Agent1()
    agent = B.Obj(wm=wm, server_params=SP, budget=B.Budget(time.perf_counter()), memory=B.Obj())
    ag._prepare(agent)
    ag._roles(agent)
    nearest = ag._nearest_opp(wm)
    found = []

    def keep(q, kind, payload, p=None, v_ok=None, v_bad=None):
        found.append((q, kind, payload, p, v_ok, v_bad))
    gens = [ag._shots, lambda a, k: ag._cutback(a, nearest, k), ag._cross,
            lambda a, k: ag._outlet(a, nearest, k), lambda a, k: ag._job_passes(a, nearest, k),
            lambda a, k: ag._direct_passes(a, nearest, k), lambda a, k: ag._lead_passes(a, nearest, k),
            lambda a, k: ag._through_balls(a, nearest, k), lambda a, k: ag._push(a, nearest, k),
            lambda a, k: ag._knock_ons(a, nearest, k), lambda a, k: ag._dribbles(a, nearest, k),
            lambda a, k: ag._basics(a, nearest, k), lambda a, k: ag._ring_passes(a, nearest, k)]
    for g in gens:
        try:
            g(agent, keep)
        except Exception:
            pass
    return ag, agent, found, nearest


def intended_velocity(ag, agent, cand):
    """(speed, angle) of the first ball velocity this candidate asks for."""
    q, kind, payload, p, v_ok, v_bad = cand
    ball = agent.wm.ball.position
    if kind == "shoot":
        if isinstance(payload, tuple):
            aim, k, d = payload
            sp = 2.7 if k == "power" else 2.2
        else:
            aim, sp = payload, 2.5
        return sp, (aim - ball).th().degree()
    if kind in ("pass", "knock"):
        target, arrive = payload
        sp = ag._launch(ball.dist(target), arrive) or 2.0
        return sp, (target - ball).th().degree()
    if kind == "dribble":
        return 0.9, (payload - ball).th().degree()
    if kind == "hold":
        return 0.2, None
    if kind == "clear":
        return 2.7, None
    return None, None


def features(ag, agent, cand, nearest):
    q, kind, payload, p, v_ok, v_bad = cand
    ball = agent.wm.ball.position
    if kind in ("pass", "knock"):
        tgt = payload[0]
    elif kind == "shoot":
        tgt = payload[0] if isinstance(payload, tuple) else payload
    elif kind == "dribble":
        tgt = payload
    else:
        tgt = ball
    space = min((o.position.dist(tgt) for o in ag._opps if not o.is_goalie), default=20.0)
    goal = Vector2D(52.5, 0.0)
    f = {"k_" + kind: 1.0, "q": q, "p": p or 0.0, "v_ok": v_ok or 0.0, "v_bad": v_bad or 0.0,
         "gain": max(-20.0, min(30.0, tgt.x() - ball.x())) / 10.0,
         "closer": (ball.dist(goal) - tgt.dist(goal)) / 10.0,
         "space": min(space, 10.0) / 10.0, "dist": min(ball.dist(tgt), 40.0) / 10.0,
         "tx": tgt.x() / 52.5, "ty": abs(tgt.y()) / 34.0, "near": min(nearest, 10.0) / 10.0,
         "bx": ball.x() / 52.5}
    for k in ("space", "p", "gain"):
        f[kind + "_" + k] = f[k]
    return f


def extract(a):
    mod = B.load(a.agent)
    paths = []
    for g in a.glob:
        paths += sorted(glob.glob(os.path.join(A.BASE, "logs", g + ".rcg")))
    paths = paths[:a.max_matches]
    out = open(a.out, "w")
    nd = nl = 0
    for path in paths:
        try:
            m = A.load(path, a.team)
        except Exception:
            continue
        fbc = {}
        for fr in m["frames"]:
            fbc.setdefault(fr["c"], fr)
        opp_side = "r" if m["side"] == "l" else "l"
        for t in A.touches_of(m):
            if t["who"] != "them" or t["kind"] != "kick" or t["goalie"]:
                continue
            fr = fbc.get(t["c"] - 1)
            after = fbc.get(t["until"] + 1)
            if fr is None or after is None:
                continue
            wm = build_world(fr, opp_side, t["unum"], t["c"])
            if wm is None or not wm.self.is_kickable:
                continue
            sg = 1.0 if opp_side == "l" else -1.0
            avx, avy = after["ball"][2] * sg, after["ball"][3] * sg
            a_sp = math.hypot(avx, avy) / SP.ball_decay        # rcg velocity is after decay
            a_ang = math.degrees(math.atan2(avy, avx))
            ag, agent, found, nearest = candidates(mod, wm)
            if not found:
                continue
            best, best_d = None, 1e9
            rows = []
            for i, c in enumerate(found):
                sp, ang = intended_velocity(ag, agent, c)
                if sp is None:
                    d = 1e9
                elif ang is None:
                    d = (0.0 if (c[1] == "hold" and a_sp < 0.5) else 9.0)
                else:
                    d = abs(((a_ang - ang) + 180.0) % 360.0 - 180.0) / 8.0 + abs(a_sp - sp) / 0.6
                if d < best_d:
                    best, best_d = i, d
                rows.append(features(ag, agent, c, nearest))
            nd += 1
            label = best if best_d < a.tol else None
            if label is not None:
                nl += 1
            out.write(json.dumps({"stamp": m["stamp"], "c": t["c"], "label": label, "d": round(best_d, 2),
                                  "speed": round(a_sp, 2), "rows": rows}) + "\n")
        print(f"{os.path.basename(path)}: decisions {nd}, labelled {nl}", file=sys.stderr)
    out.close()


def fit(a):
    import numpy as np
    recs = [json.loads(l) for l in open(a.data)]
    recs = [r for r in recs if r["label"] is not None and len(r["rows"]) > 1]
    keys = sorted({k for r in recs for row in r["rows"] for k in row})
    idx = {k: i for i, k in enumerate(keys)}
    X = [np.array([[row.get(k, 0.0) for k in keys] for row in r["rows"]]) for r in recs]
    y = [r["label"] for r in recs]
    n = len(recs)
    split = int(n * 0.8)
    w = np.zeros(len(keys))
    lr, l2 = 0.05, 1e-3
    for ep in range(a.epochs):
        g_tot = 0.0
        for i in np.random.RandomState(ep).permutation(split):
            s = X[i] @ w
            s -= s.max()
            pr = np.exp(s); pr /= pr.sum()
            grad = X[i].T @ pr - X[i][y[i]] + l2 * w
            w -= lr * grad
    def acc(sel, use_q):
        hit = 0
        for i in sel:
            s = X[i][:, idx["q"]] if use_q else X[i] @ w
            hit += int(np.argmax(s) == y[i])
        return hit / max(1, len(sel))
    test = range(split, n)
    print(f"decisions labelled {n} (train {split}, test {n - split}); mean candidates {np.mean([len(x) for x in X]):.1f}")
    print(f"top-1 agreement on test: our Q {acc(test, True):.3f}   fitted ranker {acc(test, False):.3f}")
    kinds = {}
    for i in test:
        kinds[recs[i]["rows"][y[i]].get("k_pass", 0) and "pass" or next((k[2:] for k in recs[i]["rows"][y[i]] if k.startswith("k_")), "?")] = 0
    order = np.argsort(-np.abs(w))
    print("weights:", ", ".join(f"{keys[j]} {w[j]:+.2f}" for j in order[:30]))
    json.dump({k: float(w[idx[k]]) for k in keys}, open(a.out, "w"))
    print("saved", a.out)


def main():
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    e = sub.add_parser("extract")
    e.add_argument("--agent", required=True)
    e.add_argument("--glob", nargs="+", required=True)
    e.add_argument("--team", default="CAND")
    e.add_argument("--out", required=True)
    e.add_argument("--tol", type=float, default=2.5)
    e.add_argument("--max-matches", type=int, default=999)
    f = sub.add_parser("fit")
    f.add_argument("data")
    f.add_argument("--epochs", type=int, default=8)
    f.add_argument("--out", default="/dev/null")
    a = ap.parse_args()
    extract(a) if a.cmd == "extract" else fit(a)


if __name__ == "__main__":
    main()
