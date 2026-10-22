# One-step search. Every kick is scored on the same scale and kept only
# when our model says we still have the ball afterwards. Off the ball,
# every teammate computes the same role assignment.

import itertools
import math

from pyrusgeom.angle_deg import AngleDeg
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
        self._shot_at = None
        self._dribble_at = None
        self._carry12 = None
        self._keep_intercept = None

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
        # Cycle 1393: #3 and #5 were both kickable and both dribbled.
        # The higher number leaves the ball.
        me = wm.self.uniform_number
        for tm in self._mates:
            dist = tm.dist_from_ball
            if callable(dist):
                dist = dist()
            if tm.uniform_number < me and dist < 1.1:
                note(agent, "leave")
                return
        # Cycle 876: the touch on their shot was a clearance, and it did not
        # go in. Letting search pass it instead was 6 shots, all scored
        # (2026-10-21_23-07-38). The clearance stays.
        if self._shot is not None and wm.ball.position.x() < -28.0:
            self._commit = None
            note(agent, "clear", q=1.0)
            Action.clear(agent)
            return
        # Cycle 1270: the keeper parried the shot from x 42 and the
        # ball came back. The next touch was another shot, and it scored.
        half = agent.server_params.pitch_half_length
        if wm.ball.position.x() > 36.0 and self._ball_vx(agent) < 0.2:
            aimed = self._one_touch_goal(agent, self._shot_aim(agent, wm.ball.position))
            if aimed is not None:
                self._commit = None
                self._shot_at = wm.cycle
                note(agent, "shoot", x=round(wm.ball.position.x(), 1), q=0.0,
                     ang=round((aimed - wm.ball.position).th().degree(), 0))
                Action.kick_one_step(agent, aimed)
                return
        nearest = self._nearest_opp(wm)
        found = self._search(agent, nearest)
        held = self._commit_value(agent, nearest)
        # A legal kick already in progress has to finish. Dropping it because
        # a new candidate scores higher leaves the first touch with no ball.
        if held is not None:
            found = held
            keeping = True
        else:
            keeping = False
        if not found:
            self._commit = None
            ball = wm.ball.position
            # A clear above our box is one touch to their keeper. The receiver
            # of a pass is in this branch when the press makes every pass fail:
            # stop a moving ball, otherwise carry it.
            if ball.x() > -18.0:
                vel = wm.ball.velocity
                vx = 0.0
                try:
                    vx = vel.x() if callable(getattr(vel, "x", None)) else vel.x
                    vy = vel.y() if callable(getattr(vel, "y", None)) else vel.y
                    vx = float(vx)
                    speed = math.hypot(vx, float(vy))
                except (AttributeError, TypeError, ValueError):
                    speed = 0.0
                    vx = 0.0
                half = agent.server_params.pitch_half_length
                # Past x 28 the one-touch is the finish, including off
                # the middle. Agent2 drew when that touch was skipped.
                if ball.x() > half - 24.0:
                    aimed = self._one_touch_goal(agent, self._shot_aim(agent, ball))
                    if aimed is not None:
                        ang = (aimed - ball).th().degree()
                        # Cycle 1041: from (50.8, -13.7) angle 78 the ball
                        # reached (52.6, -5.4) and the keeper caught it.
                        # Outside |y| 6, an angle of 20 or more is a dribble.
                        # The goal at angle 18 still shoots.
                        if abs(ang) >= 20.0 and abs(ball.y()) > 6.0:
                            step = Vector2D(ball.x() + 4.0, ball.y() * 0.5)
                            note(agent, "dribble", x=round(step.x(), 1), q=0.0)
                            self._dribble(agent, step, ball)
                            self._arm(wm, 6, step.x())
                            return
                        self._shot_at = wm.cycle
                        note(agent, "shoot", x=round(ball.x(), 1), q=0.0,
                             ang=round(ang, 0))
                        Action.kick_one_step(agent, aimed)
                        return
                if speed > 0.8:
                    # Cycle 215: the hold at (16.0, 7.2) let a ball going
                    # backward run out to y 33. Kick that one inside.
                    if vx < 0.0 and ball.x() > 0.0:
                        dest = self._inside(agent, ball)
                        arrive = 6
                        if ball.x() > 15.0:
                            me = wm.self
                            mate_c = self._cycles(me.position, me.velocity, dest, 0.6,
                                                  body=me.body_direction, limit=16)
                            got = self._arrive(ball.dist(dest), mate_c,
                                               agent.server_params.ball_decay,
                                               agent.server_params.ball_speed_max)
                            if got is not None:
                                arrive = got
                        self._commit = (wm.cycle + 3, dest, arrive)
                        note(agent, "pass", x=round(dest.x(), 1), n=arrive, q=0.0)
                        Action.kick(agent, dest, arrive, accept_late=2)
                        return
                    note(agent, "hold", q=0.0)
                    Action.hold(agent)
                    return
                # A dribble at y -12 dodges the ball out of play. Kick it
                # back toward the middle instead. Cycle 90: at x 26, y -9.1
                # the dribble ran out to y -31. Past x 18, |y| 8 is enough.
                if abs(ball.y()) > 10.0 or (abs(ball.y()) > 8.0 and ball.x() > 18.0):
                    # Cycle 285, ball at x 33, y -12. The 5 m kick coasted
                    # to the keeper at x 41 with nobody on it.
                    if ball.x() > half - 24.0:
                        aimed = self._one_touch_goal(agent, self._shot_aim(agent, ball))
                        if aimed is not None:
                            self._shot_at = wm.cycle
                            note(agent, "shoot", x=round(ball.x(), 1), q=0.0,
                                 ang=round((aimed - ball).th().degree(), 0))
                            Action.kick_one_step(agent, aimed)
                            return
                    # Cycle 265: from (18.9, -11.8) the 5 m kick toward x 23.9
                    # was taken six cycles later. With space, aim 18 m on.
                    if (abs(ball.y()) > 10.0 and ball.x() > 18.0 and nearest > 2.5):
                        far = Vector2D(min(ball.x() + 18.0, 36.0), ball.y() * 0.5)
                        me = wm.self
                        mate_c = self._cycles(me.position, me.velocity, far, 0.6,
                                              body=me.body_direction, limit=16)
                        got = self._arrive(ball.dist(far), mate_c,
                                           agent.server_params.ball_decay,
                                           agent.server_params.ball_speed_max)
                        if got is not None:
                            self._commit = (wm.cycle + 3, far, got)
                            note(agent, "pass", x=round(far.x(), 1), n=got, q=0.0)
                            Action.kick(agent, far, got, accept_late=2)
                            return
                    dest = self._inside(agent, ball)
                    arrive = 6
                    # Cycle 226: from x 20.8, y -12.5 the 6-cycle kick
                    # ran to x 27.6 and came back. Stop it from x 15.
                    if ball.x() > 15.0:
                        me = wm.self
                        mate_c = self._cycles(me.position, me.velocity, dest, 0.6,
                                              body=me.body_direction, limit=16)
                        got = self._arrive(ball.dist(dest), mate_c,
                                           agent.server_params.ball_decay,
                                           agent.server_params.ball_speed_max)
                        if got is not None:
                            arrive = got
                    self._commit = (wm.cycle + 3, dest, arrive)
                    note(agent, "pass", x=round(dest.x(), 1), n=arrive, q=0.0)
                    Action.kick(agent, dest, arrive, accept_late=2)
                    return
                ang = (Vector2D(half, 0.0) - ball).th().degree()
                # At x 11 the 4 m dribble never left that spot. Past x 8
                # the carry aims 12 m on, still at his feet, not a coast.
                # Cycle 588 aimed at x 27.8 and the next cycle cut it to
                # x 20.6. A 12 m carry is kept for 3 cycles.
                held = getattr(self, "_carry12", None)
                # Cycle 1210 kept the long aim with the opponent 0.7 m away.
                # Inside 1.2 m the hold ends and the 4 m step is used.
                holding = (held is not None and wm.cycle - held <= 3
                           and nearest >= 1.2)
                if nearest < 1.2:
                    self._carry12 = None
                    holding = False
                # Cycle 519: from (9.8, -2.7) the 12 m aim kept going with
                # the opponent 0.9 m away. Inside 1.2 m the step is 4 m
                # and halfway in. Outside 2.5 m the 12 m carry stays.
                if nearest < 1.2 and ball.x() > 8.0:
                    carry = 4.0
                    dest = Vector2D(ball.x() + 4.0, ball.y() * 0.5)
                else:
                    carry = 12.0 if ball.x() > 8.0 or holding else 4.0
                    dest = ball + Vector2D.polar2vector(carry, ang)
                if carry >= 12.0 and ball.x() > 8.0 and not holding and nearest >= 1.2:
                    self._carry12 = wm.cycle
                # Cycle 1421: still dribbling at x 25.5 with the opponent
                # 1.7 m away. Release while he is still outside 2.5 m.
                if ball.x() > 18.0 and nearest > 2.5:
                    if self._release_36(agent, ball):
                        return
                    dest = self._step_aside(agent, ball, dest)
                # Cycle 1413: empty dribble at x 18.2 with the opponent
                # 2.2 m away. The 4 m step waits if a 12 m carry is live.
                elif ball.x() > 12.0 and nearest <= 2.5 and not holding:
                    dest = ball + Vector2D.polar2vector(4.0, ang)
                    dest = self._step_aside(agent, ball, dest)
                    # Cycle 643: from (16.4, -4.1) with the opponent 1.1 m
                    # away the step ran out to y -20. Pull y in from |y| 4.
                    if nearest < 1.2 or (abs(ball.y()) > 6.0 and ball.x() > 15.0):
                        dest = Vector2D(dest.x(), ball.y() * 0.5)
                elif ball.x() > 12.0 and nearest <= 2.5:
                    dest = self._step_aside(agent, ball, dest)
                # Cycle 585 dribbled at y -8.7 straight on. The goal was
                # scored from y 1.7, so a wide carry comes halfway in.
                if abs(ball.y()) > 6.0 and ball.x() > 15.0 and nearest > 2.5:
                    dest = Vector2D(dest.x(), ball.y() * 0.5)
                # Cycle 1127: from (24.4, -5.1) toward x 28.4, nearest 1.5,
                # the dribble ran out to y -34. Pull y in from |y| 4.
                if abs(ball.y()) > 4.0 and ball.x() > 18.0 and nearest <= 2.5:
                    dest = Vector2D(dest.x(), ball.y() * 0.5)
                # Cycle 1317: from (24.0, 4.2) toward x 28.0, nearest 1.8,
                # the ball was at (24.7, -3.3) three cycles later.
                if ball.x() > 20.0 and nearest <= 2.0:
                    step = Vector2D(ball.x() + 4.0, ball.y() * 0.5)
                    me = wm.self
                    mate_c = self._cycles(me.position, me.velocity, step, 0.6,
                                          body=me.body_direction, limit=16)
                    got = self._arrive(ball.dist(step), mate_c,
                                       agent.server_params.ball_decay,
                                       agent.server_params.ball_speed_max)
                    if got is not None:
                        self._commit = (wm.cycle + 3, step, got)
                        note(agent, "pass", x=round(step.x(), 1), n=got, q=0.0)
                        Action.kick(agent, step, got, accept_late=2)
                        return
                # Cycle 559: the held 12 m dribble at (25.4, -5.8) had the
                # opponent 1.8 m away, so the 1.5 m kick did not apply.
                if holding and nearest <= 2.0 and ball.x() > 18.0:
                    # Cycle 695: from (24.4, -6.4) the 5 m kick toward x 29.4
                    # ran out to y -21. Inside |y| 8, dribble inward.
                    if abs(ball.y()) < 8.0:
                        step = Vector2D(ball.x() + 4.0, ball.y() * 0.5)
                        note(agent, "dribble", x=round(step.x(), 1), q=0.0)
                        self._dribble(agent, step, ball)
                        self._arm(wm, 6, step.x())
                        return
                    dest = self._inside(agent, ball)
                    me = wm.self
                    mate_c = self._cycles(me.position, me.velocity, dest, 0.6,
                                          body=me.body_direction, limit=16)
                    got = self._arrive(ball.dist(dest), mate_c,
                                       agent.server_params.ball_decay,
                                       agent.server_params.ball_speed_max)
                    if got is not None:
                        self._commit = (wm.cycle + 3, dest, got)
                        note(agent, "pass", x=round(dest.x(), 1), n=got, q=0.0)
                        Action.kick(agent, dest, got, accept_late=2)
                        return
                # Cycle 259: the one-touch returned nothing at (31.8, -4.2)
                # and the dribble toward x 35.7 sent the ball out to y -22.
                if ball.x() > 28.0 and abs(ball.y()) < 6.0:
                    me = wm.self
                    mate_c = self._cycles(me.position, me.velocity, dest, 0.6,
                                          body=me.body_direction, limit=16)
                    got = self._arrive(ball.dist(dest), mate_c,
                                       agent.server_params.ball_decay,
                                       agent.server_params.ball_speed_max)
                    if got is not None:
                        self._commit = (wm.cycle + 3, dest, got)
                        note(agent, "pass", x=round(dest.x(), 1), n=got, q=0.0)
                        Action.kick(agent, dest, got, accept_late=2)
                        return
                note(agent, "dribble", x=round(dest.x(), 1), q=0.0)
                self._dribble(agent, dest, ball)
                return
            played = self._to_runner(agent, ball)
            if played is not None:
                target, arrive = played
                self._commit = (wm.cycle + 3, target, arrive)
                note(agent, "pass", x=round(target.x(), 1), n=arrive, q=0.0)
                Action.kick(agent, target, arrive, accept_late=3)
                self._arm(wm, arrive, target.x())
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
            self._release_shot(agent, payload, nearest, qn)
            self._arm(wm, 8, ball.x() + 8.0)
            return
        if kind == "dribble":
            self._commit = None
            # Cycle 93: from x 29.4 the dribble aimed at x 41 and
            # there was no shot. Try the one-touch first.
            if ball.x() > 28.0 and abs(ball.y()) < 6.0:
                aimed = self._one_touch_goal(agent, self._shot_aim(agent, ball))
                if aimed is not None:
                    ang = (aimed - ball).th().degree()
                    # Cycle 645: from (34.4, -4.2) angle 8 reached
                    # (48.1, -2.0) and the keeper caught it. In the
                    # mid band, under 10 degrees, dribble.
                    if (32.0 < ball.x() <= 36.0 and abs(ball.y()) > 2.5
                            and abs(ang) < 10.0):
                        step = Vector2D(ball.x() + 4.0, ball.y() * 0.5)
                        note(agent, "dribble", x=round(step.x(), 1), q=qn)
                        self._dribble(agent, step, ball)
                        self._arm(wm, 6, step.x())
                        return
                    # Cycle 1319: from (31.5, -4.0) angle 6 the keeper
                    # had the ball. Between x 30 and x 32, where |y| is
                    # at least 2 and at most 4, dribble when the inside
                    # arrival is missing. The mid-band dribble stays.
                    if (30.0 < ball.x() <= 32.0
                            and 2.0 <= abs(ball.y()) <= 4.0
                            and abs(ang) < 10.0):
                        dest = self._inside(agent, ball)
                        me = wm.self
                        mate_c = self._cycles(me.position, me.velocity, dest, 0.6,
                                              body=me.body_direction, limit=16)
                        got = self._arrive(ball.dist(dest), mate_c,
                                           agent.server_params.ball_decay,
                                           agent.server_params.ball_speed_max)
                        if got is None:
                            step = Vector2D(ball.x() + 4.0, ball.y() * 0.5)
                            note(agent, "dribble", x=round(step.x(), 1), q=qn)
                            self._dribble(agent, step, ball)
                            self._arm(wm, 6, step.x())
                            return
                    self._shot_at = wm.cycle
                    note(agent, "shoot", x=round(ball.x(), 1), q=qn,
                         ang=round(ang, 0))
                    Action.kick_one_step(agent, aimed)
                    return
            if abs(ball.y()) > 10.0:
                dest = self._inside(agent, ball)
                self._commit = (wm.cycle + 3, dest, 6)
                note(agent, "pass", x=round(dest.x(), 1), n=6, q=qn)
                Action.kick(agent, dest, 6, accept_late=2)
                self._arm(wm, 6, dest.x())
                return
            dest = payload
            # Cycle 952: from x 10.4 the dribble aimed at x 11.3 with
            # the opponent 5 m away. With that much space, carry 12 m.
            if (ball.x() > 0.0 and nearest > 2.5
                    and dest.x() < ball.x() + 3.0):
                half = agent.server_params.pitch_half_length
                ang = (Vector2D(half, 0.0) - ball).th().degree()
                dest = ball + Vector2D.polar2vector(12.0, ang)
                self._carry12 = wm.cycle
            note(agent, "dribble", x=round(dest.x(), 1), q=qn)
            self._dribble(agent, dest, ball)
            self._arm(wm, 6, dest.x())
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
        # The one-touch before a dribble scored from x 32. Try it
        # before a pass in the same area. If it is unavailable, pass.
        if ball.x() > 28.0 and abs(ball.y()) < 6.0:
            aimed = self._one_touch_goal(agent, self._shot_aim(agent, ball))
            if aimed is not None:
                ang = (aimed - ball).th().degree()
                # Cycle 645: from (34.4, -4.2) angle 8 the keeper
                # caught the ball. In the mid band, under 10 degrees,
                # dribble. Outside the mid band this one-touch shoots.
                if (32.0 < ball.x() <= 36.0 and abs(ball.y()) > 2.5
                        and abs(ang) < 10.0):
                    step = Vector2D(ball.x() + 4.0, ball.y() * 0.5)
                    note(agent, "dribble", x=round(step.x(), 1), q=qn)
                    self._dribble(agent, step, ball)
                    self._arm(wm, 6, step.x())
                    return
                # Cycle 1319: from (31.5, -4.0) angle 6 the keeper
                # had the ball. Between x 30 and x 32, where |y| is
                # at least 2 and at most 4, dribble when the inside
                # arrival is missing. The mid-band dribble stays.
                if (30.0 < ball.x() <= 32.0
                        and 2.0 <= abs(ball.y()) <= 4.0
                        and abs(ang) < 10.0):
                    dest = self._inside(agent, ball)
                    me = wm.self
                    mate_c = self._cycles(me.position, me.velocity, dest, 0.6,
                                          body=me.body_direction, limit=16)
                    got = self._arrive(ball.dist(dest), mate_c,
                                       agent.server_params.ball_decay,
                                       agent.server_params.ball_speed_max)
                    if got is None:
                        step = Vector2D(ball.x() + 4.0, ball.y() * 0.5)
                        note(agent, "dribble", x=round(step.x(), 1), q=qn)
                        self._dribble(agent, step, ball)
                        self._arm(wm, 6, step.x())
                        return
                self._commit = None
                self._shot_at = wm.cycle
                note(agent, "shoot", x=round(ball.x(), 1), q=qn,
                     ang=round(ang, 0))
                Action.kick_one_step(agent, aimed)
                return
        target, arrive = payload
        # Cycle 1160: from (18.0, -5.3) toward x 25.8, nearest 0.8,
        # the committed pass stayed. Between x 15 and x 20, an
        # opponent inside 1.2 m means a 4 m dribble.
        # Cycle 976: from (19.4, -1.3) toward x 23.4, nearest 0.8,
        # the dribble went out to y -7.6. Inside |y| 4, kick the
        # same step when the stoppable arrival exists. Outside |y| 4
        # the dribble stays. The angle-20 goal from (39.3, -2.1)
        # still shoots.
        if (15.0 <= ball.x() <= 20.0 and abs(ball.y()) <= 4.0
                and nearest < 1.2):
            step = Vector2D(ball.x() + 4.0, ball.y() * 0.5)
            me = wm.self
            mate_c = self._cycles(me.position, me.velocity, step, 0.6,
                                  body=me.body_direction, limit=16)
            got = self._arrive(ball.dist(step), mate_c,
                               agent.server_params.ball_decay,
                               agent.server_params.ball_speed_max)
            if got is not None:
                self._commit = (wm.cycle + 3, step, got)
                note(agent, "pass", x=round(step.x(), 1), n=got, q=qn)
                self._arm(wm, got, step.x())
                Action.kick(agent, step, got, accept_late=2)
                return
        if 15.0 <= ball.x() <= 20.0 and nearest < 1.2:
            step = Vector2D(ball.x() + 4.0, ball.y() * 0.5)
            note(agent, "dribble", x=round(step.x(), 1), q=qn)
            self._dribble(agent, step, ball)
            self._arm(wm, 6, step.x())
            return
        # Cycle 559: from (19.9, -7.0) toward x 26.3, nearest 3.7,
        # the pass went out at y -30.4. Between x 15 and x 20, outside
        # |y| 6, an opponent from 1.2 m to 4 m and a gain under 8 m is
        # a 4 m dribble. The opponent inside 1.2 m still dribbles above.
        if (not keeping and 15.0 <= ball.x() <= 20.0
                and abs(ball.y()) > 6.0 and 1.2 <= nearest < 4.0
                and target.x() < ball.x() + 8.0):
            step = Vector2D(ball.x() + 4.0, ball.y() * 0.5)
            note(agent, "dribble", x=round(step.x(), 1), q=qn)
            self._dribble(agent, step, ball)
            self._arm(wm, 6, step.x())
            return
        # Cycle 1468: from (50.6, -28.0) the pass toward x 50.5 stayed
        # on the goal line. A wide pass with almost no gain goes inside.
        # Cycle 239: from (39.2, -25.2) toward x 44.2 the pass stayed
        # wide and reached y -17. A gain under 12 m is enough.
        if (ball.x() > 36.0 and abs(ball.y()) > 14.0
                and target.x() < ball.x() + 12.0):
            dest = self._inside(agent, ball)
            me = wm.self
            mate_c = self._cycles(me.position, me.velocity, dest, 0.6,
                                  body=me.body_direction, limit=16)
            got = self._arrive(ball.dist(dest), mate_c,
                               agent.server_params.ball_decay,
                               agent.server_params.ball_speed_max)
            # Cycle 956: from (44.5, -32.1) toward x 49.5, nearest 0.6,
            # Helios kept the ball on the sideline. Inside 1.2 m, dribble
            # even when the stoppable arrival exists.
            # Cycle 1231: from (40.2, -17.6) toward x 45.2, nearest 1.4,
            # Helios took the inside kick at y -16.6. From 1.2 m to 1.5 m,
            # dribble as well. At 1.5 m and beyond the inside kick stays.
            # The angle-20 goal from (39.3, -2.1) is inside |y| 14 and
            # still shoots.
            if got is not None and nearest >= 1.5:
                self._commit = (wm.cycle + 3, dest, got)
                note(agent, "pass-hold" if keeping else "pass",
                     x=round(dest.x(), 1), n=got, q=qn)
                if not keeping:
                    self._arm(wm, got, dest.x())
                Action.kick(agent, dest, got, accept_late=2)
                return
            # Cycle 1451: from (36.6, -28.6) toward x 41.6, nearest 0.6,
            # the stoppable inside kick did not exist. Dribble inward.
            # Cycle 652: from (49.4, 20.1) toward x 50.5, nearest 6.3,
            # the same miss stayed on the byline. Outside 1.2 m still dribbles.
            step = Vector2D(ball.x() + 4.0, ball.y() * 0.5)
            note(agent, "dribble", x=round(step.x(), 1), q=qn)
            self._dribble(agent, step, ball)
            self._arm(wm, 6, step.x())
            return
        # Cycle 1254: from (10.8, -0.8) the pass toward x 18.8 rolled
        # to (42.8, -3.5) and nobody was there. With space, aim 18 m on.
        # Cycle 1179: from (3.0, 2.8) toward x 13, nearest 2.2, the pass
        # rolled to y 31. The same aim starts from x 0, outside 2 m.
        # Cycle 1328: from (18.2, -7.3) toward x 23.2, nearest 1.9, the
        # pass rolled to (44.8, 2.5). Outside 1.5 m is enough.
        # Cycle 961: a pass already aimed at x 7.7 was replaced by one
        # aimed at x 19.1, and the ball went back to (-25, -20).
        if (not keeping and ball.x() > 0.0 and nearest > 1.5
                and target.x() < ball.x() + 12.0):
            dest = Vector2D(min(ball.x() + 18.0, 36.0), ball.y())
            me = wm.self
            mate_c = self._cycles(me.position, me.velocity, dest, 0.6,
                                  body=me.body_direction, limit=16)
            got = self._arrive(ball.dist(dest), mate_c,
                               agent.server_params.ball_decay,
                               agent.server_params.ball_speed_max)
            # Cycle 1020: from (12.2, -3.5) toward x 30.2 the ball rolled
            # to (38.4, -3.9). Helios took it. A teammate has to be able
            # to reach the point in that time. The kicker does not count.
            met = False
            if got is not None:
                for tm in self._mates:
                    tc = self._cycles(tm.position, tm.velocity, dest, 1.0,
                                      body=tm.body_direction, limit=26)
                    if tc <= got:
                        met = True
                        break
            if got is not None and met:
                target, arrive = dest, got
            elif (not met and abs(ball.y()) > 8.0
                    and target.x() < ball.x() + 3.0):
                # Cycle 1275: from (20.3, -10.1) toward x 20.8, nearest 2.4.
                # Nobody could meet the longer kick, so the short pass stayed.
                step = Vector2D(ball.x() + 4.0, ball.y() * 0.5)
                note(agent, "dribble", x=round(step.x(), 1), q=qn)
                self._dribble(agent, step, ball)
                self._arm(wm, 6, step.x())
                return
            elif got is None and abs(ball.y()) > 10.0 and not keeping:
                # Cycle 73: from (16.7, -12.3) toward x 21.7 the 18 m
                # arrival did not exist. Dribble inward instead.
                step = Vector2D(ball.x() + 4.0, ball.y() * 0.5)
                note(agent, "dribble", x=round(step.x(), 1), q=qn)
                self._dribble(agent, step, ball)
                self._arm(wm, 6, step.x())
                return
        # Cycle 527: from (9.8, -4.1) toward x 9.4, nearest 0.6, the
        # pass slid sideways and Helios played it back to x 2.
        if (not keeping and ball.x() > 8.0 and nearest < 1.2
                and target.x() < ball.x() + 2.0):
            step = Vector2D(ball.x() + 4.0, ball.y() * 0.5)
            note(agent, "dribble", x=round(step.x(), 1), q=qn)
            self._dribble(agent, step, ball)
            self._arm(wm, 6, step.x())
            return
        # Cycle 302: from (13.7, -4.0) toward x 22.4, nearest 1.1,
        # Helios played the ball out to y 19. Between x 12 and x 18
        # a close pass that gains 2 m or more is a 4 m dribble.
        # Past x 18 the pass stays.
        if (not keeping and 12.0 < ball.x() <= 18.0 and nearest < 1.2
                and target.x() >= ball.x() + 2.0):
            step = Vector2D(ball.x() + 4.0, ball.y() * 0.5)
            note(agent, "dribble", x=round(step.x(), 1), q=qn)
            self._dribble(agent, step, ball)
            self._arm(wm, 6, step.x())
            return
        # Cycle 1237: from (28.8, -5.1) toward x 35.9, nearest 1.3,
        # Helios took the ball at (33.6, 1.3). Dribble inward.
        if (not keeping and ball.x() > 24.0 and abs(ball.y()) > 4.0
                and nearest < 1.5):
            step = Vector2D(ball.x() + 4.0, ball.y() * 0.5)
            # Cycle 745: from (24.9, -10.4) toward x 28.9, nearest 0.9,
            # the dribble went out at y -16.7. Outside |y| 8, kick the
            # same step when the stoppable arrival exists. Between |y| 4
            # and |y| 8 the dribble stays.
            if abs(ball.y()) > 8.0:
                me = wm.self
                mate_c = self._cycles(me.position, me.velocity, step, 0.6,
                                      body=me.body_direction, limit=16)
                got = self._arrive(ball.dist(step), mate_c,
                                   agent.server_params.ball_decay,
                                   agent.server_params.ball_speed_max)
                if got is not None:
                    self._commit = (wm.cycle + 3, step, got)
                    note(agent, "pass", x=round(step.x(), 1), n=got, q=qn)
                    self._arm(wm, got, step.x())
                    Action.kick(agent, step, got, accept_late=2)
                    return
            note(agent, "dribble", x=round(step.x(), 1), q=qn)
            self._dribble(agent, step, ball)
            self._arm(wm, 6, step.x())
            return
        # Cycle 714: from (23.5, -6.8) toward x 36.0, nearest 1.6,
        # Helios took the ball at (34.0, -6.8). Between x 20 and x 24,
        # outside |y| 6, an opponent inside 2 m means a 4 m dribble.
        if (not keeping and 20.0 < ball.x() <= 24.0
                and abs(ball.y()) > 6.0 and nearest < 2.0):
            step = Vector2D(ball.x() + 4.0, ball.y() * 0.5)
            note(agent, "dribble", x=round(step.x(), 1), q=qn)
            self._dribble(agent, step, ball)
            self._arm(wm, 6, step.x())
            return
        # Cycle 953: from (20.9, -6.3) toward x 29.7, nearest 2.6,
        # Helios took the ball. The opponent inside 2 m still dribbles
        # above. From 2 m out to 3 m, dribble as well.
        if (not keeping and 20.0 < ball.x() <= 24.0
                and abs(ball.y()) > 6.0 and 2.0 <= nearest < 3.0):
            step = Vector2D(ball.x() + 4.0, ball.y() * 0.5)
            note(agent, "dribble", x=round(step.x(), 1), q=qn)
            self._dribble(agent, step, ball)
            self._arm(wm, 6, step.x())
            return
        # Cycle 984: from (24.4, -7.7) toward x 29.4, nearest 3.3,
        # Helios took the ball. The opponent inside 3 m still dribbles
        # above, through x 24. From 3 m out to 4 m, through x 25,
        # a gain under 8 m is a 4 m dribble.
        if (not keeping and 20.0 < ball.x() <= 25.0
                and abs(ball.y()) > 6.0 and 3.0 <= nearest < 4.0
                and target.x() < ball.x() + 8.0):
            step = Vector2D(ball.x() + 4.0, ball.y() * 0.5)
            note(agent, "dribble", x=round(step.x(), 1), q=qn)
            self._dribble(agent, step, ball)
            self._arm(wm, 6, step.x())
            return
        # Cycle 254: from (24.3, -3.3) toward x 28.3, nearest 0.7.
        # Past x 24, inside |y| 4, a gain under 6 m with an opponent
        # inside 1.2 m is a 4 m dribble. The |y| > 4 dribble stays.
        if (not keeping and ball.x() > 24.0 and abs(ball.y()) <= 4.0
                and nearest < 1.2 and target.x() < ball.x() + 6.0):
            step = Vector2D(ball.x() + 4.0, ball.y() * 0.5)
            note(agent, "dribble", x=round(step.x(), 1), q=qn)
            self._dribble(agent, step, ball)
            self._arm(wm, 6, step.x())
            return
        # Cycle 315: from (23.6, -3.5) toward x 27.6, nearest 0.6,
        # Helios took the ball. Between x 20 and x 24, inside |y| 4,
        # a gain from 2 m to 6 m with an opponent inside 1.2 m is a
        # 4 m dribble. Past x 24 that dribble stays. Outside |y| 6
        # the other dribbles stay.
        if (not keeping and 20.0 < ball.x() <= 24.0
                and abs(ball.y()) <= 4.0 and nearest < 1.2
                and ball.x() + 2.0 <= target.x() < ball.x() + 6.0):
            step = Vector2D(ball.x() + 4.0, ball.y() * 0.5)
            note(agent, "dribble", x=round(step.x(), 1), q=qn)
            self._dribble(agent, step, ball)
            self._arm(wm, 6, step.x())
            return
        # Cycle 365: from (22.2, -4.1) toward x 26.2, nearest 1.2,
        # the pass went out at y -30.6. Between x 20 and x 24, where
        # |y| is past 4 and at most 6, an opponent inside 1.5 m and a
        # gain under 6 m is a 4 m dribble. Inside |y| 4 stays above.
        # Outside |y| 6 the other dribbles stay.
        # Cycle 1393: from (21.3, -4.8) toward x 25.3, nearest 0.6,
        # Helios took the dribble. Inside 1.2 m, kick the same step
        # when the stoppable arrival exists. From 1.2 m to 1.5 m the
        # dribble stays.
        if (not keeping and 20.0 < ball.x() <= 24.0
                and 4.0 < abs(ball.y()) <= 6.0 and nearest < 1.5
                and target.x() < ball.x() + 6.0):
            step = Vector2D(ball.x() + 4.0, ball.y() * 0.5)
            if nearest < 1.2:
                me = wm.self
                mate_c = self._cycles(me.position, me.velocity, step, 0.6,
                                      body=me.body_direction, limit=16)
                got = self._arrive(ball.dist(step), mate_c,
                                   agent.server_params.ball_decay,
                                   agent.server_params.ball_speed_max)
                if got is not None:
                    self._commit = (wm.cycle + 3, step, got)
                    note(agent, "pass", x=round(step.x(), 1), n=got, q=qn)
                    self._arm(wm, got, step.x())
                    Action.kick(agent, step, got, accept_late=2)
                    return
            note(agent, "dribble", x=round(step.x(), 1), q=qn)
            self._dribble(agent, step, ball)
            self._arm(wm, 6, step.x())
            return
        # Cycle 1441: from (22.0, 5.9) toward x 26.0, nearest 1.9,
        # Helios took the pass. From 1.5 m out to 2 m, in the same
        # band, a gain under 6 m is a 4 m dribble. Inside 1.5 m
        # stays above. The angle-20 goal and the angle-16 shot
        # still shoot.
        if (not keeping and 20.0 < ball.x() <= 24.0
                and 4.0 < abs(ball.y()) <= 6.0
                and 1.5 <= nearest < 2.0
                and target.x() < ball.x() + 6.0):
            step = Vector2D(ball.x() + 4.0, ball.y() * 0.5)
            note(agent, "dribble", x=round(step.x(), 1), q=qn)
            self._dribble(agent, step, ball)
            self._arm(wm, 6, step.x())
            return
        self._commit = (wm.cycle + 3, target, arrive)
        note(agent, "pass-hold" if keeping else "pass",
             x=round(target.x(), 1), n=arrive, q=qn)
        if not keeping:
            self._arm(wm, arrive, target.x())
        Action.kick(agent, target, arrive, accept_late=2)

    def _outlet(self, agent, nearest, keep):
        """Candidate: ball into the path of the teammate furthest up the pitch."""
        if nearest < 1.6:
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

    def _job_passes(self, agent, nearest, keep):
        """Kick to the point the runner is already going to.

        A lead toward the goal at cycle 55 went to y -3.6 while #5's run
        point was y -12, and Helios took the ball at x 22.
        """
        plan = self._plan
        if not plan:
            return
        for unum, (name, point) in plan["jobs"].items():
            if name not in ("run", "link") or agent.budget.decision_remaining_ms < 25:
                continue
            tm = next((p for p in self._mates if p.uniform_number == unum), None)
            if tm is None:
                continue
            self._score_pass(agent, tm, point, nearest, keep, lead=True)
            if name != "run":
                continue
            # The full run point is where we want him. A ball to a point
            # he reaches on the way still uses the stoppable pass.
            ball = agent.wm.ball.position
            for frac in (0.4, 0.7):
                x = tm.position.x() + frac * (point.x() - tm.position.x())
                y = tm.position.y() + frac * (point.y() - tm.position.y())
                if x < ball.x() + 4.0:
                    continue
                self._score_pass(agent, tm, Vector2D(x, y), nearest, keep, lead=True)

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
        self._job_passes(agent, nearest, keep)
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
        # Drop a shot only when this touch cannot put the ball through the
        # goal and the opponent is already there. A sliding ball that one
        # kick can still turn is the shot at cycle 470.
        opp_reach = agent.wm.intercept_table.first_opponent_reach_steps
        if self._ball_vx(agent) < 0.15 and (nearest < 2.0 or opp_reach <= 3):
            found = [c for c in found
                     if c[1] != "shoot" or self._one_touch_goal(agent, c[2]) is not None]
        if not found:
            return None
        found.sort(key=lambda c: -c[0])
        return found[0]

    def _ball_vx(self, agent):
        return self._ball_vec(agent).x()

    def _ball_vec(self, agent):
        vel = agent.wm.ball.velocity
        try:
            vx = vel.x() if callable(getattr(vel, "x", None)) else vel.x
            vy = vel.y() if callable(getattr(vel, "y", None)) else vel.y
            return Vector2D(float(vx), float(vy))
        except (AttributeError, TypeError, ValueError):
            return Vector2D(0.0, 0.0)

    def _shot_aim(self, agent, ball):
        """Where a one-touch in the centre of the box is aimed.

        From x 34.2 and y -1.8 the centre was saved. Past x 36 and
        inside |y| 3, or past x 32 and inside |y| 2, the aim is a post.
        """
        half = agent.server_params.pitch_half_length
        if ((ball.x() > 36.0 and abs(ball.y()) < 3.0)
                or (ball.x() > 32.0 and abs(ball.y()) < 2.0)):
            return Vector2D(half, -4.0 if ball.y() >= 0.0 else 4.0)
        return Vector2D(half, 0.0)

    def _release_shot(self, agent, target, nearest, qn):
        """Send the shot through the goal on this touch when the kick can.

        The smart kick's first touch follows the ball's current vy. Cycle
        470 left along x 44 and ran out at y 26. The angle below is one
        this kick_rate can actually put through the posts.
        """
        ball = agent.wm.ball.position
        self._shot_at = agent.wm.cycle
        # Cycle 1238 from (44.1, -0.9) at angle 0 scored. That close
        # to goal the centre target is tried before the post.
        close = ball.x() > 44.0 and abs(ball.y()) < 2.0
        post = ((ball.x() > 36.0 and abs(ball.y()) < 3.0)
                or (ball.x() > 32.0 and abs(ball.y()) < 2.0))
        if close:
            aimed = self._one_touch_goal(agent, target)
            if aimed is None:
                aimed = self._one_touch_goal(agent, self._shot_aim(agent, ball))
        elif post:
            aimed = self._one_touch_goal(agent, self._shot_aim(agent, ball))
            # Cycle 844: from (32.2, -1.3) angle 0 reached (46.5, -1.4)
            # and the keeper had it. At most x 36, dribble instead of
            # the center target. Past x 36 the center fallback stays.
            if aimed is None and ball.x() <= 36.0:
                step = Vector2D(ball.x() + 4.0, ball.y() * 0.5)
                note(agent, "dribble", x=round(step.x(), 1), q=qn)
                self._dribble(agent, step, ball)
                self._arm(agent.wm, 6, step.x())
                return
            if aimed is None:
                aimed = self._one_touch_goal(agent, target)
        else:
            aimed = None
            # Cycle 743: from (32.4, -4.0) at angle 1 the keeper was on
            # that line. Outside the post bands, try the far post first.
            if ball.x() > 30.0 and abs(ball.y()) < 6.0:
                gk = Tools.get_opponent_goalie(agent)
                if gk is not None and abs(gk.position.y() - ball.y()) < 2.0:
                    half = agent.server_params.pitch_half_length
                    post_y = -4.0 if ball.y() >= 0.0 else 4.0
                    aimed = self._one_touch_goal(agent, Vector2D(half, post_y))
            # Cycle 859: from (38.3, -5.3) the straight shot reached
            # (48.2, -3.7) and did not score. If the far post is
            # unavailable, kick inside instead of that target.
            # Cycle 350: from (33.1, -7.7) angle 9 did not score.
            # That band stops at x 36. The goal from x 43 is untouched.
            # Cycle 596: from (34.1, 3.0) angle -5 reached (39.7, 5.5).
            # Between x 32 and x 36, |y| 2.5 is enough. The wide rule is unchanged.
            wide = ball.x() > 36.0 and abs(ball.y()) > 3.0
            mid = 32.0 < ball.x() <= 36.0 and abs(ball.y()) > 2.5
            if aimed is None and (wide or mid):
                half = agent.server_params.pitch_half_length
                post_y = -4.0 if ball.y() >= 0.0 else 4.0
                aimed = self._one_touch_goal(agent, Vector2D(half, post_y))
                if aimed is None:
                    dest = self._inside(agent, ball)
                    me = agent.wm.self
                    mate_c = self._cycles(me.position, me.velocity, dest, 0.6,
                                          body=me.body_direction, limit=16)
                    got = self._arrive(ball.dist(dest), mate_c,
                                       agent.server_params.ball_decay,
                                       agent.server_params.ball_speed_max)
                    arrive = 6 if got is None else got
                    self._commit = (agent.wm.cycle + 3, dest, arrive)
                    note(agent, "pass", x=round(dest.x(), 1), n=arrive, q=qn)
                    Action.kick(agent, dest, arrive, accept_late=2)
                    return
            # Cycle 121: from (34.0, -4.1) angle 2 reached (48.8, -3.7)
            # and the keeper caught it. In the mid band a far-post touch
            # under 10 degrees goes inside when that arrival exists.
            # Cycle 1216: the same shot from (33.6, -4.1) reached
            # (48.5, -3.3). When the arrival is missing, dribble.
            # The wide under-10 kick is unchanged.
            if (mid and aimed is not None
                    and abs((aimed - ball).th().degree()) < 10.0):
                dest = self._inside(agent, ball)
                me = agent.wm.self
                mate_c = self._cycles(me.position, me.velocity, dest, 0.6,
                                      body=me.body_direction, limit=16)
                got = self._arrive(ball.dist(dest), mate_c,
                                   agent.server_params.ball_decay,
                                   agent.server_params.ball_speed_max)
                if got is not None:
                    self._commit = (agent.wm.cycle + 3, dest, got)
                    note(agent, "pass", x=round(dest.x(), 1), n=got, q=qn)
                    Action.kick(agent, dest, got, accept_late=2)
                    return
                step = Vector2D(ball.x() + 4.0, ball.y() * 0.5)
                note(agent, "dribble", x=round(step.x(), 1), q=qn)
                self._dribble(agent, step, ball)
                self._arm(agent.wm, 6, step.x())
                return
            # Cycle 645: from (37.2, -4.1) angle 3 reached (49.2, -3.5).
            # A wide far-post touch within 10 degrees goes inside. The
            # goal from (40.7, -9.1) at angle 18 still shoots.
            if wide and aimed is not None and abs((aimed - ball).th().degree()) < 10.0:
                dest = self._inside(agent, ball)
                me = agent.wm.self
                mate_c = self._cycles(me.position, me.velocity, dest, 0.6,
                                      body=me.body_direction, limit=16)
                got = self._arrive(ball.dist(dest), mate_c,
                                   agent.server_params.ball_decay,
                                   agent.server_params.ball_speed_max)
                if got is not None:
                    self._commit = (agent.wm.cycle + 3, dest, got)
                    note(agent, "pass", x=round(dest.x(), 1), n=got, q=qn)
                    Action.kick(agent, dest, got, accept_late=2)
                    return
                # Cycle 941: from (36.8, 8.3) angle -8 the shot missed
                # and the ball reached (51.3, 26.8). Outside |y| 6,
                # dribble inward when the inside arrival does not exist.
                if abs(ball.y()) > 6.0:
                    step = Vector2D(ball.x() + 4.0, ball.y() * 0.5)
                    note(agent, "dribble", x=round(step.x(), 1), q=qn)
                    self._dribble(agent, step, ball)
                    self._arm(agent.wm, 6, step.x())
                    return
            # Cycle 689: from (39.3, -11.2) angle 24 came back at once.
            # A wide far-post touch of 20 degrees or more goes inside.
            # The goal from (40.7, -9.1) at angle 18 still shoots.
            if wide and aimed is not None and abs((aimed - ball).th().degree()) >= 20.0:
                dest = self._inside(agent, ball)
                me = agent.wm.self
                mate_c = self._cycles(me.position, me.velocity, dest, 0.6,
                                      body=me.body_direction, limit=16)
                got = self._arrive(ball.dist(dest), mate_c,
                                   agent.server_params.ball_decay,
                                   agent.server_params.ball_speed_max)
                if got is not None:
                    self._commit = (agent.wm.cycle + 3, dest, got)
                    note(agent, "pass", x=round(dest.x(), 1), n=got, q=qn)
                    Action.kick(agent, dest, got, accept_late=2)
                    return
                # Cycle 1165: from (46.9, -7.6) angle 39 reached (50.6, -4.4)
                # and did not score. Outside |y| 6, dribble inward.
                if abs(ball.y()) > 6.0:
                    step = Vector2D(ball.x() + 4.0, ball.y() * 0.5)
                    note(agent, "dribble", x=round(step.x(), 1), q=qn)
                    self._dribble(agent, step, ball)
                    self._arm(agent.wm, 6, step.x())
                    return
            if aimed is None:
                aimed = self._one_touch_goal(agent, target)
        # Cycle 659: from (31.6, -0.1) angle 0 reached (45.9, 0.2)
        # and the keeper caught it. Between x 30 and x 32, inside
        # |y| 2, a touch under 10 degrees goes inside when that
        # arrival exists. Otherwise the shot stays. The post band
        # still starts at x 32. The angle-0 goal from x 44 still shoots.
        if (aimed is not None and 30.0 < ball.x() <= 32.0
                and abs(ball.y()) < 2.0
                and abs((aimed - ball).th().degree()) < 10.0):
            dest = self._inside(agent, ball)
            me = agent.wm.self
            mate_c = self._cycles(me.position, me.velocity, dest, 0.6,
                                  body=me.body_direction, limit=16)
            got = self._arrive(ball.dist(dest), mate_c,
                               agent.server_params.ball_decay,
                               agent.server_params.ball_speed_max)
            if got is not None:
                self._commit = (agent.wm.cycle + 3, dest, got)
                note(agent, "pass", x=round(dest.x(), 1), n=got, q=qn)
                Action.kick(agent, dest, got, accept_late=2)
                return
        # Cycle 978: from (31.9, -3.5) angle 0 reached (46.9, -3.5)
        # and the keeper had it. Between x 30 and x 32, where |y| is
        # at least 2 and at most 4, the same touch goes inside when
        # that arrival exists. Inside |y| 2 stays above. Past x 32
        # the post band stays. The angle-0 goal from x 44 still shoots.
        if (aimed is not None and 30.0 < ball.x() <= 32.0
                and 2.0 <= abs(ball.y()) <= 4.0
                and abs((aimed - ball).th().degree()) < 10.0):
            dest = self._inside(agent, ball)
            me = agent.wm.self
            mate_c = self._cycles(me.position, me.velocity, dest, 0.6,
                                  body=me.body_direction, limit=16)
            got = self._arrive(ball.dist(dest), mate_c,
                               agent.server_params.ball_decay,
                               agent.server_params.ball_speed_max)
            if got is not None:
                self._commit = (agent.wm.cycle + 3, dest, got)
                note(agent, "pass", x=round(dest.x(), 1), n=got, q=qn)
                Action.kick(agent, dest, got, accept_late=2)
                return
            # Cycle 1319: from (31.5, -4.0) angle 6 reached (46.5, -2.3)
            # and the keeper had it. The stoppable arrival was missing,
            # so dribble. The kick when that arrival exists stays above.
            # Inside |y| 2 the shot stays when its arrival is missing.
            step = Vector2D(ball.x() + 4.0, ball.y() * 0.5)
            note(agent, "dribble", x=round(step.x(), 1), q=qn)
            self._dribble(agent, step, ball)
            self._arm(agent.wm, 6, step.x())
            return
        if aimed is not None:
            note(agent, "shoot", x=round(ball.x(), 1), q=qn,
                 ang=round((aimed - ball).th().degree(), 0))
            Action.kick_one_step(agent, aimed)
            return
        vel = self._ball_vec(agent)
        dx = target.x() - ball.x()
        dy = target.y() - ball.y()
        dist = math.hypot(dx, dy) or 1.0
        along = (vel.x() * dx + vel.y() * dy) / dist
        perp = math.sqrt(max(0.0, vel.r2() - along * along))
        if perp > 0.8:
            nudge = self._one_touch_nudge(agent, target)
            if nudge is not None:
                note(agent, "shoot", x=round(ball.x(), 1), q=qn,
                     ang=round((nudge - ball).th().degree(), 0))
                Action.kick_one_step(agent, nudge)
                return
        note(agent, "shoot", x=round(ball.x(), 1), q=qn)
        if nearest < 2.0:
            Action.kick_one_step(agent, target)
        else:
            Action.kick(agent, target, 1, accept_late=1)

    def _kick_rate(self, agent):
        rate = getattr(agent.wm.self, "kick_rate", 0.0)
        try:
            rate = rate() if callable(rate) else rate
            return float(rate or 0.0)
        except (TypeError, ValueError):
            return 0.0

    def _one_touch_goal(self, agent, target):
        """A point to kick at so this touch crosses the goal line in the posts."""
        rate = self._kick_rate(agent)
        if rate <= 0.0:
            return None
        wm = agent.wm
        sp = agent.server_params
        ball = wm.ball.position
        vel = self._ball_vec(agent)
        half = sp.pitch_half_length
        decay = sp.ball_decay
        post = sp.goal_width / 2.0 - 0.8
        aim = (target - ball).th().degree()
        best = None
        for deg in range(-80, 81, 5):
            got = Tools.calc_max_velocity(AngleDeg(aim + deg), rate, vel, sp)
            vx = got.x()
            if vx < 0.35:
                continue
            need = (half - ball.x()) * (1.0 - decay) / vx
            if need >= 1.0 or need <= 0.0:
                continue
            y_line = ball.y() + got.y() * need / (1.0 - decay)
            if abs(y_line) > post:
                continue
            # Cycle 1418 could only roll the ball in over about 20 cycles.
            # The angle was on target and an opponent 2 m away took it.
            cycles = math.ceil(math.log(max(1e-6, 1.0 - need)) / math.log(decay))
            if cycles > 10 or self._shot_blocked(agent, ball, got, decay, cycles):
                continue
            # Faster is harder for the keeper. Margin from the post breaks ties.
            score = vx - 0.01 * abs(y_line)
            if best is None or score > best[0]:
                best = (score, aim + deg)
        if best is None:
            return None
        return ball + Vector2D.polar2vector(12.0, best[1])

    def _shot_blocked(self, agent, ball, vel, decay, cycles):
        """An outfield opponent reaches this shot before it has gone."""
        opps = [o for o in getattr(self, "_opps", []) or []
                if not getattr(o, "is_goalie", False)]
        if not opps:
            return False
        pos = ball
        step = vel
        horizon = min(int(cycles), 6)
        for i in range(1, horizon + 1):
            pos = pos + step
            step = Vector2D(step.x() * decay, step.y() * decay)
            if self._someone_there(opps, pos, i, 1.0):
                return True
        return False

    def _one_touch_nudge(self, agent, target):
        """The reachable touch that gets furthest toward the goal."""
        rate = self._kick_rate(agent)
        if rate <= 0.0:
            return None
        sp = agent.server_params
        ball = agent.wm.ball.position
        vel = self._ball_vec(agent)
        decay = sp.ball_decay
        width = sp.pitch_half_width - 1.0
        aim = (target - ball).th().degree()
        best = None
        for deg in range(-80, 81, 5):
            got = Tools.calc_max_velocity(AngleDeg(aim + deg), rate, vel, sp)
            vx = got.x()
            if vx < 0.25:
                continue
            y_end = ball.y() + got.y() / (1.0 - decay)
            if abs(y_end) > width:
                continue
            x_end = ball.x() + vx / (1.0 - decay)
            score = x_end - 0.15 * abs(y_end)
            if best is None or score > best[0]:
                best = (score, aim + deg)
        if best is None:
            return None
        return ball + Vector2D.polar2vector(12.0, best[1])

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
            # #4 at x 21 with 10 m of space dribbled. The carry bonus stays.
            # Only a shot the real speed has already accepted gets this.
            if ball.x() > 20.0 and self._nearest_opp(wm) > 6.0:
                q += 0.35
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
        # The seven Agent2 shots left at about 2.3 m/s, not ball_speed_max.
        # Each one died on the keeper around x 49.
        got = Tools.calc_max_velocity(AngleDeg(ang), self._kick_rate(agent), self._ball_vec(agent), sp)
        speed = got.r() if got.r() > 0.4 else 0.0
        if speed <= 0.4:
            return None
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
                # A keeper already on the far post does not veto the other
                # post just because he could reach an early point on the path.
                # The check at the goal line still applies.
                far = abs(gk.position.y()) > 3.5 and abs(gk.position.y() - pos.y()) > 5.0
                if not far and self._cycles(gk.position, gk.velocity, pos, 1.45,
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
        # A pass 1.6 m backward at the centre spot is the kickoff that
        # gets tackled. Above our box the target has to be in front.
        if target.x() < ball.x() - 0.5 and ball.x() > -22.0:
            return
        # At x 25 with an opponent on us, the pass that won did not gain a metre.
        if ball.x() > 22.0 and nearest < 2.5 and target.x() < ball.x() + 3.0:
            return
        # Cycle 660: the pass from x 13 ran out to y -11. Cycle 1046:
        # from (1.3, 4.1) the same kind of pass ran out to y 22.
        if ball.x() > -5.0 and abs(target.y()) > abs(ball.y()) + 4.0 and abs(target.y()) > 8.0:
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
        # Cutting inside by 6 m was enough to keep a pass that gains 3 m.
        # Kickoffs at 360, 700, 959 and 1336 are that pass, and Helios is 7 m away.
        # Cycle 1223: from x 16.6 toward x 21.2 with the opponent 1.9 m
        # away. Past x 10 that short pass is dropped inside 2.2 m as well.
        near_cut = 1.5 if ball.x() > 10.0 else 2.2
        if progress < 6.0 and ball.x() > -18.0 and nearest > near_cut and inside < 6.0:
            return
        if progress < 4.0 and ball.x() > -18.0 and nearest > 4.0:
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
        # The Helios goal was a shot from x 32. A pass that stops at x 11
        # has almost the same value, so the 2 m pass is the one we play.
        if ball.x() < sp.pitch_half_length - 36.0 <= target.x() and abs(target.y()) < 14.0:
            v_ok += 0.14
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
        """Fastest kick the receiver can meet that is still stoppable.

        The earliest legal kick reaches the point and then coasts about
        25-40 m. Helios takes that coast. A later kick, speed at the point
        at most 1.1, dies where the teammate is.
        """
        ready = max(1, int(mate_c) - 1)
        for n in range(ready, 30):
            speed = self._launch(dist, n, decay, vmax)
            if speed is None:
                continue
            if speed * (decay ** n) <= 1.1:
                return n
        return None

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
        if nearest < 1.15:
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
            # A settled ball with 6 m of space is the kickoff: the carry bonus
            # held #4 while Helios closed from 9 m to 4 m and the ball moved 2 m.
            speed = self._ball_vec(agent)
            settled = speed.x() * speed.x() + speed.y() * speed.y() < 0.09
            open_kick = settled and nearest > 6.0 and ball.x() > -15.0
            if room_m > 3.2 and nearest > 2.0 and not open_kick:
                v_ok += 0.20
            if gained > 3.0 and nearest > 4.5 and ball.x() > -8.0 and not open_kick:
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
        if nearest > 7.0 and 0.0 < ball.x() < 18.0:
            p = 0.9 if nearest > 10.0 else 0.75
            v_ok = self._v_have(agent, ball) * 0.98
            v_bad = self._v_lose(agent, ball)
            keep(self._q(agent, p, v_ok, v_bad), "hold", None, p, v_ok, v_bad)

    def _finish_from(self, agent, origin):
        """Whether a ball played to `origin` leaves a shot the keeper cannot cover."""
        sp = agent.server_params
        half = sp.pitch_half_length
        if origin.x() < half - 18.0 or abs(origin.y()) > 14.0:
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
            if need >= cycles:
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
        finish = 0.45 if x > half - 18.0 and self._finish_from(agent, p) else 0.0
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
        pen = getattr(agent.server_params, "penalty_area_length", 16.5)
        # A pass into our box that the keeper collects is an indirect free kick.
        # Cycle 1358, target x -37.8, was just outside the old -42.5 line.
        if target.x() < -half + pen and abs(target.y()) < 20.0:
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

    def _dribble(self, agent, dest, ball):
        if ball.x() > 18.0:
            self._dribble_at = agent.wm.cycle
        Action.dribble(agent, dest)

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
        ball = wm.ball.position
        # Cycle 1167: #5 switched to cover at x 38 while the ball was
        # still going forward at x 45.9. He keeps the intercept for 6 cycles.
        # Cycle 1416: the ball was at x 33 and the interceptors left
        # because this hold waited for x 36.
        # Cycle 1185: the interceptors were on the ball at x 28.6 and
        # had left it by x 33.5. The hold now starts at x 20.
        kept = getattr(self, "_keep_intercept", None)
        if (kept is not None and wm.cycle - kept <= 6
                and ball.x() > 20.0 and self._ball_vx(agent) > 0.2
                and not wm.kickable_opponent_existance
                and wm.self.position.x() > 20.0):
            note(agent, "intercept", me=round(plan["reach"], 1), opp=plan["opp"])
            Action.intercept(agent)
            return
        # Cycle 367: #4 scored the rebound of #5's shot. A teammate
        # already near that ball goes to it as well.
        # Cycle 1338: the save was at (33.8, 0.6) and #4 ran to x 41.8.
        # The nearby player stays once the ball is still past x 28.
        # Cycle 462: #5 was 10.6 m from (37.5, 3.0) and ran to x 45.5.
        if (ball.x() > 28.0 and self._ball_vx(agent) < 0.0
                and wm.self.position.dist(ball) < 11.0
                and wm.self.position.x() > 20.0
                and not wm.kickable_opponent_existance):
            note(agent, "intercept", me=round(plan["reach"], 1), opp=plan["opp"])
            Action.intercept(agent)
            return
        if plan["intercept"] and me == plan["chaser"]:
            ratio = wm.self.stamina / agent.server_params.stamina_max
            # Chasing a ball they already have took #5 from 2600 to 1062.
            # Stop once stamina is under a quarter and the ball is in our half.
            tired = ratio < 0.25 and wm.ball.position.x() < -15.0 and plan["opp"] <= 1
            if not tired:
                if wm.ball.position.x() > 20.0 and self._ball_vx(agent) > 0.2:
                    self._keep_intercept = wm.cycle
                note(agent, "intercept", me=round(plan["reach"], 1), opp=plan["opp"])
                Action.intercept(agent)
                return
        name, point = plan["jobs"].get(me, ("cover", self._cover_point(agent)))
        # Cycle 1054 aimed a pass at x 11. The ball rolled through x 20 and
        # the runner kept going to a point behind it.
        ball = wm.ball.position
        # Cycle 1401: #5 was on the ball and ran because the plan
        # already had an interceptor. Within 4 m he takes it anyway.
        # Cycle 1404: #3 had shot and ran to x 42.5 while the ball
        # came back through (34.5, 6.6). He stays once it is past x 28.
        half = agent.server_params.pitch_half_length
        shot_at = getattr(self, "_shot_at", None)
        # Cycle 321: #5 had shot from (36.7, -6.5) and was 10.3 m from
        # (49.9, -6.1), covering, while the ball was still going forward.
        if (shot_at is not None and wm.cycle - shot_at <= 6
                and ball.x() > 36.0
                and wm.self.position.dist(ball) < 11.0
                and not wm.kickable_opponent_existance):
            note(agent, "intercept", me=round(plan["reach"], 1), opp=plan["opp"])
            Action.intercept(agent)
            return
        close = wm.self.position.dist(ball) < 4.0
        if (shot_at is not None and wm.cycle - shot_at <= 15
                and ball.x() > 28.0 and self._ball_vx(agent) < 0.0
                and not wm.kickable_opponent_existance
                and not wm.kickable_teammate_existance
                and wm.self.position.x() > -half + 4.0
                and (close or not plan["intercept"])):
            note(agent, "intercept", me=round(plan["reach"], 1), opp=plan["opp"])
            Action.intercept(agent)
            return
        # Cycle 983: #3 was 2 m from the ball at (39.4, -10.9) and
        # covered toward x 31.4. Only a cover player already this close.
        # Cycle 328: #5 was 2.8 m from (23.7, 19.2) and covered toward
        # x 15.7. The same stay starts once the ball is past x 20.
        if (name == "cover" and ball.x() > 20.0
                and wm.self.position.dist(ball) < 3.0
                and not wm.kickable_opponent_existance):
            note(agent, "intercept", me=round(plan["reach"], 1), opp=plan["opp"])
            Action.intercept(agent)
            return
        # Cycle 401: the pass was to x 6 and #5 was running to x 10,
        # two metres from the ball.
        near_pass = (name == "run" and plan.get("mode") == "attack"
                     and not wm.kickable_opponent_existance
                     and not wm.kickable_teammate_existance
                     and ball.x() > 0.0
                     and wm.self.position.dist(ball) < 6.0
                     and ball.x() < wm.self.position.x() + 2.0
                     and self._ball_vx(agent) > 0.3)
        # Cycle 530: the ball was at x 38.8 and #5 was running at x 36.
        # Past x 30 the same intercept meets a ball that has slowed.
        # Cycle 957: #5 was 8.4 m behind (24.8, -3.6) and ran to x 32.8.
        # Past x 20 the slower test is enough. Below x 20 it stays 0.8.
        need = 0.3 if ball.x() > 20.0 else 0.8
        ahead = (name == "run" and plan.get("mode") == "attack"
                 and not wm.kickable_opponent_existance
                 and not wm.kickable_teammate_existance
                 and self._ball_vx(agent) > need
                 and ball.x() > wm.self.position.x() + 2.0
                 and ball.x() > 5.0)
        # Cycle 609: the ball was at (27.5, 3.3) and this return
        # had not started, because it waited for x 30.
        loose_run = (name == "run" and plan.get("mode") != "attack"
                     and not wm.kickable_opponent_existance
                     and not wm.kickable_teammate_existance
                     and ball.x() > 24.0
                     and self._ball_vx(agent) > 0.3
                     and wm.self.position.dist(ball) < 8.0)
        # Cycle 1358: #3 was at (33.4, -5.1), already past the ball
        # at (30.7, 2.0), and he kept running toward x 38.
        past_it = (name == "run" and plan.get("mode") == "attack"
                   and not wm.kickable_opponent_existance
                   and not wm.kickable_teammate_existance
                   and ball.x() > 24.0
                   and self._ball_vx(agent) > 0.3
                   and wm.self.position.x() > ball.x()
                   and wm.self.position.dist(ball) < 8.0)
        # Cycle 255: #3 was at (24.4, -7.0), already past the ball at
        # (21.6, -0.9), and ran toward x 29.6 while it came back.
        past_back = (name == "run" and plan.get("mode") == "attack"
                     and not wm.kickable_opponent_existance
                     and not wm.kickable_teammate_existance
                     and ball.x() > 20.0
                     and self._ball_vx(agent) < 0.0
                     and wm.self.position.x() > ball.x()
                     and wm.self.position.dist(ball) < 8.0)
        # Cycle 996: #5 was 1.8 m from (36.1, -7.7) and ran toward x 44
        # once the ball's x speed dropped. A runner already this close stays.
        # Cycle 551: #3 was 3.6 m from (44.8, 1.0) and ran toward x 51.
        # Cycle 852: #4 was 2.5 m from (39.3, -2.7) and ran toward x 47.
        # The same stay applies when the move is not an attack.
        # Cycle 252: #5 was 4.8 m from (36.0, -4.9) and ran toward x 43.9.
        # Cycle 446: #4 was 3.5 m from (25.8, -8.1) and ran toward x 33.8.
        # The same stay starts once the ball is past x 20.
        # Cycle 627: #5 was 7.2 m from (26.5, -4.2) and ran toward x 34.5.
        # Cycle 1409: #5 was 4.2 m from (19.9, -7.7) and ran toward x 27.9.
        # The same stay starts once the ball is past x 15.
        slow_ball = (name == "run"
                     and not wm.kickable_opponent_existance
                     and not wm.kickable_teammate_existance
                     and ball.x() > 15.0
                     and wm.self.position.dist(ball) < 8.0)
        # Cycle 842: #4 was 3.5 m from (32.0, -4.6) and ran toward x 40
        # while the ball was still in front of him. Inside 4 m he stays,
        # even when an opponent can kick it. A player further away does not.
        close_front = (name == "run"
                       and ball.x() > 28.0
                       and ball.x() > wm.self.position.x()
                       and wm.self.position.dist(ball) < 4.0)
        # Cycle 1446: #3 was 4.3 m from (17.9, -5.1) and pressed toward
        # x 15.5. The opponent 0.7 m away took it. Inside 5 m he stays.
        press_front = (name == "press"
                       and ball.x() > 15.0
                       and ball.x() > wm.self.position.x()
                       and wm.self.position.dist(ball) < 5.0)
        # Cycle 1286: #5 was 3.1 m from (22.8, -14.7), already past it
        # in x, and pressed toward x 20.5. Inside 4 m he stays.
        press_past = (name == "press"
                      and ball.x() > 20.0
                      and wm.self.position.dist(ball) < 4.0)
        # Cycle 611: #5 was 2.0 m from (27.1, -2.1). By cycle 617 the
        # ball was at (36.7, 1.2) and the keeper had it. He stays.
        dribbled = getattr(self, "_dribble_at", None)
        dribble_stay = (dribbled is not None and wm.cycle - dribbled <= 6
                        and ball.x() > 24.0
                        and wm.self.position.dist(ball) < 11.0
                        and not wm.kickable_opponent_existance)
        # Cycle 217: #5 dribbled from (17.7, -5.7) toward x 21.6,
        # nearest 0.7, and Helios played it out. Past x 15 and within
        # 4 m he stays even if the opponent can kick it.
        close_dribble = (dribbled is not None and wm.cycle - dribbled <= 6
                         and ball.x() > 15.0
                         and wm.self.position.dist(ball) < 4.0)
        # Cycle 1292: #5 was 2.5 m from (39.0, -6.9) and screened toward
        # x 31 after intercepting. This stay also starts the 6-cycle hold.
        if slow_ball:
            self._keep_intercept = wm.cycle
        if near_pass or ahead or loose_run or past_it or past_back or slow_ball or close_front or press_front or press_past or dribble_stay or close_dribble:
            note(agent, "intercept", me=round(plan["reach"], 1), opp=plan["opp"])
            Action.intercept(agent)
            return
        if name == "press" and not wm.kickable_opponent_existance:
            mine = wm.intercept_table.self_reach_steps
            opp = wm.intercept_table.first_opponent_reach_steps
            if mine <= opp + 3:
                note(agent, "intercept")
                Action.intercept(agent)
                return
        note(agent, name, x=round(point.x(), 1))
        ratio = wm.self.stamina / agent.server_params.stamina_max
        near_ball = wm.self.position.dist(wm.ball.position) < 16.0
        urgent = (name == "run" and ratio > 0.25) or (
            name == "link" and plan.get("mode") == "attack" and ratio > 0.40
            and point.x() > wm.self.position.x() + 4.0) or (
            name == "press" and ratio > 0.40 and near_ball) or (
            name == "cover" and wm.ball.position.x() < 5.0 and ratio > 0.30) or (
            name in ("near", "far", "screen", "safety")
            and wm.ball.position.x() < -12.0 and ratio > 0.30)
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
        # The kickoff pass leaves the foot and is still inside 1.8 m.
        # Tackling it, even when the pass went sideways, is our own ball.
        commit = self._commit
        if commit is not None and wm.cycle <= commit[0]:
            return False
        # A dribble that rolls out of the kickable radius is the same case.
        if self._ball_vx(agent) > 0.3 and wm.self.position.x() < wm.ball.position.x() - 0.3:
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
        # A tackle is a kick. Inside the six-yard box the keeper is the next
        # player to play it, and that is a back-pass. Refusing the whole
        # penalty area let Helios score six shots from six.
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
        # Outside the box the four Helios free kicks were tackles with ev
        # 0.11-0.13. The legal ones were 0.18 and up. A free kick there
        # is how they score.
        floor = 0.02 if in_box else 0.16
        if p < need or ev <= floor:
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
        prev_y = getattr(self, "_run_y", None)
        best_y, best_cost = 0.0, 1.0e9
        for y in (0.0, -6.0, 6.0, -12.0, 12.0, -4.0, 4.0):
            cost = abs(y) * 0.08
            # Kickoff flipped this point from y 12 to y -4 and the runner turned in place.
            if prev_y is not None and y * prev_y > 0.0:
                cost -= 2.5
            for opp in opps:
                if opp.position.x() < ball.x() - 2.0:
                    continue
                gap = abs(opp.position.y() - y)
                if gap < 8.0:
                    cost += 3.0 if gap < 3.5 else 1.2
            if cost < best_cost:
                best_y, best_cost = y, cost
        self._run_y = best_y
        x = min(offside - 1.15, ball.x() + 18.0, sp.pitch_half_length - 2.0)
        x = max(x, ball.x() + 8.0)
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
        hold = getattr(self, "_link_hold", None)

        def point_for(side):
            y = ball.y() * 0.35 + side * 6.0
            # Passes shorter than 5 m are never searched.
            if abs(y - ball.y()) < 6.0:
                y = ball.y() + side * 6.0
            return self._clamp(sp, min(wm.offside_line_x - 1.2, ball.x() + 12.0),
                                max(-20.0, min(20.0, y)))

        # A 4 m clearance bias still flipped #4 from y 12 to y -6 every cycle.
        if hold is not None and wm.cycle <= hold[0]:
            return point_for(hold[1])
        best, best_score = None, -1.0e9
        for side in (-1.0, 1.0):
            point = point_for(side)
            clear = min((o.position.dist(point) for o in opps), default=20.0)
            lane = min((self._segment_dist(ball, point, o.position) for o in opps), default=20.0)
            clear = min(clear, lane * 2.0)
            if clear > best_score:
                best, best_score = point, clear
        if best is not None:
            self._link_y = best.y()
            self._link_hold = (wm.cycle + 10, 1.0 if best.y() >= 0.0 else -1.0)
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
        # A loose ball we clearly win, above our box, is still an attack.
        # Dropping everyone at x < 8 left the runner on the halfway line.
        loose_deep = (not have and ball.x() < 8.0
                      and not (ball.x() > -8.0 and chaser[0] + 1 < opp))
        # A pass still rolling toward their goal is an attack. Treating it
        # as lost sent the receiver from x 3 back to the cover line at
        # x 2 while the ball arrived at x 10.
        forward = (self._ball_vx(agent) > 0.2
                   and not have
                   and not wm.kickable_opponent_existance
                   and ball.x() > -8.0)
        if shot or (loose_deep and not forward):
            attacking = False
        elif forward:
            attacking = True
        else:
            we_win = have or chaser[0] <= opp
            attacking = we_win and (have or chaser[0] < opp)
            if prev is not None and abs(chaser[0] - opp) < 3.0 and ball.x() >= 8.0:
                attacking = prev["mode"] == "attack"
        # A shot we cannot reach is blocked on the line. Their carrier
        # inside our half is intercepted, or the press never starts
        # and they walk it in. A tired chase is stopped in _follow.
        if shot:
            # Goal 703: the nearest player was 3 m from the ball and was
            # sent to a mark. Only someone already next to it steps in.
            # Holding him until 2 cycles was 5 shots, all scored
            # (2026-10-21_23-04-42). 5 cycles stays.
            do_intercept = chaser[0] <= 5.0
        elif their_ball and ball.x() < 5.0:
            do_intercept = True
        else:
            do_intercept = (in_box and not have and loose) or (
                ball.x() >= -28.0 and contest)
        # Inside the box, and while the ball is still in our half, everyone
        # defends. One outlet from x -28 was a 5-0 loss: the line stood
        # at x -5 and Helios scored 7 shots. The outlet waits until x 8.
        outlet = None
        if not attacking and ball.x() >= 8.0:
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
        run_pt = self._run_point(agent)
        if ordered[-1][1] != ordered[0][1]:
            jobs[ordered[-1][1]] = ("run", run_pt)
        link = self._link_point(agent)
        if link is not None and abs(link.y() - run_pt.y()) < 8.0:
            sp = agent.server_params
            y = 12.0 if run_pt.y() <= 0.0 else -12.0
            link = self._clamp(sp, link.x(), y)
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
        if inc is not None:
            # One player on the goal line at the y the ball will cross.
            # Standing at x -46, y 0 let all eight shots of 22-07-12 pass
            # 3 to 5 m to the side. The press used to be floored at
            # -half+10, which stands upfield of a carrier already inside
            # that line. The spare body marks the cutback, not the second
            # post. The chaser is the only interceptor.
            # The line point is y -6 while he is still at y 2, and the ball
            # arrives first. Step onto the path where he can be before it.
            cover = self._shot_meet(agent, inc)
            ang = (goal - ball).th().degree()
            raw = ball + Vector2D.polar2vector(1.5, ang)
            press = self._clamp(sp, min(raw.x(), ball.x() - 1.5), raw.y())
            y_post = 6.0 if ball.y() >= 0.0 else -6.0
            near = Vector2D(-half + 1.0, y_post)
            tasks = [("cover", cover, self.ROLE_WEIGHT["cover"])]
            screen = self._cutback_mark(agent, ball, goal)
            if screen is not None:
                tasks.append(("screen", screen, self.ROLE_WEIGHT["screen"]))
            tasks.append(("press", press, self.ROLE_WEIGHT["press"]))
            tasks.append(("near", near, self.ROLE_WEIGHT["near"]))
            return tasks[:max(1, n)]
        else:
            # Eight metres goal-side of the ball, on one x. The old line was
            # sixteen metres back and never higher than -12, so two players
            # arrived on the six-yard box while another was still upfield.
            cover_x = min(ball.x() - 8.0, agent.wm.offside_line_x - 1.0)
            # Same depth. The y is on the line from the ball to the goal,
            # so a shot from outside the box already has someone on it.
            span = (-half) - ball.x()
            if abs(span) > 1.0:
                t = (cover_x - ball.x()) / span
                ray_y = ball.y() + t * (0.0 - ball.y())
            else:
                ray_y = 0.0
            cover = self._clamp(sp, cover_x, max(-12.0, min(12.0, ray_y)))
            screen = self._clamp(sp, cover_x, max(-12.0, min(12.0, ball.y())))
            wide = -12.0 if ball.y() >= 0.0 else 12.0
            near = self._clamp(sp, cover_x, wide)
        ang = (goal - ball).th().degree()
        raw = ball + Vector2D.polar2vector(2.4, ang)
        press = self._clamp(sp, min(raw.x(), ball.x() - 1.5), raw.y())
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

    def _shot_meet(self, agent, inc):
        """Where on this shot a teammate can stand before the ball does."""
        sp = agent.server_params
        ball = agent.wm.ball.position
        half = sp.pitch_half_length
        y_line = max(-6.2, min(6.2, inc[1]))
        end_x, end_y = -half + 0.6, y_line
        squad = self._squad(agent)
        deep = min(squad, key=lambda pl: (pl[2].x(), pl[1]))
        best = None
        closest = None
        for i in range(2, 9):
            t = i / 8.0
            x = ball.x() + t * (end_x - ball.x())
            y = ball.y() + t * (end_y - ball.y())
            if x > ball.x() - 1.2:
                continue
            point = self._clamp(sp, x, max(-6.2, min(6.2, y)))
            dist = math.hypot(point.x() - deep[2].x(), point.y() - deep[2].y())
            if closest is None or dist < closest[0]:
                closest = (dist, point)
            ball_c = max(1.0, float(inc[0]) * t)
            # Cycle 206 sent him 11 m to the line. He moved 2 m in 7 cycles.
            if dist > ball_c * 0.9 + 1.0:
                continue
            cyc = self._cycles(deep[2], deep[3], point, 1.1, body=deep[4], limit=14)
            late = cyc - ball_c
            if best is None or late < best[0]:
                best = (late, point)
        if best is None:
            return closest[1] if closest is not None else Vector2D(end_x, end_y)
        return best[1]

    def _cover_point(self, agent):
        tasks = self._defense_tasks(agent, 1)
        return tasks[0][1]

    def _cutback_mark(self, agent, ball, goal):
        """Two metres goal-side of the free opponent nearest the centre."""
        opps = _field(agent.wm.opponents)
        if len(opps) < 2:
            return None
        carrier = min(opps, key=lambda o: (o.position.dist(ball), o.uniform_number))
        rest = [o for o in opps if o.uniform_number != carrier.uniform_number]
        mark = min(rest, key=lambda o: (abs(o.position.y()), o.uniform_number))
        ang = (goal - mark.position).th().degree()
        point = mark.position + Vector2D.polar2vector(2.0, ang)
        if point.x() >= mark.position.x() - 0.3:
            return None
        return self._clamp(agent.server_params, point.x(), point.y())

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
            if ratio > 0.45:
                return 100.0
            if ratio > 0.28:
                return 70.0
            return 45.0
        if ratio > 0.55:
            return 70.0
        if ratio > 0.35:
            return 50.0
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

    def _release_36(self, agent, ball):
        """A stoppable kick to x 36, only when a teammate can meet it."""
        wm = agent.wm
        sp = agent.server_params
        target = Vector2D(36.0, max(-8.0, min(8.0, ball.y())))
        if target.x() < ball.x() + 4.0 or self._keeper_pass(agent, ball, target):
            return False
        dist = ball.dist(target)
        best = None
        for tm in self._mates:
            if not self._onside(tm, ball, target, wm.offside_line_x):
                continue
            mate_c = self._cycles(tm.position, tm.velocity, target, 1.0,
                                  body=tm.body_direction, limit=26)
            if best is None or mate_c < best:
                best = mate_c
        if best is None:
            return False
        arrive = self._arrive(dist, best, sp.ball_decay, sp.ball_speed_max)
        if arrive is None or self._race_margin(agent, ball, target, int(arrive)) < 1:
            return False
        self._commit = (wm.cycle + 3, target, int(arrive))
        note(agent, "pass", x=round(target.x(), 1), n=int(arrive), q=0.0)
        Action.kick(agent, target, int(arrive), accept_late=2)
        return True

    def _step_aside(self, agent, ball, dest):
        """Shift the dribble target 6 m away from the nearest opponent."""
        if not self._opps:
            return dest
        opp = min(self._opps, key=lambda o: o.position.dist(ball))
        if opp.position.y() > ball.y() + 0.4:
            side = -1.0
        elif opp.position.y() < ball.y() - 0.4:
            side = 1.0
        else:
            side = -1.0 if ball.y() > 0.0 else 1.0
        y = dest.y() + 6.0 * side
        # Cycle 825 aimed at y -10.7 from a ball at y -7.5. Past |y| 10
        # the step goes toward the centre instead.
        if abs(y) > 10.0:
            y = dest.y() - 6.0 * side
        return self._clamp(agent.server_params, dest.x(), y)

    def _to_runner(self, agent, ball):
        """The furthest onside teammate ahead of a ball we would otherwise clear."""
        wm = agent.wm
        sp = agent.server_params
        best = None
        for tm in self._mates:
            if tm.position.x() < ball.x() + 8.0:
                continue
            if tm.position.x() > wm.offside_line_x - 1.0:
                continue
            if best is None or tm.position.x() > best.position.x():
                best = tm
        if best is None:
            return None
        target = self._clamp(
            sp, min(wm.offside_line_x - 1.2, best.position.x() + 2.0), best.position.y())
        if target.x() < ball.x() + 4.0 or self._keeper_pass(agent, ball, target):
            return None
        dist = ball.dist(target)
        if dist < 5.0 or dist > 32.0:
            return None
        mate_c = self._cycles(best.position, best.velocity, target, 0.7,
                              body=best.body_direction, limit=28)
        arrive = self._arrive(dist, mate_c, sp.ball_decay, sp.ball_speed_max)
        if arrive is None:
            return None
        # Cycle 1250 dropped this kick for a lost race and played it again.
        if self._race_margin(agent, ball, target, int(arrive)) < 1:
            return None
        return target, int(arrive)

    def _inside(self, agent, ball):
        """A short target off the wing, toward the middle of the pitch."""
        sp = agent.server_params
        y = ball.y() * 0.6
        if abs(ball.y()) - abs(y) < 3.0:
            y = ball.y() - math.copysign(4.0, ball.y() or 1.0)
        return self._clamp(sp, min(sp.pitch_half_length - 2.0, ball.x() + 5.0), y)

    def _clamp(self, sp, x, y):
        x = max(-sp.pitch_half_length + 1.5, min(sp.pitch_half_length - 1.5, x))
        y = max(-sp.pitch_half_width + 1.5, min(sp.pitch_half_width - 1.5, y))
        return Vector2D(x, y)

    def _lane_taken(self, ball, target, gap=1.2):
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
