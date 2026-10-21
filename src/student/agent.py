# One-step search. Every kick is scored on the same scale and kept only
# when our model says we still have the ball afterwards. Off the ball,
# every teammate computes the same role assignment.

import itertools
import math

from pyrusgeom.geom_2d import Vector2D
from src.student.interface import StarterAgent, Action, Tools, note


def _wrap(deg):
    while deg > 180.0:
        deg -= 360.0
    while deg < -180.0:
        deg += 360.0
    return deg


def _field(players):
    return [p for p in players if p.uniform_number > 0 and not p.is_goalie]


class Agent1(StarterAgent):
    """Q(a) = P(a) * V(success) + (1 - P(a)) * aversion * V(fail).

    V(goal) is 1. A possession state is less than that: higher toward
    their goal, and higher again if the receiver can shoot. Losing the
    ball is negative, and worse near our goal. P is the interception
    margin for a pass and the keeper's lateness for a shot. Aversion is
    1 on level terms, above 1 when we lead (more so late) and below 1
    when we trail. A kick already in progress keeps a small bonus, the
    cost of throwing away a touch, and is dropped when another action
    is worth more.
    """

    # Value of not abandoning a touch that has already started. A goal is 1.
    # Large enough that a moving ball does not make the same kick look worse
    # one cycle later, small enough that a real shot still replaces it.
    COMMIT = 0.07
    ROLE_WEIGHT = {"cover": 2.2, "screen": 1.4, "near": 1.3, "far": 1.6,
                   "press": 0.9, "run": 1.0, "safety": 1.0, "link": 0.6}

    def __init__(self):
        super().__init__()
        self._commit = None
        self._plan = None
        self._track = None
        self._adj = 0
        self._rate = [0, 0]
        self._av = None
        self._shot = None

    def on_ball(self, agent) -> None:
        try:
            self._on_ball(agent)
        except Exception as exc:
            note(agent, "on-ball-error", msg=type(exc).__name__)
            Action.clear(agent)

    def off_ball(self, agent) -> None:
        try:
            self._off_ball(agent)
        except Exception as exc:
            note(agent, "off-ball-error", msg=type(exc).__name__)
            Action.go_to_point(agent, Tools.home_position(agent))

    # ---------------------------------------------------------------- ball

    def _on_ball(self, agent) -> None:
        self._prepare(agent)
        self._observe(agent)
        self._roles(agent)
        wm = agent.wm
        nearest = self._nearest_opp(wm)
        found = self._search(agent, nearest)
        held = self._commit_value(agent, nearest)
        if held is not None and (found is None or held[0] >= found[0]):
            found = held
            keeping = True
        else:
            keeping = False
            if held is not None:
                self._commit = None
                note(agent, "pass-drop", x=round(held[2][0].x(), 1), why="value")
        if not found:
            self._commit = None
            ball = wm.ball.position
            # No safe pass and no shot. Carry it. A clearance here is the ball
            # that leaves the foot and never reaches a teammate.
            if ball.x() > -30.0 and nearest >= 1.6:
                half = agent.server_params.pitch_half_length
                ang = (Vector2D(half, 0.0) - ball).th().degree()
                dest = ball + Vector2D.polar2vector(4.0, ang)
                note(agent, "dribble", x=round(dest.x(), 1), q=0.0)
                Action.dribble(agent, dest)
                return
            note(agent, "clear")
            Action.clear(agent)
            self._arm(wm, 12, ball.x() + 15.0)
            return
        q, kind, payload = found[0], found[1], found[2]
        ball = wm.ball.position
        qn = round(q, 2)
        if kind == "shoot":
            self._commit = None
            note(agent, "shoot", x=round(ball.x(), 1), q=qn)
            Action.kick_one_step(agent, payload)
            self._arm(wm, 8, ball.x() + 8.0)
            return
        if kind == "dribble":
            self._commit = None
            note(agent, "dribble", x=round(payload.x(), 1), q=qn)
            Action.dribble(agent, payload)
            self._arm(wm, 6, payload.x())
            return
        if kind == "hold":
            self._commit = None
            note(agent, "hold", q=qn)
            Action.hold(agent)
            return
        if kind == "clear":
            self._commit = None
            note(agent, "clear", q=qn)
            Action.clear(agent)
            self._arm(wm, 12, ball.x() + 18.0)
            return
        target, arrive = payload
        self._commit = (wm.cycle + 3, target, arrive)
        note(agent, "pass-hold" if keeping else "pass",
             x=round(target.x(), 1), n=arrive, q=qn)
        if not keeping:
            self._arm(wm, arrive, target.x())
        Action.kick(agent, target, arrive, accept_late=2)

    def _outlet(self, agent, nearest, keep):
        """Candidate: ball into the path of the teammate furthest up the pitch."""
        if nearest < 3.2:
            return
        wm = agent.wm
        ball = wm.ball.position
        mates = [tm for tm in self._mates
                 if ball.x() + 2.0 < tm.position.x() < wm.offside_line_x - 0.5]
        if not mates:
            return
        tm = max(mates, key=lambda p: (p.position.x(), -p.uniform_number))
        x = min(wm.offside_line_x - 1.2, max(tm.position.x() + 1.5, ball.x() + 6.0))
        y = max(-8.0, min(8.0, tm.position.y()))
        target = Vector2D(x, y)
        if target.dist(ball) > 28.0:
            return
        self._score_pass(agent, tm, target, nearest, keep, lead=True)

    def _commit_value(self, agent, nearest):
        """The kick already in progress, or None when it should be re-decided."""
        commit = self._commit
        wm = agent.wm
        if commit is None or wm.cycle > commit[0] or nearest < 1.4:
            return None
        _, target, arrive = commit
        why = self._commit_problem(agent, target, arrive)
        if why is not None:
            self._commit = None
            note(agent, "pass-drop", x=round(target.x(), 1), why=why)
            return None
        margin = self._race_margin(agent, wm.ball.position, target, arrive)
        p = self._p_margin(margin)
        v_ok = self._v_have(agent, target)
        v_bad = self._v_lose(agent, target)
        bonus = self.COMMIT
        # A ball already travelling up the pitch should not be retaken
        # because a shorter pass looks safer for one cycle.
        if target.x() > wm.ball.position.x() + 6.0:
            bonus += 0.12
        q = self._q(agent, p, v_ok, v_bad) + bonus
        return (q, "pass", (target, arrive), p, v_ok, v_bad)

    def _commit_problem(self, agent, target, arrive):
        """Why the committed kick should be abandoned, or None to keep it."""
        wm = agent.wm
        ball = wm.ball.position
        if not self._in_pitch(agent.server_params, target, 1.0):
            return "pitch"
        if self._keeper_pass(agent, ball, target):
            return "keeper"
        if self._offside_risk(wm, ball, target, wm.self.position.dist(target)):
            return "offside"
        if self._race_margin(agent, ball, target, arrive) < 0:
            return "race"
        if self._lane_taken(ball, target):
            return "lane"
        return None

    def _search(self, agent, nearest):
        """Every candidate on one scale. Widen the sample while the budget holds."""
        found = []

        def keep(q, kind, payload, p=None, v_ok=None, v_bad=None):
            found.append((q, kind, payload, p, v_ok, v_bad))

        self._shots(agent, keep)
        self._hope_shot(agent, nearest, keep, any(c[1] == "shoot" for c in found))
        self._cutback(agent, nearest, keep)
        self._cross(agent, keep)
        self._outlet(agent, nearest, keep)
        self._direct_passes(agent, nearest, keep)
        self._lead_passes(agent, nearest, keep)
        self._push(agent, nearest, keep)
        self._dribbles(agent, nearest, keep, long=False)
        self._basics(agent, nearest, keep)
        best_q = max((c[0] for c in found), default=-9.0)
        room = (agent.budget.decision_remaining_ms > 45
                and agent.budget.remaining_ms > 600)
        if room and best_q < 0.55:
            self._ring_passes(agent, nearest, keep)
            self._dribbles(agent, nearest, keep, long=True)
        if agent.budget.decision_remaining_ms > 40:
            order = sorted(range(len(found)), key=lambda i: -found[i][0])
            for i in order[:5]:
                found[i] = self._with_next(agent, found[i])
        if not found:
            return None
        found.sort(key=lambda c: -c[0])
        return found[0]

    def _shots(self, agent, keep):
        wm = agent.wm
        sp = agent.server_params
        ball = wm.ball.position
        half = sp.pitch_half_length
        if ball.x() < half - 36.0:
            return
        post = sp.goal_width / 2.0 - 0.85
        gk = Tools.get_opponent_goalie(agent)
        opps = _field(wm.opponents)
        mates = _field(wm.teammates)
        ys = (post, -post, post * 0.55, -post * 0.55, 0.0, post * 0.25, -post * 0.25)
        for y in ys:
            if agent.budget.decision_remaining_ms < 25:
                return
            target = Vector2D(half, y)
            if any(self._segment_dist(ball, target, tm.position) < 0.95 for tm in mates):
                continue
            late = self._shot_late(agent, ball, target, gk, opps)
            if late is None:
                continue
            dist = ball.dist(target)
            p = self._p_shot(late, dist, abs(ball.y()) > 14.0)
            v_bad = self._v_lose(agent, target)
            q = self._q(agent, p, 1.0, v_bad)
            keep(q, "shoot", target, p, 1.0, v_bad)

    def _hope_shot(self, agent, nearest, keep, have_shot):
        """A low-probability shot, only so it can beat a clearance under pressure."""
        if have_shot or nearest > 6.0:
            return
        wm = agent.wm
        sp = agent.server_params
        ball = wm.ball.position
        half = sp.pitch_half_length
        if ball.dist(Vector2D(half, 0.0)) > 16.0 or abs(ball.y()) > 10.0:
            return
        post = sp.goal_width / 2.0 - 0.7
        gk = self._gk
        ys = (sorted((post, -post), key=lambda yy: -abs(gk.position.y() - yy))
              if gk is not None else ((-post, post) if ball.y() >= 0.0 else (post, -post)))
        for y in ys:
            target = Vector2D(half, y)
            if any(self._segment_dist(ball, target, p.position) < 0.9
                   for p in self._opps + self._mates):
                continue
            p = 0.34 if ball.dist(target) < 12.0 else 0.22
            v_bad = self._v_lose(agent, target)
            keep(self._q(agent, p, 1.0, v_bad), "shoot", target, p, 1.0, v_bad)
            return

    def _shot_late(self, agent, ball, target, gk, opps):
        """Cycles the keeper still needs at the goal. None if the shot is saved or blocked."""
        sp = agent.server_params
        dist = ball.dist(target)
        if dist < 1.0 or dist > 32.0:
            return None
        ang = (target - ball).th().degree()
        decay = sp.ball_decay
        speed = sp.ball_speed_max
        half = sp.pitch_half_length
        post = sp.goal_width / 2.0 - 0.35
        pos = ball
        vel = Vector2D.polar2vector(speed, ang)
        pen_x = half - getattr(sp, "penalty_area_length", 16.5)
        for n in range(1, 28):
            step = vel
            pos = pos + step
            vel = Vector2D(step.x() * decay, step.y() * decay)
            if pos.x() >= half:
                if step.x() <= 0.05:
                    return None
                back = (pos.x() - half) / step.x()
                y_line = pos.y() - step.y() * back
                if abs(y_line) > post:
                    return None
                if gk is None:
                    return 3.0
                need = self._cycles(gk.position, gk.velocity, Vector2D(half - 0.4, y_line),
                                    1.15, body=gk.body_direction, limit=n + 8)
                return (need - n) if need >= n else None
            if abs(pos.y()) > sp.pitch_half_width:
                return None
            if n > 2 and self._someone_there(opps, pos, n - 1, 0.8):
                return None
            if gk is not None and pos.x() > pen_x and abs(pos.y()) < 20.5:
                if self._cycles(gk.position, gk.velocity, pos, 1.45,
                                body=gk.body_direction, limit=n + 2) <= n:
                    return None
        return None

    def _direct_passes(self, agent, nearest, keep):
        for tm in _field(agent.wm.teammates):
            if agent.budget.decision_remaining_ms < 25:
                return
            self._score_pass(agent, tm, tm.position, nearest, keep, lead=False)

    def _ring_passes(self, agent, nearest, keep):
        wm = agent.wm
        ball = wm.ball.position
        for tm in _field(wm.teammates):
            if agent.budget.decision_remaining_ms < 30:
                return
            facing = (Vector2D(agent.server_params.pitch_half_length, 0.0) - tm.position).th().degree()
            for point in Tools.points_around(tm.position, 3.0, 8, start_deg=facing):
                self._score_pass(agent, tm, point, nearest, keep, lead=False)

    def _lead_passes(self, agent, nearest, keep):
        wm = agent.wm
        sp = agent.server_params
        goal = Vector2D(sp.pitch_half_length, 0.0)
        for tm in _field(wm.teammates):
            if agent.budget.decision_remaining_ms < 30:
                return
            base = (goal - tm.position).th().degree()
            for dist, off in ((6.0, 0.0), (10.0, 0.0), (8.0, 18.0), (8.0, -18.0)):
                point = tm.position + Vector2D.polar2vector(dist, base + off)
                self._score_pass(agent, tm, point, nearest, keep, lead=True)

    def _score_pass(self, agent, tm, target, nearest, keep, lead, bonus=0.0):
        wm = agent.wm
        sp = agent.server_params
        ball = wm.ball.position
        if not self._in_pitch(sp, target, 1.4) or self._keeper_pass(agent, ball, target):
            return
        dist = ball.dist(target)
        far = 38.0 if ball.x() > 28.0 and abs(target.y()) + 8.0 < abs(ball.y()) else 26.0
        if dist < 5.0 or dist > far:
            return
        if target.x() < -38.0 or target.x() < ball.x() - 12.0:
            return
        if target.x() < ball.x() - 3.0 and ball.x() > -22.0:
            return
        if not self._onside(tm, ball, target if lead else tm.position, wm.offside_line_x):
            return
        # A lead may finish past the line. The receiver has to start onside.
        if lead and tm.position.x() > wm.offside_line_x - 0.6 and tm.position.x() > 1.0:
            return
        if not lead and target.x() > wm.offside_line_x - 0.4 and tm.position.x() > ball.x():
            return
        if self._offside_risk(wm, ball, target):
            return
        progress = target.x() - ball.x()
        inside = abs(ball.y()) - abs(target.y())
        # A switch to the far wing rolled the ball out for a clearance.
        # A ball toward the goal from the wing is the chance.
        if ball.x() > 20.0 and abs(target.y() - ball.y()) > 14.0 and abs(target.y()) > 8.0:
            return
        # A one-metre pass beside the ball has a high success probability and
        # almost the same state value, so it used to beat every forward ball.
        if progress < 6.0 and ball.x() > -18.0 and nearest > 2.2 and inside < 6.0:
            return
        if progress < -1.5 and nearest > 3.2 and abs(ball.y()) < 12.0 and inside < 4.0:
            return
        # The race samples the ball every cycle, so a player standing between
        # two samples is missed. The straight line catches them.
        if self._lane_taken(ball, target):
            return
        mate_c = self._cycles(tm.position, tm.velocity, target, 0.7, body=tm.body_direction, limit=28)
        arrive = self._arrive(dist, mate_c, sp.ball_decay, sp.ball_speed_max)
        if arrive is None:
            return
        margin = self._race_margin(agent, ball, target, arrive)
        floor = self._margin_floor(agent, ball)
        if bonus >= 40.0:
            floor = min(floor, 1)
        if margin < floor:
            return
        # Open space and a cut inside raise the value of the resulting state.
        v_ok = self._v_have(agent, target)
        space = min((o.position.dist(target) for o in self._opps), default=8.0)
        v_ok += min(space, 8.0) * 0.012
        v_ok += max(0.0, progress) * 0.02
        if inside > 4.0:
            v_ok += 0.04
        if ball.x() > 28.0 and abs(ball.y()) > 12.0 and abs(target.y()) < 8.0 and target.x() > 28.0:
            v_ok += 0.22
        if progress < -1.0:
            v_ok -= 0.05
        if dist > 20.0:
            v_ok -= 0.03
        if nearest < 2.6:
            v_ok -= 0.04
        v_bad = self._v_lose(agent, target)
        p = self._p_margin(margin)
        keep(self._q(agent, p, v_ok, v_bad), "pass", (target, arrive), p, v_ok, v_bad)

    def _pass_safe(self, agent, target, arrive):
        ball = agent.wm.ball.position
        dist = ball.dist(target)
        if dist < 1.0:
            return False
        return self._race_margin(agent, ball, target, arrive) >= 1

    def _arrive(self, dist, mate_c, decay, vmax):
        earliest = None
        for n in range(1, 30):
            if self._launch(dist, n, decay, vmax) is not None:
                earliest = n
                break
        if earliest is None or mate_c > earliest + 2:
            return None
        return earliest

    def _race_margin(self, agent, ball, target, arrive):
        """How many cycles the closest opponent is late along the flight. Negative if they win."""
        sp = agent.server_params
        dist = ball.dist(target)
        speed = self._launch(dist, arrive, sp.ball_decay, sp.ball_speed_max)
        if speed is None:
            return -99
        ang = (target - ball).th().degree()
        vel = Vector2D.polar2vector(speed, ang)
        decay = sp.ball_decay
        pos = ball
        opps = self._opps if getattr(self, "_opps", None) is not None else [
            o for o in agent.wm.opponents if o.uniform_number > 0]
        half = sp.pitch_half_length
        pen_x = half - getattr(sp, "penalty_area_length", 16.5)
        worst = 99
        for t in range(1, arrive + 1):
            pos = pos + vel
            vel = Vector2D(vel.x() * decay, vel.y() * decay)
            for opp in opps:
                buf = 1.05
                if opp.is_goalie and pos.x() > pen_x and abs(pos.y()) < 20.5:
                    buf = 1.85
                cyc = self._cycles(opp.position, opp.velocity, pos, buf,
                                   body=opp.body_direction, limit=t + 8)
                worst = min(worst, cyc - t)
                if worst < 0:
                    return worst
        return worst

    def _cross(self, agent, keep):
        """Drive the ball off the wing onto a teammate who is nearer than any opponent."""
        wm = agent.wm
        sp = agent.server_params
        ball = wm.ball.position
        if ball.x() < 28.0 or abs(ball.y()) < 14.0:
            return
        mates = _field(wm.teammates)
        opps = _field(wm.opponents)
        if not mates:
            return
        half = sp.pitch_half_length
        targets = [Vector2D(half - 14.0, 0.0), Vector2D(half - 10.0, 0.0)]
        for tm in mates:
            if tm.position.x() < 22.0 or abs(tm.position.y()) > 14.0:
                continue
            if tm.position.x() > wm.offside_line_x - 0.4 and tm.position.x() > ball.x():
                continue
            targets.append(tm.position)
            ahead = tm.position + Vector2D(6.0, 0.0)
            if ahead.x() < wm.offside_line_x - 0.6:
                targets.append(ahead)
        for target in targets:
            if not self._in_pitch(sp, target, 1.0):
                continue
            if target.x() < ball.x() - 2.0:
                continue
            dist = ball.dist(target)
            if dist < 8.0 or dist > 40.0:
                continue
            mate_d = min(tm.position.dist(target) for tm in mates)
            opp_d = min((o.position.dist(target) for o in opps), default=30.0)
            # Their defender is usually nearer the spot. The race margin below
            # decides whether our player still gets there first.
            if mate_d > 22.0:
                continue
            if self._offside_risk(wm, ball, target):
                continue
            arrive = self._min_ball_cycles(dist, sp.ball_decay, sp.ball_speed_max)
            if arrive is None or self._lane_taken(ball, target):
                continue
            # The endpoint test ignores the keeper and the flight path.
            margin = self._race_margin(agent, ball, target, arrive)
            if margin < self._margin_floor(agent, ball) or self._keeper_pass(agent, ball, target):
                continue
            v_ok = self._v_have(agent, target) + min(opp_d - mate_d, 8.0) * 0.015
            if mate_d < 3.0:
                v_ok += 0.04
            v_bad = self._v_lose(agent, target)
            p = self._p_margin(margin)
            keep(self._q(agent, p, v_ok, v_bad), "pass", (target, arrive), p, v_ok, v_bad)

    def _cutback(self, agent, nearest, keep):
        """From the wing, roll the ball back to the penalty spot for a teammate."""
        wm = agent.wm
        ball = wm.ball.position
        if abs(ball.y()) < 12.0 or ball.x() < 30.0:
            return
        spot = Vector2D(max(34.0, min(ball.x() - 2.0, agent.server_params.pitch_half_length - 14.0)), 0.0)
        mates = _field(wm.teammates)
        if not mates:
            return
        tm = min(mates, key=lambda p: p.position.dist(spot))
        self._score_pass(agent, tm, spot, min(nearest, 3.5), keep, lead=True, bonus=50.0)
        if tm.position.x() > 28.0 and abs(tm.position.y()) < 12.0:
            self._score_pass(agent, tm, tm.position, min(nearest, 3.5), keep, lead=True, bonus=36.0)

    def _push(self, agent, nearest, keep):
        """Kick the ball ahead of ourselves. A dribble action spends the space turning."""
        if nearest < 4.0:
            return
        wm = agent.wm
        sp = agent.server_params
        ball = wm.ball.position
        me = wm.self
        ang = (Vector2D(sp.pitch_half_length, 0.0) - ball).th().degree()
        if abs(ball.y()) > 6.0:
            ang += -25.0 if ball.y() > 0.0 else 25.0
        for dist in (5.0, 8.0):
            target = ball + Vector2D.polar2vector(dist, ang)
            if target.x() > wm.offside_line_x - 1.0 and ball.x() > 0.0:
                target = Vector2D(wm.offside_line_x - 1.2, target.y())
            if not self._in_pitch(sp, target, 1.5) or target.x() < ball.x() + 2.0:
                continue
            if self._lane_taken(ball, target):
                continue
            travel = ball.dist(target)
            mate_c = self._cycles(me.position, me.velocity, target, 0.5,
                                  body=me.body_direction, limit=20)
            arrive = self._min_ball_cycles(travel, sp.ball_decay, sp.ball_speed_max)
            if arrive is None or mate_c > arrive + 1:
                continue
            margin = self._race_margin(agent, ball, target, arrive)
            if margin < self._margin_floor(agent, ball):
                continue
            v_ok = self._v_have(agent, target)
            v_bad = self._v_lose(agent, target)
            p = self._p_margin(margin)
            keep(self._q(agent, p, v_ok, v_bad), "pass", (target, arrive), p, v_ok, v_bad)

    def _dribbles(self, agent, nearest, keep, long):
        # Carry until a shot or a pass with nobody in the lane. The old gate
        # gave the ball away as a clearance as soon as a defender was 3 m out.
        if nearest < 1.8:
            return
        wm = agent.wm
        sp = agent.server_params
        ball = wm.ball.position
        # A dribble on our goal line is played as a back-pass to the keeper.
        if ball.x() < -30.0:
            return
        goal = Vector2D(sp.pitch_half_length, 0.0)
        base = (goal - ball).th().degree()
        inward = -40.0 if ball.y() > 4.0 else (40.0 if ball.y() < -4.0 else 0.0)
        length = 7.5 if long else 5.0
        offsets = (0.0, inward, inward * 0.5) if not long else (0.0, inward)
        opps = [o for o in wm.opponents if o.uniform_number > 0]
        for extra in offsets:
            if agent.budget.decision_remaining_ms < 20:
                return
            target = ball + Vector2D.polar2vector(length, base + extra)
            if not self._in_pitch(sp, target, 2.0):
                continue
            if target.x() > wm.offside_line_x - 0.8 and ball.x() > 0.0:
                target = Vector2D(min(target.x(), wm.offside_line_x - 1.0), target.y())
            clearance = min((self._segment_dist(ball, target, o.position) for o in opps), default=25.0)
            end_clear = min((o.position.dist(target) for o in opps), default=25.0)
            if min(clearance, end_clear) < 2.2:
                continue
            gained = target.x() - ball.x()
            cut_in = abs(ball.y()) - abs(target.y())
            if gained < 0.8 and not (abs(ball.y()) > 16.0 and cut_in > 5.0):
                continue
            room_m = min(clearance, end_clear)
            p = max(0.25, min(0.88, (room_m - 1.0) / 9.0))
            if abs(target.y()) > abs(ball.y()) + 1.5:
                p *= 0.75
            v_ok = self._v_have(agent, target) + max(0.0, gained) * 0.02
            if abs(target.y()) + 1.0 < abs(ball.y()):
                v_ok += 0.06
            # A three-metre pass keeps winning, then the next cycle drops it.
            # With a clear lane, carrying the ball forward is the attack.
            if room_m > 3.2 and nearest > 2.0:
                v_ok += 0.20
            if gained > 3.0 and nearest > 4.5 and ball.x() > -8.0:
                v_ok += 0.28
            v_bad = self._v_lose(agent, target)
            keep(self._q(agent, p, v_ok, v_bad), "dribble", target, p, v_ok, v_bad)

    def _basics(self, agent, nearest, keep):
        wm = agent.wm
        ball = wm.ball.position
        half = agent.server_params.pitch_half_length
        spot = Vector2D(min(half - 6.0, ball.x() + 20.0),
                        20.0 if ball.y() >= 0.0 else -20.0)
        # A clearance is the last touch in our half, with a player on the ball.
        # Further up the pitch the dribble or a pass keeps it.
        on_wing = ball.x() > 25.0 and abs(ball.y()) > 12.0 and nearest >= 1.7
        if nearest < 1.7 and ball.x() < -15.0 and not on_wing:
            p = 0.42
            v_ok = self._v_have(agent, spot)
            v_bad = self._v_lose(agent, spot)
            keep(self._q(agent, p, v_ok, v_bad), "clear", None, p, v_ok, v_bad)
        if nearest > 7.0 and ball.x() > 0.0:
            p = 0.9 if nearest > 10.0 else 0.75
            v_ok = self._v_have(agent, ball) * 0.98
            v_bad = self._v_lose(agent, ball)
            keep(self._q(agent, p, v_ok, v_bad), "hold", None, p, v_ok, v_bad)

    def _finish_from(self, agent, origin):
        """Whether a ball played to `origin` leaves a shot the keeper cannot cover."""
        sp = agent.server_params
        half = sp.pitch_half_length
        if origin.x() < half - 24.0:
            return False
        gk = self._gk if getattr(self, "_gk", None) is not None else Tools.get_opponent_goalie(agent)
        post = sp.goal_width / 2.0 - 1.0
        for y in (post, -post):
            target = Vector2D(half, y)
            dist = origin.dist(target)
            if dist > 22.0 or dist < 1.0:
                continue
            cycles = self._min_ball_cycles(dist, sp.ball_decay, sp.ball_speed_max)
            if cycles is None or gk is None:
                if gk is None and cycles is not None and cycles <= 12:
                    return True
                continue
            # Where the shot meets the goal line is `target` itself.
            need = self._cycles(gk.position, gk.velocity, Vector2D(half - 0.4, y), 1.3,
                                body=gk.body_direction, limit=cycles + 4)
            if need >= cycles + 2:
                return True
        return False

    def _someone_there(self, players, pos, cycle, buf):
        for p in players:
            if self._cycles(p.position, p.velocity, pos, buf,
                            body=p.body_direction, limit=cycle + 1) <= cycle:
                return True
        return False

    def _cycles(self, pos, vel, point, buf, turn=0, body=None, limit=40):
        """Cycles to reach `point`, integrating velocity and the turn to face it."""
        tx, ty = point.x(), point.y()
        px, py = pos.x(), pos.y()
        if math.hypot(tx - px, ty - py) <= buf + 0.1:
            return 0
        vx = vel.x() if vel is not None else 0.0
        vy = vel.y() if vel is not None else 0.0
        facing = None
        if body is not None:
            try:
                facing = float(body)
            except (TypeError, ValueError):
                facing = None
        stall = int(turn) if facing is None and turn else 0
        decay, accel, vmax = 0.4, 0.62, 1.05
        horizon = max(1, int(limit))
        for n in range(1, horizon + 1):
            dx, dy = tx - px, ty - py
            dist = math.hypot(dx, dy)
            if dist <= buf:
                return n - 1
            speed = math.hypot(vx, vy)
            if stall > 0:
                stall -= 1
                vx *= decay
                vy *= decay
                px += vx
                py += vy
                continue
            if facing is not None:
                desired = math.degrees(math.atan2(dy, dx))
                diff = _wrap(desired - facing)
                if abs(diff) > 12.0:
                    step = min(abs(diff), 180.0 / (1.0 + 5.0 * speed))
                    facing = _wrap(facing + step if diff > 0.0 else facing - step)
                    vx *= decay
                    vy *= decay
                    px += vx
                    py += vy
                    continue
                ax = math.cos(math.radians(facing))
                ay = math.sin(math.radians(facing))
            else:
                ax, ay = dx / max(dist, 1e-6), dy / max(dist, 1e-6)
            vx = vx * decay + accel * ax
            vy = vy * decay + accel * ay
            sp = math.hypot(vx, vy)
            if sp > vmax:
                vx *= vmax / sp
                vy *= vmax / sp
            px += vx
            py += vy
        return horizon + 1

    def _min_ball_cycles(self, dist, decay, vmax):
        for n in range(1, 30):
            if self._launch(dist, n, decay, vmax) is not None:
                return n
        return None

    def _launch(self, dist, arrive, decay, vmax):
        n = max(1, int(arrive))
        denom = 1.0 - decay ** n
        if denom <= 1e-8:
            return None
        speed = dist * (1.0 - decay) / denom
        if speed > vmax * 0.995 or speed < 0.25:
            return None
        return speed

    def _onside(self, tm, ball, target, offside):
        if tm.position.x() <= ball.x() + 0.4 or tm.position.x() <= 0.8:
            return True
        return tm.position.x() < offside - 0.55

    def _offside_risk(self, wm, ball, target, mine=None):
        """Whether the teammate nearest `target`, and nearer than `mine`, would be offside."""
        recv = min(_field(wm.teammates), key=lambda p: p.position.dist(target), default=None)
        if recv is None or (mine is not None and recv.position.dist(target) >= mine):
            return False
        return not self._onside(recv, ball, target, wm.offside_line_x)

    # --------------------------------------------------------------- value

    def _prepare(self, agent):
        wm = agent.wm
        me = wm.self.uniform_number
        if getattr(self, "_pcycle", None) == wm.cycle and getattr(self, "_punum", None) == me:
            return
        self._pcycle = wm.cycle
        self._punum = me
        self._gk = Tools.get_opponent_goalie(agent)
        self._opps = [o for o in wm.opponents if o.uniform_number > 0]
        self._mates = _field(wm.teammates)
        self._av = None

    def _aversion(self, wm):
        cached = self._av
        if cached is not None and cached[0] == wm.cycle:
            return cached[1]
        diff = wm.our_team_score - wm.their_team_score
        t = min(1.0, max(0.0, wm.cycle / 1500.0))
        # Goal difference is the first tie-break, so a lead is worth protecting,
        # and more so as the match runs down. Trailing does the opposite.
        a = 1.0 + 0.12 * diff + 0.40 * diff * max(0.0, t - 0.35)
        a = max(0.55, min(1.8, a))
        self._av = (wm.cycle, a)
        return a

    def _q(self, agent, p, v_ok, v_bad):
        p = max(0.0, min(1.0, p))
        lam = self._aversion(agent.wm)
        return p * v_ok + (1.0 - p) * lam * v_bad

    def _v_have(self, agent, p):
        half = agent.server_params.pitch_half_length
        width = max(1.0, agent.server_params.pitch_half_width)
        x = max(-half, min(half, p.x()))
        progress = (x + half) / (2.0 * half)
        central = max(0.0, 1.0 - abs(p.y()) / width)
        central *= max(0.0, (x - half * 0.35) / (half * 0.65))
        finish = 0.16 if x > half - 24.0 and self._finish_from(agent, p) else 0.0
        return 0.04 + 0.62 * progress + 0.10 * central + finish

    def _v_lose(self, agent, p):
        half = agent.server_params.pitch_half_length
        x = max(-half, min(half, p.x()))
        # A turnover in their half is a counter. A turnover in our box is a chance.
        own = max(0.0, -x) / half
        return -0.05 - 0.92 * own

    def _p_margin(self, margin):
        m = margin - 0.8 * max(0, self._adj)
        if m < 0.0:
            return 0.18
        return min(0.92, 0.28 + 0.64 * (1.0 - math.exp(-0.55 * m)))

    def _p_shot(self, late, dist, wide):
        p = min(0.90, 0.22 + 0.68 * (1.0 - math.exp(-0.5 * max(0.0, late))))
        if dist > 24.0:
            p *= 0.70
        elif dist > 18.0:
            p *= 0.85
        if wide:
            p *= 0.60
        if self._adj > 0:
            p *= max(0.70, 1.0 - 0.10 * self._adj)
        return p

    def _margin_floor(self, agent, ball):
        a = self._aversion(agent.wm)
        if ball.x() < -12.0:
            floor = 2
        elif a < 0.85:
            floor = 0
        else:
            floor = 1
        if a > 1.25:
            floor += 1
        return floor + max(0, int(self._adj))

    def _keeper_pass(self, agent, ball, target):
        """A pass back toward our keeper is an indirect free kick."""
        if target.x() > ball.x() - 0.5:
            return False
        half = agent.server_params.pitch_half_length
        if target.x() < -half + 10.0 and abs(target.y()) < 12.0:
            return True
        for p in agent.wm.teammates:
            if p.uniform_number > 0 and p.is_goalie and p.position.dist(target) < 8.0:
                return True
        return False

    def _with_next(self, agent, cand):
        q, kind, payload, p, v_ok, v_bad = cand
        if kind not in ("pass", "dribble") or p is None or v_ok is None:
            return cand
        target = payload[0] if kind == "pass" else payload
        extra = self._next_value(agent, target)
        if extra <= 0.0:
            return cand
        v2 = v_ok + extra
        return (self._q(agent, p, v2, v_bad), kind, payload, p, v2, v_bad)

    def _next_value(self, agent, target):
        """What the receiver can do next, discounted. Distance checks only."""
        if agent.budget.decision_remaining_ms < 25:
            return 0.0
        nearest = min((o.position.dist(target) for o in self._opps), default=20.0)
        pressure = min(1.0, max(0.0, (6.0 - nearest) / 6.0))
        best = 0.20 if self._finish_from(agent, target) else 0.0
        wm = agent.wm
        for tm in self._mates:
            if tm.position.dist(target) < 5.0 or tm.position.x() < target.x() - 1.0:
                continue
            if not self._onside(tm, target, tm.position, wm.offside_line_x):
                continue
            gap = min((o.position.dist(tm.position) for o in self._opps), default=15.0)
            gap -= tm.position.dist(target) * 0.15
            if gap < 2.0:
                continue
            best = max(best, 0.06 + min(0.10, (tm.position.x() - target.x()) / 80.0))
        return 0.45 * (1.0 - 0.65 * pressure) * best

    def _observe(self, agent):
        track = self._track
        if track is None:
            return
        wm = agent.wm
        cyc, arrive, tx, our, their = track
        if wm.cycle < cyc + arrive + 2:
            return
        self._track = None
        if wm.cycle > cyc + arrive + 12:
            return
        if wm.our_team_score > our:
            bad = False
        elif wm.their_team_score > their or wm.kickable_opponent_existance:
            bad = True
        elif wm.self.is_kickable or wm.kickable_teammate_existance:
            bad = False
        else:
            bad = wm.ball.position.x() < tx - 8.0
        self._rate[1] += 1
        if bad:
            self._rate[0] += 1
        if self._rate[1] >= 4:
            fail = self._rate[0] / float(self._rate[1])
            if fail > 0.5:
                self._adj = min(2, self._adj + 1)
            elif fail < 0.2:
                self._adj = max(-1, self._adj - 1)
            self._rate = [0, 0]

    def _arm(self, wm, arrive, target_x):
        self._track = (wm.cycle, max(1, int(arrive)), target_x,
                       wm.our_team_score, wm.their_team_score)

    # --------------------------------------------------------------- movement

    def _off_ball(self, agent) -> None:
        self._prepare(agent)
        self._observe(agent)
        plan = self._roles(agent)
        if self._tackle(agent):
            return
        self._follow(agent, plan)

    def _follow(self, agent, plan):
        wm = agent.wm
        me = wm.self.uniform_number
        if plan["intercept"] and me == plan["chaser"]:
            note(agent, "intercept", me=round(plan["reach"], 1), opp=plan["opp"])
            Action.intercept(agent)
            return
        name, point = plan["jobs"].get(me, ("cover", self._cover_point(agent)))
        if name == "press" and not wm.kickable_opponent_existance:
            mine = wm.intercept_table.self_reach_steps
            opp = wm.intercept_table.first_opponent_reach_steps
            if mine <= opp + 3:
                note(agent, "intercept")
                Action.intercept(agent)
                return
        note(agent, name, x=round(point.x(), 1))
        urgent = name in ("cover", "press", "run", "screen", "near", "far") or (
            name == "safety" and wm.ball.position.x() < 10.0)
        thr = 0.4 if name in ("cover", "far", "near") else (1.6 if name == "safety" else (1.4 if name == "link" else 1.3))
        self._go(agent, point, urgent=urgent, thr=thr)

    def _squad(self, agent):
        """(reach, unum, position, velocity, body) for every field player."""
        wm = agent.wm
        ball = wm.ball.position
        me = wm.self
        rows = [(self._reach(wm.intercept_table.self_reach_steps, me.position, ball),
                 me.uniform_number, me.position, me.velocity, me.body_direction)]
        for tm in self._mates if getattr(self, "_mates", None) is not None else _field(wm.teammates):
            rows.append((self._reach(tm.ball_reach_steps, tm.position, ball),
                         tm.uniform_number, tm.position, tm.velocity, tm.body_direction))
        return rows

    def _reach(self, table, pos, ball):
        geo = pos.dist(ball) / 1.05
        if table is None or table >= 40 or table > geo + 3.0 or (table <= 0 and geo > 4.0):
            return geo
        return float(table)

    def _tackle(self, agent):
        wm = agent.wm
        if wm.kickable_teammate_existance:
            return False
        shot = getattr(self, "_shot", None)
        # A full-speed shot skips a player who only stands on the line.
        # If it is already going in, any contact is better than watching it.
        if shot is not None and wm.ball.dist_from_self <= 2.0:
            p_shot = float(wm.self.tackle_probability)
            foul_p = float(getattr(wm.self, "foul_probability", 0.0) or 0.0)
            if p_shot >= 0.18 and foul_p < 0.45:
                note(agent, "tackle", p=round(p_shot, 2), ev=1.0)
                Action.tackle(agent, self._rel(agent, wm.ball.position), foul=False)
                return True
        if wm.ball.dist_from_self > 1.8:
            return False
        p = float(wm.self.tackle_probability)
        ball = wm.ball.position
        half = agent.server_params.pitch_half_length
        # A tackle is a kick. Inside the six-yard box it is called a back-pass
        # when the keeper is the next player to play the ball.
        if ball.x() < -half + 9.0:
            return False
        in_box = ball.x() < -half + 18.0
        opp = wm.intercept_table.first_opponent_reach_steps
        mine = wm.intercept_table.self_reach_steps
        if not in_box and opp > mine and ball.x() > -30.0:
            return False
        # A miss leaves us on the ground. A foul in the box is a free kick,
        # and a second yellow is a sending-off. foul=True is never used.
        reward = 0.85 if in_box else 0.40
        miss = 0.90 if in_box else 0.35
        foul_p = float(getattr(wm.self, "foul_probability", 0.0) or 0.0)
        card = int(getattr(wm.self, "card", 0) or 0)
        foul_cost = (0.75 if in_box else 0.18) + (0.45 if card == 1 else 0.0)
        ev = p * reward - (1.0 - p) * miss - foul_p * foul_cost
        need = 0.85 if in_box else 0.72
        if card == 1:
            need += 0.05
        if p < need or ev <= 0.02:
            return False
        note(agent, "tackle", p=round(p, 2), ev=round(ev, 2))
        Action.tackle(agent, self._rel(agent, Vector2D(half, 0.0)), foul=False)
        return True

    def _run_point(self, agent):
        wm = agent.wm
        sp = agent.server_params
        ball = wm.ball.position
        offside = wm.offside_line_x
        opps = _field(wm.opponents)
        best_y, best_cost = 0.0, 1.0e9
        for y in (0.0, -4.0, 4.0, -8.0, 8.0, -2.0, 2.0):
            cost = abs(y) * 0.08
            for opp in opps:
                if opp.position.x() < ball.x() - 2.0:
                    continue
                gap = abs(opp.position.y() - y)
                if gap < 8.0:
                    cost += 3.0 if gap < 3.5 else 1.2
            if cost < best_cost:
                best_y, best_cost = y, cost
        x = min(offside - 1.15, sp.pitch_half_length - 2.0)
        x = max(x, min(ball.x() + 8.0, offside - 1.15))
        return self._clamp(sp, x, best_y)

    def _safety_point(self, agent):
        wm = agent.wm
        sp = agent.server_params
        ball = wm.ball.position
        x = min(ball.x() - 16.0, 0.0)
        if ball.x() < 0.0:
            x = min(x, ball.x() - 8.0)
        # Stay goal-side of their deepest forward so a turnover has no runner behind us.
        deepest = min((o.position.x() for o in _field(wm.opponents)), default=x + 3.0)
        x = max(min(x, deepest - 3.0), -sp.pitch_half_length + 14.0)
        y = max(-8.0, min(8.0, ball.y() * 0.35))
        return self._clamp(sp, x, y)

    def _link_point(self, agent):
        wm = agent.wm
        sp = agent.server_params
        ball = wm.ball.position
        # The cross needs a teammate in the box, not another player on the wing.
        if ball.x() > 26.0 and abs(ball.y()) > 12.0:
            return self._clamp(sp, min(wm.offside_line_x - 1.0, sp.pitch_half_length - 12.0), 0.0)
        opps = _field(wm.opponents)
        best, best_clear = None, -1.0
        for side in (-1.0, 1.0):
            y = ball.y() * 0.35 + side * 6.0
            # Passes shorter than 5 m are never searched.
            if abs(y - ball.y()) < 6.0:
                y = ball.y() + side * 6.0
            point = self._clamp(sp, min(wm.offside_line_x - 1.2, ball.x() + 12.0),
                                max(-20.0, min(20.0, y)))
            clear = min((o.position.dist(point) for o in opps), default=20.0)
            lane = min((self._segment_dist(ball, point, o.position) for o in opps), default=20.0)
            clear = min(clear, lane * 2.0)
            central = best is not None and abs(point.y()) + 3.0 < abs(best.y())
            if best is None or clear > best_clear + 1.5 or (clear > best_clear - 1.0 and central):
                best, best_clear = point, clear
        return best

    def _incoming(self, agent):
        """Cycles until the ball crosses our goal line inside the posts, and the y there."""
        wm = agent.wm
        sp = agent.server_params
        ball = wm.ball.position
        vel = wm.ball.velocity
        try:
            vx = vel.x() if callable(getattr(vel, "x", None)) else vel.x
            vy = vel.y() if callable(getattr(vel, "y", None)) else vel.y
            vx, vy = float(vx), float(vy)
        except (AttributeError, TypeError, ValueError):
            return None
        if vx >= -0.08:
            return None
        half = sp.pitch_half_length
        post = sp.goal_width / 2.0 + 0.8
        decay = sp.ball_decay
        px, py = ball.x(), ball.y()
        for n in range(1, 30):
            if px + vx <= -half:
                t = (-half - px) / vx
                y_line = py + t * vy
                if abs(y_line) <= post:
                    return (n - 1 + t, y_line)
                return None
            px += vx
            py += vy
            vx *= decay
            vy *= decay
            if abs(py) > sp.pitch_half_width - 0.3:
                return None
        return None

    def _roles(self, agent):
        """Same jobs on every process. A role sticks for a few cycles unless
        someone else is clearly closer."""
        wm = agent.wm
        squad = self._squad(agent)
        ball = wm.ball.position
        opp = wm.intercept_table.first_opponent_reach_steps
        have = bool(wm.kickable_teammate_existance)
        loose = not have and not wm.kickable_opponent_existance
        prev = self._plan if self._plan and self._plan["cycle"] == wm.cycle - 1 else None
        fresh = min(squad, key=lambda p: (p[0], p[1]))
        chaser = fresh
        if prev is not None:
            old = next((p for p in squad if p[1] == prev["chaser"]), None)
            if old is not None and old[0] <= fresh[0] + 2.0:
                chaser = old
        incoming = self._incoming(agent)
        self._shot = incoming
        # Reaching the ball before an opponent is not possession when the ball
        # crosses our goal line first, or when it is loose in our box.
        shot = incoming is not None and incoming[0] <= chaser[0] + 2.0
        in_box = ball.x() < -28.0
        contest = loose and chaser[0] <= max(6.0, opp + 5)
        # HELIOS keeps the ball and walks it. They are kickable the whole way,
        # so a contest that requires a loose ball never starts.
        their_ball = bool(wm.kickable_opponent_existance) and not have
        # A loose ball in our half is a defensive possession, even when our
        # chaser would get there first. Two runners cannot get back in time.
        if shot or (not have and ball.x() < 8.0):
            attacking = False
        else:
            we_win = have or chaser[0] <= opp
            attacking = we_win and (have or chaser[0] < opp)
            if prev is not None and abs(chaser[0] - opp) < 3.0 and ball.x() >= 8.0:
                attacking = prev["mode"] == "attack"
        # A shot we cannot reach is blocked on the line. Their finish is a
        # central strike from about 10 m, so the nearest player steps onto
        # the carrier before that kick. Any other loose ball is collected.
        if shot:
            do_intercept = False
        elif their_ball and ball.x() < 5.0:
            do_intercept = True
        else:
            do_intercept = (in_box and not have and loose) or (
                ball.x() >= -28.0 and contest)
        # In our box everyone defends. Further out, one player stays up for the clearance.
        outlet = None
        if not attacking and ball.x() >= -15.0:
            pool = [p for p in squad if p[1] != chaser[1]]
            if pool:
                outlet = max(pool, key=lambda p: (p[2].x(), -p[1]))
                if prev and prev.get("outlet") is not None:
                    old_o = next((p for p in pool if p[1] == prev["outlet"]), None)
                    if old_o is not None and old_o[2].x() >= outlet[2].x() - 3.0:
                        outlet = old_o
        skip = set()
        if do_intercept:
            skip.add(chaser[1])
        jobs = {}
        if outlet is not None:
            skip.add(outlet[1])
            jobs[outlet[1]] = ("run", self._run_point(agent))
        free = [p for p in squad if p[1] not in skip] or squad
        if attacking:
            jobs.update(self._attack_jobs(agent, squad, chaser[1] if do_intercept else None))
        else:
            tasks = self._defense_tasks(agent, len(free))
            mapping, _cost = self._assign(free, tasks)
            jobs.update(mapping)
        plan = {
            "cycle": wm.cycle,
            "until": wm.cycle + 3,
            "mode": "attack" if attacking else "defend",
            "chaser": chaser[1],
            "reach": chaser[0],
            "opp": opp,
            "intercept": do_intercept,
            "outlet": None if outlet is None else outlet[1],
            "jobs": jobs,
        }
        plan = self._stick(agent, prev, plan, free)
        self._plan = plan
        return plan

    def _attack_jobs(self, agent, squad, busy):
        ball = agent.wm.ball.position
        if busy is None:
            busy = min(squad, key=lambda p: (p[2].dist(ball), p[1]))[1]
        free = [p for p in squad if p[1] != busy] or squad
        ordered = sorted(free, key=lambda p: (p[2].x(), p[1]))
        jobs = {ordered[0][1]: ("safety", self._safety_point(agent))}
        if ordered[-1][1] != ordered[0][1]:
            jobs[ordered[-1][1]] = ("run", self._run_point(agent))
        link = self._link_point(agent)
        for p in free:
            if p[1] not in jobs:
                jobs[p[1]] = ("link", link)
        return jobs

    def _stick(self, agent, prev, plan, free):
        if prev is None or agent.wm.cycle > prev.get("until", 0):
            return plan
        if prev["mode"] != plan["mode"]:
            return plan
        # A new chaser must not make the three on the line trade places.
        if plan["mode"] == "attack" and prev["chaser"] != plan["chaser"]:
            return plan
        if plan["intercept"] and plan["chaser"] in prev["jobs"]:
            return plan
        # Rebuild points, keep the same player on each role.
        if plan["mode"] == "attack":
            far_y = -6.0 if agent.wm.ball.position.y() >= 0.0 else 6.0
            points = {
                "run": self._run_point(agent),
                "safety": self._safety_point(agent),
                "link": self._link_point(agent),
                "cover": self._mouth(agent, 0.0),
                "far": self._mouth(agent, far_y),
            }
        else:
            points = {name: point for name, point, _w in self._defense_tasks(agent, len(free))}
            if plan.get("outlet") is not None:
                points["run"] = self._run_point(agent)
        jobs = {}
        for unum, (name, _point) in prev["jobs"].items():
            if name not in points:
                return plan
            if not any(p[1] == unum for p in self._squad(agent)):
                return plan
            jobs[unum] = (name, points[name])
        old = self._job_cost(agent, jobs)
        new = self._job_cost(agent, plan["jobs"])
        if new + 3.0 < old:
            return plan
        plan["jobs"] = jobs
        plan["until"] = prev["until"]
        plan["outlet"] = prev.get("outlet")
        return plan

    def _job_cost(self, agent, jobs):
        squad = {p[1]: p for p in self._squad(agent)}
        cost = 0.0
        for unum, (name, point) in jobs.items():
            pl = squad.get(unum)
            if pl is None:
                return 1.0e6
            cyc = self._cycles(pl[2], pl[3], point, 0.8, body=pl[4], limit=25)
            weight = self.ROLE_WEIGHT.get(name, 1.0)
            cost += weight * cyc
            if name == "cover":
                cost += cyc
        return cost

    def _assign(self, players, tasks):
        if not tasks:
            return {}, 0.0
        players = sorted(players, key=lambda p: p[1])
        best_key = None
        best_map = {}
        for perm in itertools.permutations(players, len(tasks)):
            cost = 0.0
            mapping = {}
            for pl, (name, point, weight) in zip(perm, tasks):
                cyc = self._cycles(pl[2], pl[3], point, 0.8, body=pl[4], limit=25)
                cost += weight * cyc
                if name == "cover":
                    cost += cyc
                mapping[pl[1]] = (name, point)
            key = (round(cost, 3), tuple(pl[1] for pl in perm))
            if best_key is None or key < best_key:
                best_key = key
                best_map = mapping
        return best_map, best_key[0]

    def _mouth(self, agent, y):
        """A spot on our goal line, inside the posts. Not the clamped pitch point."""
        sp = agent.server_params
        y = max(-6.4, min(6.4, y))
        y = max(-sp.pitch_half_width + 1.0, min(sp.pitch_half_width - 1.0, y))
        # 1.8 m in front of the line, so the ball meets the player instead of
        # crossing behind them. Kick range is about a metre.
        return Vector2D(-sp.pitch_half_length + 1.8, y)

    def _defense_tasks(self, agent, n):
        if n <= 0:
            return []
        sp = agent.server_params
        ball = agent.wm.ball.position
        half = sp.pitch_half_length
        goal = Vector2D(-half, 0.0)
        inc = getattr(self, "_shot", None)
        # Posts 12 m apart, and the spare player 6 m in front of them on the
        # shot. The old wall put all three on the same metre of the line.
        if inc is not None or ball.x() < -18.0:
            near = Vector2D(-half + 1.0, -6.0)
            far = Vector2D(-half + 1.0, 6.0)
            yb = inc[1] if inc is not None else ball.y()
            yb = max(-5.0, min(5.0, yb))
            cover = Vector2D(-half + 6.0, yb)
            ang = (goal - ball).th().degree()
            raw = ball + Vector2D.polar2vector(3.2, ang)
            press = self._clamp(sp, max(raw.x(), -half + 10.0), raw.y())
            tasks = [("cover", cover, self.ROLE_WEIGHT["cover"]),
                     ("near", near, self.ROLE_WEIGHT["near"]),
                     ("far", far, self.ROLE_WEIGHT["far"]),
                     ("press", press, self.ROLE_WEIGHT["press"])]
            return tasks[:max(1, n)]
        else:
            cover_x = min(ball.x() - 16.0, -12.0)
            cover = self._clamp(sp, cover_x, max(-7.0, min(7.0, ball.y() * 0.2)))
            screen = self._clamp(sp, min(ball.x() - 6.0, cover_x + 7.0),
                                 max(-9.0, min(9.0, ball.y() * 0.35)))
            near = self._clamp(sp, cover_x + 2.0, max(-12.0, min(12.0, ball.y() * 0.45)))
        threat = self._threat(agent)
        if threat is not None and ball.x() >= -28.0:
            to_goal = goal - threat
            mark = threat + to_goal.set_length_vector(min(2.2, max(0.4, to_goal.r() * 0.45)))
            screen = self._clamp(sp, mark.x(), mark.y())
        ang = (goal - ball).th().degree()
        raw = ball + Vector2D.polar2vector(2.4, ang)
        press = self._clamp(sp, raw.x(), raw.y())
        # Only as many tasks as players. Cover, then the most dangerous mark.
        tasks = [("cover", cover, self.ROLE_WEIGHT["cover"]),
                 ("screen", screen, self.ROLE_WEIGHT["screen"])]
        if ball.x() < -28.0:
            tasks.append(("near", near, self.ROLE_WEIGHT["near"]))
            tasks.append(("press", press, self.ROLE_WEIGHT["press"]))
        else:
            tasks.append(("press", press, self.ROLE_WEIGHT["press"]))
            tasks.append(("near", near, self.ROLE_WEIGHT["near"]))
        return tasks[:max(1, n)]

    def _cover_point(self, agent):
        tasks = self._defense_tasks(agent, 1)
        return tasks[0][1]

    def _threat(self, agent):
        """Their field player nearest our goal who is not on the ball, if close enough to matter."""
        wm = agent.wm
        ball = wm.ball.position
        goal = Vector2D(-agent.server_params.pitch_half_length, 0.0)
        opps = _field(wm.opponents)
        if len(opps) < 2:
            return None
        carrier = min(opps, key=lambda o: (o.position.dist(ball), o.uniform_number))
        rest = [o for o in opps if o.uniform_number != carrier.uniform_number
                and o.position.x() < ball.x() + 4.0 and o.position.dist(goal) < 32.0]
        if not rest:
            return None
        return min(rest, key=lambda o: (o.position.dist(goal), o.uniform_number)).position

    def _go(self, agent, target, urgent, thr):
        wm = agent.wm
        if wm.self.position.dist(target) <= thr:
            Action.turn_to_ball(agent)
            return
        # Dodging inside our box walks a post player into the teammate beside them.
        Action.go_to_point(
            agent, target,
            max_dash_power=self._power(agent, urgent),
            distance_threshold=thr,
            dodge=False if wm.ball.position.x() < -18.0 else self._nearest_opp(wm) < 2.3)

    # ----------------------------------------------------------------- utils

    def _power(self, agent, urgent):
        ratio = agent.wm.self.stamina / agent.server_params.stamina_max
        if urgent:
            return 100.0 if ratio > 0.22 else 65.0
        if ratio > 0.55:
            return 85.0
        if ratio > 0.35:
            return 55.0
        return 30.0

    def _nearest_opp(self, wm):
        dists = [o.dist_from_self for o in wm.opponents if o.uniform_number > 0]
        return min(dists) if dists else 100.0

    def _rel(self, agent, target):
        desired = (target - agent.wm.self.position).th().degree()
        return _wrap(desired - float(agent.wm.self.body_direction))

    def _in_pitch(self, sp, point, margin=1.0):
        return (abs(point.x()) < sp.pitch_half_length - margin
                and abs(point.y()) < sp.pitch_half_width - margin)

    def _clamp(self, sp, x, y):
        x = max(-sp.pitch_half_length + 1.5, min(sp.pitch_half_length - 1.5, x))
        y = max(-sp.pitch_half_width + 1.5, min(sp.pitch_half_width - 1.5, y))
        return Vector2D(x, y)

    def _lane_taken(self, ball, target, gap=2.1):
        """An opponent standing on the pass, not only one who wins the race to a sample."""
        opps = self._opps if getattr(self, "_opps", None) is not None else []
        abx, aby = target.x() - ball.x(), target.y() - ball.y()
        ab2 = abx * abx + aby * aby
        if ab2 < 1.0:
            return False
        for opp in opps:
            if getattr(opp, "is_goalie", False):
                continue
            if self._segment_dist(ball, target, opp.position) >= gap:
                continue
            t = ((opp.position.x() - ball.x()) * abx + (opp.position.y() - ball.y()) * aby) / ab2
            if 0.08 < t < 0.92:
                return True
        return False

    def _segment_dist(self, a, b, p):
        abx, aby = b.x() - a.x(), b.y() - a.y()
        ab2 = abx * abx + aby * aby
        if ab2 < 1e-6:
            return p.dist(a)
        t = max(0.0, min(1.0, ((p.x() - a.x()) * abx + (p.y() - a.y()) * aby) / ab2))
        dx = p.x() - (a.x() + t * abx)
        dy = p.y() - (a.y() + t * aby)
        return math.hypot(dx, dy)


class Agent2(StarterAgent):
    def on_ball(self, agent) -> None:
        return None

    def off_ball(self, agent) -> None:
        return None
