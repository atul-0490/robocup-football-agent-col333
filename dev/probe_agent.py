"""Day-0 probes (plan.md §5.2). Dev only, never submitted.

    a3.py match PROBE FULL --left dev/probe_agent.py --right full
    a3.py match FOUL FULL --left dev/probe_agent.py:FoulProbe --right full

Agent1     plays like StarterAgent and, through note():
           - "sp"      every server_params field (player 2, first decision)
           - "wm"      wm.cycle / game mode / score at every decision
           - "tool"    one row per Tools.* helper: ok + result, or the exception
           - "self"    wm.self fields that are not in interface.py (first decision)
FoulProbe  as Agent1, but tackles with foul=True whenever an opponent can kick
           and the ball is in tackle reach, and notes the geometry each time.
"""
import math

from pyrusgeom.angle_deg import AngleDeg
from pyrusgeom.geom_2d import Vector2D
from pyrusgeom.sector_2d import Sector2D
from src.student.interface import StarterAgent, Action, Tools, note


def _plain(v):
    if isinstance(v, (bool, int, float, str)) or v is None:
        return v
    if isinstance(v, Vector2D):
        return [round(v.x(), 3), round(v.y(), 3)]
    if isinstance(v, (list, tuple)):
        return [_plain(x) for x in v][:6]
    return type(v).__name__


def _fields(obj):
    desc = getattr(obj, "DESCRIPTOR", None)
    if desc is not None:
        return [f.name for f in desc.fields]
    return [n for n in dir(obj) if not n.startswith("_")]


