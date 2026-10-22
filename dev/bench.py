#!/usr/bin/env python3
"""Fuzz and time an agent on random synthetic full-state worlds. Dev only.

    .venv/bin/python dev/bench.py dev/snapshots/v1/agent.py -n 3000 [--seed 1]

No server, no proxy: Action and note are replaced by recorders, and Tools
by a stub that implements the helpers our agents call (the real
calc_max_velocity / points_around, a fixed home_position). Each scenario
runs a few consecutive cycles for players 2..5 so that state kept on
`self` (plans, commitments) is exercised too.

Counts as a failure:
  * an exception escaping on_ball/off_ball (would void a real match);
  * an "*-error" note (an exception the agent caught internally);
  * a decision that queues no action at all (the player would coast);
  * a call to a Tools helper the stub does not provide.
Reports per-decision CPU p50/p95/p99/max for on_ball and off_ball.
"""
import argparse
import importlib.util
import json
import math
import os
import random
import sys
import time
from collections import Counter

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(HERE)
sys.path.insert(0, REPO)

from pyrusgeom.geom_2d import Vector2D          # noqa: E402
from src.utils.tools import Tools as _RealTools  # noqa: E402
from src.student.interface import Tools as _IfaceTools  # noqa: E402


class Obj:
    def __init__(*args, **kw):
        args[0].__dict__.update(kw)


SP = Obj(**json.load(open(os.path.join(HERE, "server_params.json"))))


class Rec:
    """Stand-in for Action: records what was queued."""
    queue = []

    def __getattr__(self, name):
        raise AttributeError(name)


def _mk_action():
    class Action:
        pass
    for name in ("kick", "kick_one_step", "dribble", "hold", "clear", "advance_ball",
                 "stop_ball", "go_to_point", "intercept", "tackle", "turn_to_point",
                 "turn_to_angle", "turn_to_ball"):
        def f(agent, *a, _n=name, **kw):
            for v in list(a) + list(kw.values()):
                if isinstance(v, float) and not math.isfinite(v):
                    raise ValueError(f"{_n}: non-finite argument {v}")
                if isinstance(v, Vector2D) and not (math.isfinite(v.x()) and math.isfinite(v.y())):
                    raise ValueError(f"{_n}: non-finite target")
            Rec.queue.append(_n)
        setattr(Action, name, staticmethod(f))
    return Action


class MissingTool(Exception):
    pass


def _mk_tools():
    class Tools:
        @staticmethod
        def home_position(agent):
            u = agent.wm.self.uniform_number
            return Vector2D(-30.0 + 12.0 * (u - 2), (-1) ** u * 8.0)

        @staticmethod
        def points_around(center, radius, n, start_deg=0.0):
            return _IfaceTools.points_around(center, radius, n, start_deg)

        @staticmethod
        def calc_max_velocity(angle, krate, ball_vel, sp):
            return _RealTools.calc_max_velocity(angle, krate, ball_vel, sp)

        @staticmethod
        def get_opponent_goalie(agent):
            return next((o for o in agent.wm.opponents if o.is_goalie), None)

        @staticmethod
        def nearest_to(players, point):
            return min(players, key=lambda p: p.position.dist2(point), default=None)

        def __getattr__(self, name):
            raise MissingTool(name)

    class Meta(type):
        def __getattr__(cls, name):
            raise MissingTool(name)

    return Meta("Tools", (Tools,), {})


NOTES = []


def _note(agent, what, **fields):
    NOTES.append(what)


