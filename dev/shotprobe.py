#!/usr/bin/env python3
"""Replay logged on-ball situations through an agent's shot evaluator. Dev only.

    .venv/bin/python dev/shotprobe.py dev/snapshots/v12/agent.py --glob 'a1_v12_full_*'

For every cycle where our player was kickable in the attacking third (from
the trace), rebuild the full-state world from the rcg frame (positions,
velocities, bodies, the real kick_rate formula) and run the agent's
_goal_p on each aim point and kick type. Reports why shots are rejected
(field player reaches the path / keeper first / wide / accepted with p),
so the shot model can be checked against what really happened.
"""
import argparse
import collections
import glob
import math
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import analyze as A   # noqa: E402
import bench as B     # noqa: E402
from pyrusgeom.geom_2d import Vector2D  # noqa: E402
from pyrusgeom.angle_deg import AngleDeg  # noqa: E402

SP = B.SP


def kick_rate(px, py, body, bx, by):
    d = math.hypot(bx - px, by - py) - SP.player_size - SP.ball_size
    ang = abs((math.degrees(math.atan2(by - py, bx - px)) - body + 180) % 360 - 180)
    return max(0.0, SP.kick_power_rate * (1.0 - 0.25 * ang / 180.0 - 0.25 * max(0.0, d) / SP.kickable_margin))


def world_from(fr, side, sgn, me_unum):
    def P(p, unum, goalie):
        return B.Obj(uniform_number=unum, is_goalie=goalie,
                     position=Vector2D(p["x"] * sgn, p["y"] * sgn),
                     velocity=Vector2D(p["vx"] * sgn, p["vy"] * sgn),
                     body_direction=((p["body"] + (180.0 if sgn < 0 else 0.0) + 180) % 360) - 180,
                     ball_reach_steps=0, type_id=0, is_tackling=False, is_kicking=False)
    us, them, me = [], [], None
    for (sd, u), p in fr["players"].items():
        o = P(p, u, p["goalie"])
        if sd == side:
            if u == me_unum:
                me = o
            else:
                us.append(o)
        else:
            them.append(o)
    bx, by, bvx, bvy = (v * sgn for v in fr["ball"])
    ball = Vector2D(bx, by)
    me.__dict__.update(is_kickable=True, stamina=8000.0, stamina_capacity=100000.0, effort=1.0,
                       recovery=1.0, kick_rate=kick_rate(me.position.x(), me.position.y(),
                                                         me.body_direction, bx, by),
                       tackle_probability=0.0, foul_probability=0.0, card=0,
                       dist_from_ball=me.position.dist(ball))
    for p in us + them:
        p.dist_from_self = p.position.dist(me.position)
        p.dist_from_ball = p.position.dist(ball)
    it = B.Obj(self_reach_steps=0, first_teammate_reach_steps=10, first_opponent_reach_steps=10)
    return B.Obj(cycle=fr["c"], self=me, ball=B.Obj(position=ball, velocity=Vector2D(bvx, bvy),
                                                    dist_from_self=me.position.dist(ball)),
                 teammates=us, opponents=them, offside_line_x=40.0, our_defense_line_x=-30.0,
                 their_defense_line_x=40.0, kickable_teammate_existance=False,
                 kickable_opponent_existance=False, our_team_score=0, their_team_score=0,
                 intercept_table=it, game_mode_type=2, our_goalie_uniform_number=1,
                 their_goalie_uniform_number=1, last_kicker_uniform_number=0)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("agent")
    ap.add_argument("--glob", required=True)
    ap.add_argument("--team", default="CAND")
    ap.add_argument("--minx", type=float, default=17.5)
    a = ap.parse_args()
    mod = B.load(a.agent)
    why = collections.Counter()
    best_p = collections.Counter()
    dist_hist = collections.Counter()
    n_states = 0
    for f in sorted(glob.glob(os.path.join(A.BASE, "logs", a.glob + ".rcg"))):
        m = A.load(os.path.basename(f)[:-4], a.team)
        fbc = {}
        for fr in m["frames"]:
            fbc.setdefault(fr["c"], fr)
        for c, rows in m["trace"].items():
            for r in rows:
                if not r.get("kickable") or r["ball"][0] < a.minx:
                    continue
                fr = fbc.get(c)
                if fr is None or (m["side"], r["unum"]) not in fr["players"]:
                    continue
                wm = world_from(fr, m["side"], m["sgn"], r["unum"])
                ag = mod.Agent1()
                agent = B.Obj(wm=wm, server_params=SP, budget=B.Budget(__import__("time").perf_counter()),
                              memory=B.Obj())
                try:
                    ag._prepare(agent)
                except Exception as exc:
                    why["prepare-error:" + type(exc).__name__] += 1
                    continue
                n_states += 1
                ph = ag._ph
                ball = wm.ball.position
                dgoal = ball.dist(Vector2D(ph.half, 0.0))
                dist_hist[int(dgoal // 5 * 5)] += 1
                gk = ag._gk
                field = [o for o in ag._opps if not o.is_goalie]
                rate = wm.self.kick_rate
                lim = ph.goal_half - mod.P["SHOT_POST_IN"]
                bestp = 0.0
                chal = min((ag._cycles(o.position, o.velocity, ball, ph.tackle_d - 0.4,
                                       body=o.body_direction, limit=6) for o in ag._opps), default=99)
                for k in range(9):
                    y = -lim + 2 * lim * k / 8
                    aim = Vector2D(ph.half, y)
                    ang = (aim - ball).th().degree()
                    one = mod.Tools.calc_max_velocity(AngleDeg(ang), rate, ag._ball_vec(agent), SP).r()
                    for speed, d, kind in ((one, 0, "one"), (mod.P["POWER_SPEED"], 1 if one >= 1.5 else 2, "power")):
                        if kind == "one" and speed < mod.P["SHOT_MIN_SPEED"]:
                            why[kind + ":too-slow"] += 1
                            continue
                        if kind == "power" and chal <= d + 1:
                            why[kind + ":challenged"] += 1
                            continue
                        # replicate _goal_p with reasons
                        p = ag._goal_p(ball, ang, speed, d, gk, field)
                        if p == 0.0:
                            # find reason
                            blocked = False
                            px, py = ball.x(), ball.y()
                            vx, vy = speed * math.cos(math.radians(ang)), speed * math.sin(math.radians(ang))
                            for nn in range(1, 40):
                                px += vx; py += vy; vx *= ph.ball_decay; vy *= ph.ball_decay
                                if px >= ph.half:
                                    break
                                if nn >= 2 and ag._someone_there(field, Vector2D(px, py), nn + d, 0.9):
                                    blocked = True
                                    break
                            why[kind + (":blocked" if blocked else ":wide/slow")] += 1
                        elif p <= mod.P["P_GOAL_SAVED"] + 1e-9:
                            why[kind + ":keeper"] += 1
                        else:
                            why[kind + ":ok"] += 1
                            bestp = max(bestp, p)
                best_p[round(bestp, 1)] += 1
    print(f"{n_states} on-ball states in the attacking third (x > {a.minx})")
    print("  distance to goal centre:", dict(sorted(dist_hist.items())))
    print("  per aim x kick type:", dict(sorted(why.items())))
    print("  best shot p per state:", dict(sorted(best_p.items())))


if __name__ == "__main__":
    main()