class Agent1(StarterAgent):
    def __init__(self):
        super().__init__()
        self._dumped = False
        self._audited = False

    # ------------------------------------------------------------ probes
    def _dump(self, agent):
        if self._dumped:
            return
        self._dumped = True
        wm = agent.wm
        sp = agent.server_params
        if wm.self.uniform_number == 2:
            row = {}
            for name in _fields(sp):
                try:
                    v = getattr(sp, name)
                except Exception as exc:
                    v = "ERR:" + type(exc).__name__
                if isinstance(v, (bool, int, float, str)):
                    row[name] = v
                if len(row) >= 40:
                    note(agent, "sp", **row)
                    row = {}
            if row:
                note(agent, "sp", **row)
        row = {}
        for name in _fields(wm.self):
            try:
                row[name] = _plain(getattr(wm.self, name))
            except Exception as exc:
                row[name] = "ERR:" + type(exc).__name__
        note(agent, "self", **row)
        row = {}
        for name in _fields(wm):
            if name in ("teammates", "opponents", "self", "ball",
                        "intercept_table", "our_players_dict",
                        "their_players_dict"):
                continue
            try:
                row[name] = _plain(getattr(wm, name))
            except Exception as exc:
                row[name] = "ERR:" + type(exc).__name__
        note(agent, "wmfields", **row)
        try:
            note(agent, "budget0", remaining=round(agent.budget.remaining_ms, 1),
                 decision=round(agent.budget.decision_remaining_ms, 1))
        except Exception as exc:
            note(agent, "budget0", err=type(exc).__name__)

    def _try(self, agent, name, fn):
        try:
            out = fn()
            note(agent, "tool", name=name, ok=True, out=_plain(out))
        except Exception as exc:
            note(agent, "tool", name=name, ok=False,
                 exc=type(exc).__name__, msg=str(exc)[:120])

    def _audit(self, agent):
        wm = agent.wm
        if self._audited or wm.cycle < 20:
            return
        opps = [o for o in wm.opponents if o.uniform_number > 0]
        if not opps:
            return
        self._audited = True
        sp = agent.server_params
        ball, vel = wm.ball.position, wm.ball.velocity
        me = wm.self
        opp = opps[0]
        d = sp.ball_decay
        target = ball + Vector2D(10.0, 0.0)
        T = Tools
        self._try(agent, "first_ball_speed", lambda: T.first_ball_speed(10.0, 5, d))
        self._try(agent, "ball_move_step", lambda: T.ball_move_step(2.0, 10.0, d))
        self._try(agent, "calculate_ball_inertia_final_point",
                  lambda: T.calculate_ball_inertia_final_point(ball, vel, d))
        self._try(agent, "inertia_point", lambda: T.inertia_point(ball, vel, 5, d))
        self._try(agent, "predict_opponent_reach_step[5arg-doc]",
                  lambda: T.predict_opponent_reach_step(agent, opp, ball, Vector2D(2.0, 0.0), 20))
        self._try(agent, "predict_opponent_reach_step[8arg]",
                  lambda: T.predict_opponent_reach_step(agent, opp, ball, Vector2D(2.0, 0.0),
                                                        AngleDeg(0.0), target, 20, "T"))
        self._try(agent, "cycles_to_reach_distance",
                  lambda: T.cycles_to_reach_distance(agent, opp, 10.0))
        self._try(agent, "predict_player_turn_cycle[None]",
                  lambda: T.predict_player_turn_cycle(sp, None, AngleDeg(0.0), 0.5, 10.0,
                                                      AngleDeg(90.0), 1.0, False))
        self._try(agent, "inertia_final_point[None]",
                  lambda: T.inertia_final_point(None, me.position, me.velocity))
        self._try(agent, "effective_turn", lambda: T.effective_turn(180.0, 0.5, 5.0))
        self._try(agent, "estimate_min_reach_cycle",
                  lambda: T.estimate_min_reach_cycle(opp.position, 1.05, ball, AngleDeg(0.0)))
        self._try(agent, "estimate_virtual_dash_distance",
                  lambda: T.estimate_virtual_dash_distance(opp, 1.05))
        self._try(agent, "predict_kick_count",
                  lambda: T.predict_kick_count(agent, me.uniform_number, 2.0, AngleDeg(0.0)))
        self._try(agent, "calc_max_velocity",
                  lambda: T.calc_max_velocity(AngleDeg(0.0), 0.02, vel, sp))
        self._try(agent, "get_opponent_nearest_to[Vector2D]",
                  lambda: T.get_opponent_nearest_to(agent, ball).uniform_number)
        self._try(agent, "get_opponent_nearest_to_self",
                  lambda: T.get_opponent_nearest_to_self(agent).uniform_number)
        self._try(agent, "get_opponent_goalie",
                  lambda: T.get_opponent_goalie(agent).uniform_number)
        self._try(agent, "get_teammate_nearest_to",
                  lambda: T.get_teammate_nearest_to(agent, ball).uniform_number)
        self._try(agent, "exist_opponent_in",
                  lambda: T.exist_opponent_in(agent, Sector2D(ball, 0.5, 20.0, -30.0, 30.0)))
        self._try(agent, "get_teammates_from_ball",
                  lambda: [p.uniform_number for p in T.get_teammates_from_ball(agent)])
        self._try(agent, "get_opponents_from_ball",
                  lambda: [p.uniform_number for p in T.get_opponents_from_ball(agent)])
        self._try(agent, "get_teammates_from_self",
                  lambda: [p.uniform_number for p in T.get_teammates_from_self(agent)])
        self._try(agent, "get_opponents_from_self",
                  lambda: [p.uniform_number for p in T.get_opponents_from_self(agent)])
        self._try(agent, "get_dash_power_to_keep_speed",
                  lambda: T.get_dash_power_to_keep_speed(agent, 0.8, 1.0))
        self._try(agent, "home_position", lambda: T.home_position(agent))
        self._try(agent, "points_around", lambda: T.points_around(ball, 2.0, 4))
        self._try(agent, "steps_required", lambda: T.steps_required(2.0, 10.0, d, sp.ball_speed_max))
        self._try(agent, "nearest_to", lambda: T.nearest_to(opps, ball).uniform_number)
        self._try(agent, "memory_dict_access", lambda: agent.memory["x"])
        self._try(agent, "memory_type", lambda: type(agent.memory).__name__)
        self._try(agent, "ball_dist_from_self", lambda: wm.ball.dist_from_self)
        self._try(agent, "opp_dist_from_ball", lambda: opp.dist_from_ball)
        self._try(agent, "opp_card", lambda: opp.card)
        self._try(agent, "it_first_opp_id", lambda: wm.intercept_table.first_opponent_id)
        self._try(agent, "self_id_vs_type", lambda: [me.id, me.type_id])

    def _cycle(self, agent):
        wm = agent.wm
        note(agent, "wm", cycle=wm.cycle, mode=_plain(wm.game_mode_type),
             us=wm.our_team_score, them=wm.their_team_score,
             kick=bool(wm.self.is_kickable),
             offside=round(wm.offside_line_x, 2),
             card=_plain(getattr(wm.self, "card", None)))

    # ------------------------------------------------------------ play
    def on_ball(self, agent):
        try:
            self._dump(agent)
            self._cycle(agent)
            self._audit(agent)
        except Exception as exc:
            note(agent, "probe-error", exc=type(exc).__name__)
        super().on_ball(agent)

    def off_ball(self, agent):
        try:
            self._dump(agent)
            self._cycle(agent)
            self._audit(agent)
        except Exception as exc:
            note(agent, "probe-error", exc=type(exc).__name__)
        if self._extra(agent):
            return
        super().off_ball(agent)

    def _extra(self, agent):
        return False


class FoulProbe(Agent1):
    """Tackle with foul=True whenever an opponent can kick and the ball is in reach."""

    def _extra(self, agent):
        try:
            wm = agent.wm
            if not wm.kickable_opponent_existance:
                return False
            ball = wm.ball.position
            me = wm.self
            rel = (ball - me.position).th().degree() - float(me.body_direction)
            while rel > 180.0:
                rel -= 360.0
            while rel < -180.0:
                rel += 360.0
            dist = me.position.dist(ball)
            if dist > agent.server_params.tackle_dist + 0.5:
                return False
            holder = min((o for o in wm.opponents if o.uniform_number > 0),
                         key=lambda o: o.position.dist(ball), default=None)
            hd = holder.position.dist(me.position) if holder else -1.0
            note(agent, "foul-try", dist=round(dist, 2), rel=round(rel, 1),
                 tp=round(float(me.tackle_probability), 3),
                 fp=round(float(getattr(me, "foul_probability", -1.0)), 3),
                 holder_d=round(hd, 2), ball_nearer=bool(dist < hd),
                 card=_plain(getattr(me, "card", None)), x=round(ball.x(), 1))
            Action.tackle(agent, 0.0, foul=True)
            return True
        except Exception as exc:
            note(agent, "probe-error", exc=type(exc).__name__)
            return False