def load(path):
    spec = importlib.util.spec_from_file_location("cand", path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    mod.Action = _mk_action()
    mod.Tools = _mk_tools()
    mod.note = _note
    return mod


# ---------------------------------------------------------------- worlds

def rvec(rng, sx, sy):
    return Vector2D(rng.uniform(-sx, sx), rng.uniform(-sy, sy))


def player(rng, unum, pos, goalie=False):
    sp = rng.choice((0.0, rng.uniform(0, 1.05)))
    ang = rng.uniform(-180, 180)
    return Obj(uniform_number=unum, is_goalie=goalie, position=pos,
               velocity=Vector2D.polar2vector(sp, ang),
               body_direction=rng.uniform(-180, 180),
               ball_reach_steps=rng.randint(0, 60), type_id=0,
               is_tackling=False, is_kicking=False)


def world(rng, cycle, kickable_me):
    """One random but plausible full-state world, in our team frame."""
    n_mates = rng.choice((3, 3, 3, 2, 1))          # sometimes a player down
    n_opps = rng.choice((4, 4, 4, 3, 2, 0))
    style = rng.random()
    if style < 0.15:          # corner / touchline
        ball = Vector2D(rng.choice((-1, 1)) * rng.uniform(45, 52.4),
                        rng.choice((-1, 1)) * rng.uniform(25, 33.9))
    elif style < 0.3:         # our box
        ball = Vector2D(rng.uniform(-52.4, -36), rng.uniform(-20, 20))
    elif style < 0.45:        # their box
        ball = Vector2D(rng.uniform(36, 52.4), rng.uniform(-20, 20))
    else:
        ball = rvec(rng, 52.4, 33.9)
    bvel = Vector2D.polar2vector(rng.choice((0.0, rng.uniform(0, 3.0))), rng.uniform(-180, 180))
    me_unum = rng.randint(2, 5)
    if kickable_me:
        me_pos = ball + Vector2D.polar2vector(rng.uniform(0.0, 1.0), rng.uniform(-180, 180))
    else:
        me_pos = ball + Vector2D.polar2vector(rng.uniform(1.2, 40), rng.uniform(-180, 180))
    clamp = lambda v: Vector2D(max(-54, min(54, v.x())), max(-35, min(35, v.y())))
    me_pos = clamp(me_pos)
    me = player(rng, me_unum, me_pos)
    d_ball = me_pos.dist(ball)
    me.__dict__.update(
        is_kickable=kickable_me, stamina=rng.uniform(500, 8000),
        stamina_capacity=rng.uniform(0, 130600),
        effort=rng.uniform(0.6, 1.0), recovery=1.0,
        kick_rate=rng.choice((0.0, rng.uniform(0.005, 0.027))) if kickable_me else 0.0,
        tackle_probability=(max(0.0, 1.0 - d_ball / 2.0) ** 6) if d_ball < 2.0 else 0.0,
        foul_probability=(max(0.0, 1.0 - d_ball / 2.0) ** 10) if d_ball < 2.0 else 0.0,
        card=rng.choice((0, 0, 0, 1)), dist_from_ball=d_ball, is_goalie=False)
    others = [u for u in (2, 3, 4, 5) if u != me_unum]
    rng.shuffle(others)
    mates = [player(rng, 1, Vector2D(-50, rng.uniform(-5, 5)), goalie=True)]
    for u in sorted(others[:n_mates]):
        pos = ball + Vector2D.polar2vector(rng.choice((0.5, rng.uniform(0, 30))), rng.uniform(-180, 180))
        mates.append(player(rng, u, clamp(pos)))
    opps = [player(rng, 1, Vector2D(rng.uniform(40, 52.4), rng.uniform(-8, 8)), goalie=True)]
    for u in range(2, 2 + n_opps):
        pos = ball + Vector2D.polar2vector(rng.choice((0.6, rng.uniform(0, 30))), rng.uniform(-180, 180))
        opps.append(player(rng, u, clamp(pos)))
    if rng.random() < 0.05:
        opps.append(Obj(uniform_number=0, is_goalie=False, position=Vector2D(0, 0),
                        velocity=Vector2D(0, 0), body_direction=0.0, ball_reach_steps=0))
    for p in mates + opps:
        p.dist_from_self = p.position.dist(me_pos)
        p.dist_from_ball = p.position.dist(ball)
    kick_mate = any(p.dist_from_ball < SP.kickable_area for p in mates if not p.is_goalie)
    kick_opp = any(p.dist_from_ball < SP.kickable_area for p in opps if p.uniform_number > 0)
    field_opps = [o for o in opps if o.uniform_number > 0 and not o.is_goalie]
    offside = max([0.0, ball.x()] + sorted((o.position.x() for o in field_opps), reverse=True)[1:2])
    it = Obj(self_reach_steps=rng.randint(0, 40), first_teammate_reach_steps=rng.randint(0, 40),
             first_opponent_reach_steps=rng.randint(0, 40), second_opponent_reach_steps=50,
             first_teammate_id=0, first_opponent_id=0)
    wm = Obj(cycle=cycle, self=me, ball=Obj(position=ball, velocity=bvel, dist_from_self=d_ball),
             teammates=mates, opponents=opps, offside_line_x=offside,
             our_defense_line_x=-30.0, their_defense_line_x=offside,
             kickable_teammate_existance=kick_mate, kickable_opponent_existance=kick_opp,
             our_team_score=rng.randint(0, 3), their_team_score=rng.randint(0, 6),
             intercept_table=it, game_mode_type=2, our_goalie_uniform_number=1,
             their_goalie_uniform_number=1, last_kicker_uniform_number=0)
    return wm


class Budget:
    def __init__(self, t0):
        self.t0 = t0

    @property
    def remaining_ms(self):
        return 60000.0

    @property
    def decision_remaining_ms(self):
        return max(0.0, 1000.0 - (time.perf_counter() - self.t0) * 1000.0)


def pct(xs, p):
    if not xs:
        return 0.0
    xs = sorted(xs)
    return xs[min(len(xs) - 1, int(round(p / 100.0 * (len(xs) - 1))))]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("agent")
    ap.add_argument("-n", type=int, default=2000, help="scenarios")
    ap.add_argument("--steps", type=int, default=3, help="consecutive cycles per scenario")
    ap.add_argument("--seed", type=int, default=1)
    ap.add_argument("--cls", default="Agent1")
    a = ap.parse_args()
    mod = load(a.agent)
    rng = random.Random(a.seed)
    agents = {u: getattr(mod, a.cls)() for u in (2, 3, 4, 5)}
    times = {"on": [], "off": []}
    fails = Counter()
    examples = {}
    cycle = 50
    for sc in range(a.n):
        kick = rng.random() < 0.45
        for step in range(a.steps):
            cycle += 1
            wm = world(rng, cycle, kick)
            ag = agents[wm.self.uniform_number]
            t0 = time.perf_counter()
            agent = Obj(wm=wm, server_params=SP, budget=Budget(t0), memory=Obj())
            Rec.queue = []
            del NOTES[:]
            c0 = time.process_time()
            try:
                if kick:
                    ag.on_ball(agent)
                else:
                    ag.off_ball(agent)
            except MissingTool as exc:
                fails["missing-tool:" + str(exc)] += 1
            except Exception as exc:
                key = f"raised:{type(exc).__name__}:{exc}"[:120]
                fails[key] += 1
                examples.setdefault(key, (sc, step))
            dt = (time.process_time() - c0) * 1000.0
            times["on" if kick else "off"].append(dt)
            for n in NOTES:
                if n.endswith("error"):
                    fails["note:" + n] += 1
            if not Rec.queue:
                fails["no-action:" + ("on" if kick else "off")] += 1
    total = sum(len(v) for v in times.values())
    print(f"{a.agent}: {total} decisions ({len(times['on'])} on-ball, {len(times['off'])} off-ball)")
    for k, xs in times.items():
        print(f"  {k:<3}-ball cpu ms: p50 {pct(xs, 50):.2f}  p95 {pct(xs, 95):.2f}  "
              f"p99 {pct(xs, 99):.2f}  max {max(xs) if xs else 0:.2f}  mean {sum(xs) / max(1, len(xs)):.2f}")
    if fails:
        print("  FAILURES:")
        for k, v in fails.most_common():
            print(f"    {v:>6}  {k}")
    else:
        print("  0 failures")
    return 1 if any(not k.startswith("no-action") for k in fails) else 0


if __name__ == "__main__":
    sys.exit(main())
