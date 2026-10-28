#!/usr/bin/env python3
"""Run an agent's real decision code on worlds rebuilt from a replay. Dev only.

    .venv/bin/python dev/replay_probe.py logs/<stamp>.rcg --team CAND \
        --agent dev/snapshots/v21/agent.py --from 46 --to 80 [--every 2]

For every PlayOn frame in [from, to], each of our field players gets the
world of that frame (our team frame, full state, from the rcg) and the
agent's on_ball / off_ball runs on it, with the same agent object carried
from frame to frame (plans and commitments persist as in a match). Prints
per player the role note and the action it queued (with its target).
Approximations: the intercept table, cards and offside line are rebuilt
roughly; stamina, body angles and velocities come from the rcg.
"""
import argparse
import math
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(HERE)
sys.path.insert(0, HERE)
sys.path.insert(0, REPO)

import bench  # noqa: E402
from pyrusgeom.geom_2d import Vector2D  # noqa: E402

RE_SHOW = re.compile(r"^\(show\s+(-?\d+)\s+(.*)\)\s*$")
RE_TEAM = re.compile(r"^\(team\s+-?\d+\s+(\S+)\s+(\S+)\s+(\d+)\s+(\d+)")
RE_PLAYMODE = re.compile(r"^\(playmode\s+(-?\d+)\s+(\S+?)\)")
RE_BALL = re.compile(
    r"\(\(?b\)?\s+(-?[\d.eE+-]+)\s+(-?[\d.eE+-]+)"
    r"\s+(-?[\d.eE+-]+)\s+(-?[\d.eE+-]+)\)")
RE_PLAYER = re.compile(
    r"\(\((l|r)\s+(\d+)\)\s+(\d+)\s+(0x[0-9a-fA-F]+|\d+)\s+"
    r"(-?[\d.eE+-]+)\s+(-?[\d.eE+-]+)\s+(-?[\d.eE+-]+)\s+(-?[\d.eE+-]+)\s+"
    r"(-?[\d.eE+-]+)\s+(-?[\d.eE+-]+)")
RE_STAMINA = re.compile(r"\(s\s+(-?[\d.eE+-]+)")


def frames_of(path):
    names = {"l": "?", "r": "?"}
    score = {"l": 0, "r": 0}
    mode = "before_kick_off"
    out = []
    with open(path, errors="replace") as fin:
        fin.readline()
        for line in fin:
            if line.startswith("(playmode"):
                m = RE_PLAYMODE.match(line)
                if m:
                    mode = m.group(2)
                continue
            if line.startswith("(team"):
                m = RE_TEAM.match(line)
                if m:
                    names = {"l": m.group(1), "r": m.group(2)}
                    score = {"l": int(m.group(3)), "r": int(m.group(4))}
                continue
            if not line.startswith("(show"):
                continue
            m = RE_SHOW.match(line.rstrip("\n"))
            if not m:
                continue
            body = m.group(2)
            bm = RE_BALL.search(body)
            pl = {}
            for chunk in body.split("((")[1:]:
                mp = RE_PLAYER.search("((" + chunk)
                if not mp:
                    continue
                side, unum, _t, st, x, y, vx, vy, bd, _nk = mp.groups()
                st = int(st, 16) if st.startswith("0x") else int(st)
                if st == 0:
                    continue
                sm = RE_STAMINA.search(chunk)
                pl[(side, int(unum))] = dict(x=float(x), y=float(y), vx=float(vx), vy=float(vy),
                                            body=float(bd), st=st,
                                            stamina=float(sm.group(1)) if sm else 8000.0)
            out.append((int(m.group(1)), mode, [float(bm.group(i)) for i in range(1, 5)],
                        pl, dict(score)))
    return names, out


