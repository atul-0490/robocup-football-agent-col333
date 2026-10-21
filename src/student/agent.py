# Depth-1 search over shots, passes and dribbles. An action survives only
# when our player reaches the ball before every opponent. Off the ball,
# every teammate computes the same press / cover / mark assignment.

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


def _dash_cycles(dist, speed_max):
    """Cycles to cover `dist` from rest at the default dash accel."""
    if dist <= 0.05:
        return 0
    speed = 0.0
    covered = 0.0
    accel = min(0.62, speed_max)
    decay = 0.4
    for n in range(1, 45):
        speed = min(speed_max, speed * decay + accel)
        covered += speed
        if covered >= dist:
            return n
    return 45 + int((dist - covered) / max(0.2, speed_max))


class Agent1(StarterAgent):
    """Search a small action set; keep the action our model says we win.

    On the ball the candidates are goal-mouth shots, passes to a
    teammate's feet, a ring around them, and a lead, plus a few dribble
    rays. Each kick is rolled forward and thrown out if any opponent
    can touch the ball on the way. Off the ball, one player presses,
    one covers the goal, and the others mark. The same sort produces
    the same jobs on every process.
    """

    # A shot the keeper is clearly late for. Weaker shots go through _search.
    SHOT_FORCE = 200.0

    def __init__(self):
        super().__init__()
        self._commit = None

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
        wm = agent.wm
        nearest = self._nearest_opp(wm)
        if self._reuse(agent, nearest):
            return
        if self._force_shot(agent):
            return
        if self._outlet_pass(agent, nearest):
            return
        plan = self._search(agent, nearest)
        if (plan is None or plan[0] == "clear") and self._emergency_shot(agent):
            return
        if plan is None:
            note(agent, "clear")
            Action.clear(agent)
            return
        kind, payload, score = plan
        ball = wm.ball.position
        if kind == "trap" and nearest > 4.5:
            note(agent, "trap")
            Action.stop_ball(agent)
            Action.clear(agent)
            return
        if kind == "shoot":
            self._commit = None
            note(agent, "shoot", x=round(ball.x(), 1), s=round(score, 0))
            Action.kick_one_step(agent, payload)
            return
        if kind == "dribble":
            self._commit = None
            note(agent, "dribble", x=round(payload.x(), 1), s=round(score, 0))
            Action.dribble(agent, payload)
            return
        if kind == "hold":
            self._commit = None
            note(agent, "hold")
            Action.hold(agent)
            return
        if kind == "clear":
            self._commit = None
            note(agent, "clear", s=round(score, 0))
            Action.clear(agent)
            return
        target, arrive = payload
        self._commit = (wm.cycle + 3, target, arrive)
        note(agent, "pass", x=round(target.x(), 1), n=arrive, s=round(score, 0))
        Action.kick(agent, target, arrive, accept_late=2)

    def _outlet_pass(self, agent, nearest):
        """Ball into the path of the teammate already furthest up the pitch."""
        if nearest < 3.2:
            return False
        wm = agent.wm
        sp = agent.server_params
        ball = wm.ball.position
        mates = [tm for tm in _field(wm.teammates)
                 if ball.x() + 2.0 < tm.position.x() < wm.offside_line_x - 0.5]
        if not mates:
            return False
        tm = max(mates, key=lambda p: (p.position.x(), -p.uniform_number))
        x = min(wm.offside_line_x - 1.2, max(tm.position.x() + 1.5, ball.x() + 6.0))
        y = max(-8.0, min(8.0, tm.position.y()))
        target = Vector2D(x, y)
        if not self._in_pitch(sp, target, 1.2) or self._offside_risk(wm, ball, target):
            return False
        dist = ball.dist(target)
        if dist < 5.0 or dist > 28.0:
            return False
        mate_c = self._cycles(tm.position, tm.velocity, target, 0.6, 1)
        arrive = self._min_ball_cycles(dist, sp.ball_decay, sp.ball_speed_max)
        if arrive is None or mate_c > arrive + 3:
            return False
        if self._race_margin(agent, ball, target, max(arrive, mate_c)) < 1:
            return False
        self._commit = (wm.cycle + 3, target, arrive)
        note(agent, "pass", x=round(target.x(), 1), n=arrive, s=200)
        Action.kick(agent, target, arrive, accept_late=2)
        return True

    def _force_shot(self, agent):
        ball = agent.wm.ball.position
        half = agent.server_params.pitch_half_length
        if ball.x() < half - 20.0 or abs(ball.y()) > 18.0:
            return False
        best = self._best_shot(agent)
        if best is None or best[0] < self.SHOT_FORCE:
            return False
        self._commit = None
        note(agent, "shoot", x=round(ball.x(), 1), s=round(best[0], 0))
        Action.kick_one_step(agent, best[1])
        return True

    def _emergency_shot(self, agent):
        """Close in with nothing better on: shoot at the open post rather than clear."""
        wm = agent.wm
        sp = agent.server_params
        ball = wm.ball.position
        half = sp.pitch_half_length
        if ball.dist(Vector2D(half, 0.0)) > 16.0 or abs(ball.y()) > 12.0:
            return False
        post = sp.goal_width / 2.0 - 0.7
        gk = Tools.get_opponent_goalie(agent)
        if gk is not None:
            ys = sorted((post, -post), key=lambda yy: -abs(gk.position.y() - yy))
        else:
            ys = (-post, post) if ball.y() >= 0.0 else (post, -post)
        opps = _field(wm.opponents)
        mates = _field(wm.teammates)
        for y in ys:
            target = Vector2D(half, y)
            if any(self._segment_dist(ball, target, p.position) < 0.9 for p in opps + mates):
                continue
            self._commit = None
            note(agent, "shoot-emergency", x=round(ball.x(), 1))
            Action.kick_one_step(agent, target)
            return True
        return False

    def _best_shot(self, agent):
        best = [None]

        def keep(score, kind, payload):
            if best[0] is None or score > best[0][0]:
                best[0] = (score, payload)

        self._shots(agent, keep)
        return best[0]

    def _reuse(self, agent, nearest):
        commit = self._commit
        if commit is None or agent.wm.cycle > commit[0]:
            return False
        # A multi-touch kick has to keep the same target. Bail if tackled or
        # if the kick has gone bad since it was chosen.
        if nearest < 1.4:
            self._commit = None
            return False
        _, target, arrive = commit
        why = self._commit_problem(agent, target, arrive)
        if why is not None:
            self._commit = None
            note(agent, "pass-drop", x=round(target.x(), 1), why=why)
            return False
        note(agent, "pass-hold", x=round(target.x(), 1))
        Action.kick(agent, target, arrive, accept_late=2)
        return True

    def _commit_problem(self, agent, target, arrive):
        """Why the committed kick should be abandoned, or None to keep it."""
        wm = agent.wm
        ball = wm.ball.position
        if not self._in_pitch(agent.server_params, target, 1.0):
            return "pitch"
        if self._offside_risk(wm, ball, target, wm.self.position.dist(target)):
            return "offside"
        if self._race_margin(agent, ball, target, arrive) < 0:
            return "race"
        shot = self._best_shot(agent)
        if shot is not None and shot[0] >= self.SHOT_FORCE:
            return "shot"
        return None

    def _search(self, agent, nearest):
        """Anytime: shots and safe kicks first, wider samples while the budget holds."""
        best = [None]

        def keep(score, kind, payload):
            if best[0] is None or score > best[0][0]:
                best[0] = (score, kind, payload)

        self._shots(agent, keep)
        self._cutback(agent, nearest, keep)
        self._cross(agent, keep)
        if best[0] is not None and best[0][1] == "shoot" and best[0][0] > 170:
            return best[0][1], best[0][2], best[0][0]
        self._direct_passes(agent, nearest, keep)
        self._lead_passes(agent, nearest, keep)
        self._push(agent, nearest, keep)
        self._dribbles(agent, nearest, keep, long=False)
        self._basics(agent, nearest, keep)
        room = (agent.budget.decision_remaining_ms > 45
                and agent.budget.remaining_ms > 600)
        if room and (best[0] is None or best[0][0] < 80):
            self._ring_passes(agent, nearest, keep)
            self._dribbles(agent, nearest, keep, long=True)
        if best[0] is None:
            return None
        score, kind, payload = best[0]
        return kind, payload, score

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
            # A long shot the keeper only just misses rarely beats kick noise.
            score = 150.0 + min(late, 6.0) * 12.0 + (24.0 - dist) * 2.5
            if abs(ball.y()) > 14.0:
                score -= 70.0
            keep(score, "shoot", target)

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
                need = self._cycles(gk.position, gk.velocity, Vector2D(half - 0.4, y_line), 1.15, 1)
                return (need - n) if need >= n else None
            if abs(pos.y()) > sp.pitch_half_width:
                return None
            if n > 2 and self._someone_there(opps, pos, n - 1, 0.8):
                return None
            if gk is not None and pos.x() > pen_x and abs(pos.y()) < 20.5:
                if self._cycles(gk.position, gk.velocity, pos, 1.45, 1) <= n:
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
        if not self._in_pitch(sp, target, 1.4):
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
        if not lead and nearest > 5.0 and progress < 4.0 and inside < 4.0:
            return
        if progress < -1.5 and nearest > 3.2 and abs(ball.y()) < 12.0 and inside < 4.0:
            return
        mate_c = self._cycles(tm.position, tm.velocity, target, 0.7, 1)
        arrive = self._arrive(dist, mate_c, sp.ball_decay, sp.ball_speed_max)
        if arrive is None:
            return
        margin = self._race_margin(agent, ball, target, arrive)
        need = 2 if bonus >= 40.0 else (4 if ball.x() < -12.0 else (3 if nearest < 4.0 else 2))
        if margin < need:
            return
        # Past a few cycles, extra margin does not make the pass safer.
        score = target.x() * 1.15 + min(margin, 6) * 6.0 + progress * 2.6
        space = min((o.position.dist(target) for o in wm.opponents if o.uniform_number > 0),
                    default=8.0)
        score += min(space, 8.0) * 1.5
        if progress > 6.0:
            score += 18.0
        if inside > 4.0:
            score += 20.0
        if progress < -1.0:
            score -= 10.0
        if dist > 20.0:
            score -= 8.0
        score += bonus
        if margin >= 2 and progress > -1.0:
            score += 32.0
        if self._finish_from(agent, target):
            score += 48.0
        if nearest < 2.6:
            score -= 30.0
        keep(score, "pass", (target, arrive))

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
        opps = [o for o in agent.wm.opponents if o.uniform_number > 0]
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
                cyc = self._cycles(opp.position, opp.velocity, pos, buf, 0)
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
            if mate_d > opp_d - 1.0 or mate_d > 16.0:
                continue
            if self._offside_risk(wm, ball, target):
                continue
            arrive = self._min_ball_cycles(dist, sp.ball_decay, sp.ball_speed_max)
            if arrive is None:
                continue
            # The endpoint test ignores the keeper and the flight path.
            if self._race_margin(agent, ball, target, arrive) < 0:
                continue
            # Beyond ~8 m of separation the receiver is free either way.
            score = 96.0 + min(opp_d - mate_d, 8.0) * 7.0 + max(0.0, 28.0 - dist) * 0.4
            if mate_d < 3.0:
                score += 40.0
            keep(score, "pass", (target, arrive))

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
            travel = ball.dist(target)
            mate_c = self._cycles(me.position, me.velocity, target, 0.5, 1)
            arrive = self._min_ball_cycles(travel, sp.ball_decay, sp.ball_speed_max)
            if arrive is None or mate_c > arrive + 1:
                continue
            margin = self._race_margin(agent, ball, target, arrive)
            if margin < 2:
                continue
            score = (target.x() - ball.x()) * 6.0 + min(margin, 6) * 5.0 + 24.0
            keep(score, "pass", (target, arrive))

    def _dribbles(self, agent, nearest, keep, long):
        if nearest < 4.0:
            return
        wm = agent.wm
        sp = agent.server_params
        ball = wm.ball.position
        if ball.x() < -15.0 and nearest < 6.0:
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
            if min(clearance, end_clear) < 3.0:
                continue
            gained = target.x() - ball.x()
            cut_in = abs(ball.y()) - abs(target.y())
            if gained < 0.8 and not (abs(ball.y()) > 16.0 and cut_in > 5.0):
                continue
            score = gained * 4.5 + min(end_clear, 8.0) * 1.0 + target.x() * 0.15
            if abs(target.y()) + 1.0 < abs(ball.y()):
                score += 14.0
            if abs(target.y()) > abs(ball.y()) + 1.5:
                score -= 18.0
            if nearest > 6.0:
                score += 6.0
            if self._finish_from(agent, target):
                score += 28.0
            keep(score, "dribble", target)

    def _basics(self, agent, nearest, keep):
        ball = agent.wm.ball.position
        if ball.x() > 25.0:
            if nearest < 2.1:
                keep(18.0, "clear", None)
        elif nearest < 3.0 or (ball.x() < -18.0 and nearest < 8.0):
            keep(34.0 if ball.x() < -22.0 else 24.0, "clear", None)
        elif nearest > 9.0 and ball.x() > 15.0:
            keep(4.0, "hold", None)

    def _finish_from(self, agent, origin):
        """Whether a ball played to `origin` leaves a shot the keeper cannot cover."""
        sp = agent.server_params
        half = sp.pitch_half_length
        if origin.x() < half - 24.0:
            return False
        gk = Tools.get_opponent_goalie(agent)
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
            need = self._cycles(gk.position, gk.velocity, Vector2D(half - 0.4, y), 1.3, 0)
            if need >= cycles + 2:
                return True
        return False

    def _someone_there(self, players, pos, cycle, buf):
        for p in players:
            if self._cycles(p.position, p.velocity, pos, buf, 0) <= cycle:
                return True
        return False

    def _cycles(self, pos, vel, point, buf, turn):
        dx = point.x() - pos.x()
        dy = point.y() - pos.y()
        dist = math.hypot(dx, dy) - buf
        if dist <= 0.1:
            return 0
        if vel is not None:
            along = (vel.x() * dx + vel.y() * dy) / max(1e-6, math.hypot(dx, dy))
            dist -= max(0.0, along) * 2.0
        speed = 1.05
        return _dash_cycles(dist, speed) + (turn if dist > 1.2 else 0)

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

    # --------------------------------------------------------------- movement

    def _off_ball(self, agent) -> None:
        wm = agent.wm
        if self._tackle(agent):
            return
        squad = self._squad(agent)
        me = wm.self.uniform_number
        chaser = min(squad, key=lambda p: (p[0], p[1]))
        opp = wm.intercept_table.first_opponent_reach_steps
        have = bool(wm.kickable_teammate_existance)
        mine = next(p for p in squad if p[1] == me)
        we_win = have or mine[0] <= opp or chaser[0] <= opp
        loose = not have and not wm.kickable_opponent_existance
        contest = loose and chaser[0] <= max(6.0, opp + 5)
        ball_x = wm.ball.position.x()
        attacking = we_win and (have or chaser[0] < opp)
        # The furthest player stays on the last defender, including while we
        # are pinned in our box, so a clearance has someone to land on.
        outlet = None
        if not attacking:
            pool = [p for p in squad if p[1] != chaser[1]]
            if pool:
                outlet = max(pool, key=lambda p: (p[2].x(), -p[1]))
        if outlet is not None and me == outlet[1]:
            target = self._run_point(agent)
            note(agent, "run", x=round(target.x(), 1))
            self._go(agent, target, urgent=True, thr=1.3)
            return
        home = [p for p in squad if outlet is None or p[1] != outlet[1]] or squad
        if ball_x < -28.0 and not have:
            if loose and me == chaser[1]:
                note(agent, "intercept", me=round(chaser[0], 1), opp=opp)
                Action.intercept(agent)
                return
            self._defend(agent, home, ignore=chaser[1] if loose else None)
            return
        if contest and me == chaser[1]:
            note(agent, "intercept", me=round(chaser[0], 1), opp=opp)
            Action.intercept(agent)
            return
        if attacking:
            self._attack(agent, squad)
            return
        rest = [p for p in squad if outlet is None or p[1] != outlet[1]]
        self._defend(agent, rest or squad, ignore=chaser[1] if contest else None)

    def _squad(self, agent):
        """(reach, unum, position) for every field player, this one included."""
        wm = agent.wm
        ball = wm.ball.position
        rows = [(self._reach(wm.intercept_table.self_reach_steps, wm.self.position, ball),
                 wm.self.uniform_number, wm.self.position)]
        for tm in _field(wm.teammates):
            rows.append((self._reach(tm.ball_reach_steps, tm.position, ball),
                         tm.uniform_number, tm.position))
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
        if wm.ball.dist_from_self > 1.8 or wm.self.tackle_probability < 0.7:
            return False
        opp = wm.intercept_table.first_opponent_reach_steps
        mine = wm.intercept_table.self_reach_steps
        if opp > mine and wm.ball.position.x() > -30.0:
            return False
        half = agent.server_params.pitch_half_length
        note(agent, "tackle", p=round(wm.self.tackle_probability, 2))
        Action.tackle(agent, self._rel(agent, Vector2D(half, 0.0)))
        return True

    def _attack(self, agent, squad):
        """Deepest free player stays behind the ball, furthest one runs the line."""
        wm = agent.wm
        me = wm.self.uniform_number
        ball = wm.ball.position
        busy = min(squad, key=lambda p: (p[2].dist(ball), p[1]))
        free = [p for p in squad if p[1] != busy[1]] or squad
        ordered = sorted(free, key=lambda p: (p[2].x(), p[1]))
        safety = ordered[0][1]
        runner = ordered[-1][1]
        if me == runner and me != safety:
            target = self._run_point(agent)
            note(agent, "run", x=round(target.x(), 1))
            self._go(agent, target, urgent=True, thr=1.3)
            return
        if me == safety:
            target = self._safety_point(agent)
            note(agent, "safety", x=round(target.x(), 1))
            self._go(agent, target, urgent=wm.ball.position.x() < 10.0, thr=1.6)
            return
        target = self._link_point(agent)
        note(agent, "link", x=round(target.x(), 1))
        self._go(agent, target, urgent=False, thr=1.4)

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
        opps = _field(wm.opponents)
        best, best_clear = None, -1.0
        for side in (-1.0, 1.0):
            y = ball.y() * 0.35 + side * 6.0
            # Passes shorter than 5 m are never searched.
            if abs(y - ball.y()) < 6.0:
                y = ball.y() + side * 6.0
            point = self._clamp(sp, min(wm.offside_line_x - 1.2, ball.x() + 2.0),
                                max(-20.0, min(20.0, y)))
            clear = min((o.position.dist(point) for o in opps), default=20.0)
            lane = min((self._segment_dist(ball, point, o.position) for o in opps), default=20.0)
            clear = min(clear, lane * 2.0)
            central = best is not None and abs(point.y()) + 3.0 < abs(best.y())
            if clear > best_clear + 1.5 or (clear > best_clear - 1.0 and central):
                best, best_clear = point, clear
        return best

    def _defend(self, agent, squad, ignore=None):
        """Cover stays in the goal mouth. One player presses. The rest block the cutback."""
        wm = agent.wm
        sp = agent.server_params
        ball = wm.ball.position
        me = wm.self.uniform_number
        free = [p for p in squad if p[1] != ignore] or squad
        slots = self._def_slots(sp, ball, pressing=ignore is None, threat=self._threat(agent))
        assigned = {}
        pool = list(free)
        for name, point in slots:
            if not pool:
                break
            chosen = min(pool, key=lambda p: (p[2].dist(point), p[1]))
            assigned[chosen[1]] = (name, point)
            pool = [p for p in pool if p[1] != chosen[1]]
        name, point = assigned.get(me, ("cover", slots[0][1]))
        if name == "press" and not wm.kickable_opponent_existance:
            mine = wm.intercept_table.self_reach_steps
            opp = wm.intercept_table.first_opponent_reach_steps
            if mine <= opp + 3:
                note(agent, "intercept")
                Action.intercept(agent)
                return
        note(agent, name, x=round(point.x(), 1))
        self._go(agent, point, urgent=True, thr=1.0 if name == "cover" else 1.3)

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

    def _def_slots(self, sp, ball, pressing, threat=None):
        half = sp.pitch_half_length
        goal = Vector2D(-half, 0.0)
        ang = (goal - ball).th().degree()
        raw = ball + Vector2D.polar2vector(2.4, ang)
        press = self._clamp(sp, raw.x(), raw.y())
        # In the six-yard box, stand on the ball's line. Further out, stay narrow.
        mouth_y = max(-6.2, min(6.2, ball.y())) if ball.x() < -42.0 else max(-3.2, min(3.2, ball.y() * 0.15))
        if ball.x() < -28.0:
            # Ball is in our box. Cover the goal mouth and the cutback, ignore the corner.
            cover = self._clamp(sp, -half + 2.6, mouth_y)
            screen = self._clamp(sp, -half + 6.0, mouth_y)
            near = self._clamp(sp, -half + 4.5, 5.5 if ball.y() >= 0.0 else -5.5)
        else:
            cover_x = min(ball.x() - 12.0, -4.0 if ball.x() < 12.0 else ball.x() - 16.0)
            cover = self._clamp(sp, cover_x, max(-7.0, min(7.0, ball.y() * 0.2)))
            screen = self._clamp(sp, min(ball.x() - 6.0, cover_x + 7.0),
                                 max(-9.0, min(9.0, ball.y() * 0.35)))
            near = self._clamp(sp, cover_x + 2.0, max(-12.0, min(12.0, ball.y() * 0.45)))
            if threat is not None:
                to_goal = goal - threat
                mark = threat + to_goal.set_length_vector(min(2.0, to_goal.r() * 0.5))
                screen = self._clamp(sp, mark.x(), mark.y())
        # Cover is assigned first so the player nearest the goal stays there.
        slots = [("cover", cover), ("screen", screen), ("near", near)]
        if pressing:
            slots.append(("press", press))
        return slots

    def _go(self, agent, target, urgent, thr):
        wm = agent.wm
        if wm.self.position.dist(target) <= thr:
            Action.turn_to_ball(agent)
            return
        Action.go_to_point(
            agent, target,
            max_dash_power=self._power(agent, urgent),
            distance_threshold=thr,
            dodge=self._nearest_opp(wm) < 2.3)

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