def build(frame, us, unum, sp, cycle):
    """wm for our player `unum` in our team frame."""
    _c, _mode, b, pl, score = frame
    f = 1.0 if us == "l" else -1.0

    def obj(key, d):
        side, u = key
        body = d["body"] if us == "l" else (d["body"] + 180.0 + 180.0) % 360.0 - 180.0
        return bench.Obj(uniform_number=u, is_goalie=(u == 1),
                         position=Vector2D(d["x"] * f, d["y"] * f),
                         velocity=Vector2D(d["vx"] * f, d["vy"] * f),
                         body_direction=body, ball_reach_steps=0, type_id=0,
                         is_tackling=False, is_kicking=False, stamina=d["stamina"])
    ball = Vector2D(b[0] * f, b[1] * f)
    bvel = Vector2D(b[2] * f, b[3] * f)
    mates, opps, me = [], [], None
    for key, d in pl.items():
        o = obj(key, d)
        o.dist_from_ball = o.position.dist(ball)
        if key[0] == us:
            if key[1] == unum:
                me = o
            else:
                mates.append(o)
        else:
            opps.append(o)
    if me is None:
        return None
    d_ball = me.position.dist(ball)
    kr = sp.kickable_area
    me.__dict__.update(is_kickable=d_ball < kr, stamina_capacity=130000.0, effort=1.0,
                       recovery=1.0, kick_rate=0.027 if d_ball < kr else 0.0,
                       tackle_probability=(max(0.0, 1.0 - d_ball / 2.0) ** 6) if d_ball < 2.0 else 0.0,
                       foul_probability=(max(0.0, 1.0 - d_ball / 2.0) ** 10) if d_ball < 2.0 else 0.0,
                       card=0, dist_from_ball=d_ball)
    for p in mates + opps:
        p.dist_from_self = p.position.dist(me.position)
    kick_mate = any(p.dist_from_ball < kr for p in mates if not p.is_goalie)
    kick_opp = any(p.dist_from_ball < kr for p in opps)
    field_opps = [o for o in opps if not o.is_goalie]
    offside = max([0.0, ball.x()] + sorted((o.position.x() for o in opps), reverse=True)[1:2])
    it = bench.Obj(self_reach_steps=10, first_teammate_reach_steps=10,
                   first_opponent_reach_steps=10, second_opponent_reach_steps=50,
                   first_teammate_id=0, first_opponent_id=0)
    ours = score[us]
    theirs = score["r" if us == "l" else "l"]
    return bench.Obj(cycle=cycle, self=me,
                     ball=bench.Obj(position=ball, velocity=bvel, dist_from_self=d_ball),
                     teammates=mates, opponents=opps, offside_line_x=offside,
                     our_defense_line_x=min([ball.x()] + [p.position.x() for p in mates if not p.is_goalie]),
                     their_defense_line_x=offside,
                     kickable_teammate_existance=kick_mate, kickable_opponent_existance=kick_opp,
                     our_team_score=ours, their_team_score=theirs, intercept_table=it,
                     game_mode_type=2, our_goalie_uniform_number=1, their_goalie_uniform_number=1,
                     last_kicker_uniform_number=0, last_set_play_start_time=0,
                     last_kick_side=0, our_side=1 if us == "l" else 2, stoped_cycle=0,
                     time_stopped=0, set_play_count=0, game_mode_side=0)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("rcg")
    ap.add_argument("--team", default="CAND")
    ap.add_argument("--agent", default=os.path.join(REPO, "dev/snapshots/v21/agent.py"))
    ap.add_argument("--from", dest="c0", type=int, required=True)
    ap.add_argument("--to", dest="c1", type=int, required=True)
    ap.add_argument("--every", type=int, default=1)
    a = ap.parse_args()
    names, frames = frames_of(a.rcg)
    us = "l" if names["l"] == a.team else "r"
    mod = bench.load(a.agent)
    notes = []
    acts = []

    def note(agent, what, **kw):
        notes.append((what, kw))
    mod.note = note
    rec = mod.Action

    def wrap(name):
        def f(agent, *args, **kw):
            tgt = next((v for v in list(args) + list(kw.values()) if isinstance(v, Vector2D)), None)
            acts.append((name, None if tgt is None else (round(tgt.x(), 1), round(tgt.y(), 1))))
        return staticmethod(f)
    for name in ("kick", "kick_one_step", "dribble", "hold", "clear", "advance_ball",
                 "stop_ball", "go_to_point", "intercept", "tackle", "turn_to_point",
                 "turn_to_angle", "turn_to_ball"):
        setattr(rec, name, wrap(name))
    agents = {u: getattr(mod, "Agent1")() for u in (2, 3, 4, 5)}
    sp = bench.SP
    f = 1.0 if us == "l" else -1.0
    last_c = None
    for frame in frames:
        c, mode, b, pl, _s = frame
        if mode != "play_on" or c < a.c0 or c > a.c1 or c == last_c:
            continue
        last_c = c
        if (c - a.c0) % a.every:
            continue
        print(f"c{c} ball ({b[0] * f:.1f},{b[1] * f:.1f}) v({b[2] * f:.2f},{b[3] * f:.2f})  "
              f"them: " + " ".join(f"{u}({d['x'] * f:.1f},{d['y'] * f:.1f})"
                                   for (s, u), d in sorted(pl.items()) if s != us and u != 1))
        for u in (2, 3, 4, 5):
            wm = build(frame, us, u, sp, c)
            if wm is None:
                continue
            del notes[:]
            del acts[:]
            agent = bench.Obj(wm=wm, server_params=sp, budget=bench.Budget(__import__("time").perf_counter()),
                              memory=bench.Obj())
            try:
                if wm.self.is_kickable:
                    agents[u].on_ball(agent)
                else:
                    agents[u].off_ball(agent)
            except Exception as exc:
                notes.append(("EXC", {"e": repr(exc)[:80]}))
            lab = ",".join(n for n, _kw in notes)
            print(f"   {u} at ({wm.self.position.x():5.1f},{wm.self.position.y():5.1f}) "
                  f"st {wm.self.stamina:5.0f}  {lab:<22} {acts}")


if __name__ == "__main__":
    main()
