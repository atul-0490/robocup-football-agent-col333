# Plan-2 prototype (throwaway spike, 2026-10-25): zonal roles + attack-the-ball presser (class Plan3D). Dev only.
# Throwaway spike of plan2.md (scratchpad only, never submitted).
# Purpose: test the plan's football bets in real matches, not to be good code.
import math
from itertools import permutations

from pyrusgeom.geom_2d import Vector2D
from src.student.interface import StarterAgent, Action, Tools, note

GX = 52.5
POST = 7.01
KR = 1.085
DECAY = 0.94
OUR_GOAL = (-52.5, 0.0)

CUM = []
_v = _s = 0.0
for _ in range(60):
    _v = _v * 0.4 + 0.6
    _s += _v
    CUM.append(_s)


def dash_cycles(d):
    if d <= 0:
        return 0
    for i, s in enumerate(CUM):
        if s >= d:
            return i + 1
    return len(CUM) + int(math.ceil(d - CUM[-1]))


def norm(a):
    while a > 180.0:
        a -= 360.0
    while a < -180.0:
        a += 360.0
    return a


class P:
    __slots__ = ("u", "x", "y", "vx", "vy", "body", "gk")

    def __init__(self, u, x, y, vx, vy, body, gk):
        self.u, self.x, self.y, self.vx, self.vy, self.body, self.gk = u, x, y, vx, vy, body, gk


def reach(p, tx, ty, radius=KR):
    dx, dy = tx - p.x, ty - p.y
    d = math.hypot(dx, dy) - radius
    if d <= 0:
        return 0
    ang = abs(norm(math.degrees(math.atan2(dy, dx)) - p.body))
    sp = math.hypot(p.vx, p.vy)
    turns = 0
    while ang > 12.0 and turns < 4:
        ang -= 180.0 / (1.0 + 5.0 * sp)
        sp *= 0.4
        turns += 1
    return turns + dash_cycles(d)


def snap(agent):
    wm = agent.wm
    me = wm.self
    mates = [P(me.uniform_number, me.position.x(), me.position.y(), me.velocity.x(),
               me.velocity.y(), me.body_direction, False)]
    for t in wm.teammates:
        if t.uniform_number <= 0 or t.is_goalie:
            continue
        mates.append(P(t.uniform_number, t.position.x(), t.position.y(), t.velocity.x(),
                       t.velocity.y(), t.body_direction, False))
    mates.sort(key=lambda p: p.u)
    opps = [P(o.uniform_number, o.position.x(), o.position.y(), o.velocity.x(), o.velocity.y(),
              o.body_direction, bool(o.is_goalie)) for o in wm.opponents if o.uniform_number > 0]
    b, bv = wm.ball.position, wm.ball.velocity
    return mates, opps, (b.x(), b.y(), bv.x(), bv.y())


def ball_pts(ball, n=40):
    x, y, vx, vy = ball
    pts = []
    for _ in range(n + 1):
        pts.append((x, y))
        x += vx
        y += vy
        vx *= DECAY
        vy *= DECAY
    return pts


def in_their_box(x, y):
    return x > 36.0 and abs(y) < 20.16


def itime(p, pts):
    for t, (x, y) in enumerate(pts):
        if reach(p, x, y, KR) <= t:
            return t
    return 99


def phase(mates, opps, ball):
    bx, by = ball[0], ball[1]
    for m in mates:
        if math.hypot(m.x - bx, m.y - by) <= KR - 0.05:
            return "ours", m.u, 0, 99, (bx, by)
    for o in opps:
        if math.hypot(o.x - bx, o.y - by) <= KR - 0.05:
            return "theirs", None, 99, 0, (bx, by)
    pts = ball_pts(ball)
    tm = min((itime(m, pts), m.u) for m in mates)
    t_them = min(itime(o, pts) for o in opps)
    t_us, u_us = tm
    rp = pts[min(t_them, len(pts) - 1)] if t_them < 99 else pts[-1]
    if t_us + 2 <= t_them:
        return "ours_loose", u_us, t_us, t_them, pts[min(t_us, len(pts) - 1)]
    if t_them + 2 <= t_us:
        return "theirs_loose", u_us, t_us, t_them, rp
    return "contested", u_us, t_us, t_them, pts[min(t_us, len(pts) - 1)]


def xT(x, y):
    d = math.hypot(GX - x, y)
    return min(0.65, 0.65 * math.exp(-(d - 10.0) / 9.0))


def xT_opp(x, y):
    d = math.hypot(x - OUR_GOAL[0], y)
    return min(0.65, 0.65 * math.exp(-(d - 10.0) / 9.0))


BASE = 0.08


def V_ours(x, y):
    return BASE + 0.12 * (x + 52.5) / 105.0 + xT(x, y)


def V_lost(x, y):
    return -(BASE + xT_opp(x, y))


def assign(players, targets, weights):
    """Exact assignment by permutations; players sorted by unum -> deterministic."""
    best, best_cost = None, 1e18
    n = len(targets)
    for perm in permutations(range(len(players)), n):
        c = 0.0
        for j, i in enumerate(perm):
            tx, ty = targets[j]
            c += weights[j] * reach(players[i], tx, ty, 0.5)
        if c < best_cost - 1e-9:
            best, best_cost = perm, c
    return {players[i].u: j for j, i in enumerate(best)} if best else {}


def unit(ax, ay, bx, by):
    dx, dy = bx - ax, by - ay
    d = math.hypot(dx, dy)
    if d < 1e-6:
        return 0.0, 0.0, 0.0
    return dx / d, dy / d, d


class Plan2(StarterAgent):
    DEF_VARIANT = "zonal"
    USE_THROUGH = True
    PLAN2_DEF = True
    PLAN2_ATT = True
    SHOOT_DIST = 17.5

    # ---------------- on the ball ----------------
    def on_ball(self, agent):
        try:
            if not self.PLAN2_ATT:
                return StarterAgent.on_ball(self, agent)
            self._on_ball(agent)
        except Exception as e:
            note(agent, "EXC", where="on_ball", err=repr(e)[:120])
            Action.clear(agent)

    def _shot(self, bx, by, ty, opps):
        ux, uy, d = unit(bx, by, GX, ty)
        v = 2.9
        best_margin = -99
        x, y, t = bx, by, 0
        while x < GX and t < 40:
            x += ux * v
            y += uy * v
            v *= DECAY
            t += 1
            for o in opps:
                if o.gk:
                    need = reach(o, x, y, 1.2) + 1
                    best_margin = max(best_margin, t - need)
                elif t >= 1 and reach(o, x, y, KR) <= t:
                    return 0.05
        if best_margin < 0:
            return 0.95
        if best_margin < 2:
            return 0.85
        if best_margin < 4:
            return 0.3
        return 0.05

    def _pass(self, bx, by, tx, ty, mate, opps, lead=False):
        ux, uy, d = unit(bx, by, tx, ty)
        if d < 3.0:
            return None
        t_mate = reach(mate, tx, ty, 0.8)
        v0 = min(2.9, 0.06 * d + (0.8 if lead else 1.2))
        if v0 / (1 - DECAY) <= d + 0.5:
            return None
        n = int(math.ceil(math.log(1 - d * (1 - DECAY) / v0) / math.log(DECAY)))
        if lead and t_mate > n + 1:
            return None
        x, y, v = bx, by, v0
        t_opp = 99
        for t in range(1, max(n, t_mate) + 4):
            x += ux * v
            y += uy * v
            v *= DECAY
            for o in opps:
                r = 1.2 if (o.gk and in_their_box(x, y)) else KR
                if reach(o, x, y, r) <= t:
                    t_opp = t
                    break
            if t_opp < 99:
                break
        margin = t_opp - max(n, t_mate)
        if margin >= 3:
            p = 0.95
        elif margin >= 1:
            p = 0.8
        elif margin >= 0:
            p = 0.5
        else:
            p = 0.1
        return p, n, x, y

    def _on_ball(self, agent):
        wm = agent.wm
        mates, opps, ball = snap(agent)
        me = next(m for m in mates if m.u == wm.self.uniform_number)
        bx, by = ball[0], ball[1]
        near = min((math.hypot(o.x - bx, o.y - by) for o in opps if not o.gk), default=99)
        offside = max(wm.offside_line_x, bx, 0.0)
        last_line = max((o.x for o in opps if not o.gk), default=0.0)
        options = []
        # shoot
        if math.hypot(GX - bx, by) <= self.SHOOT_DIST:
            gk = next((o for o in opps if o.gk), None)
            for ty in (-6.3, -4.5, 4.5, 6.3):
                p = self._shot(bx, by, ty, opps)
                options.append((p - (1 - p) * BASE, "shoot", ty))
        # passes
        for m in mates:
            if m.u == me.u:
                continue
            if m.x > offside + 0.3:
                continue  # offside now
            ang_goal = math.degrees(math.atan2(-m.y, GX - m.x))
            targets = [(m.x, m.y)]
            if self.USE_THROUGH:
                for r in (5.0, 10.0, 15.0, 20.0):
                    for da in (-30.0, 0.0, 30.0):
                        a = math.radians(ang_goal + da)
                        targets.append((m.x + r * math.cos(a), m.y + r * math.sin(a)))
            for tx, ty in targets:
                if abs(tx) > 51.0 or abs(ty) > 32.0:
                    continue
                if tx < -36.0 and abs(ty) < 20.0:
                    continue
                lead = (tx, ty) != (m.x, m.y)
                res = self._pass(bx, by, tx, ty, m, opps, lead)
                if res is None:
                    continue
                p, n, lx, ly = res
                val = V_ours(tx, ty) + (0.05 if tx > last_line + 1.0 else 0.0)
                q = p * val + (1 - p) * V_lost(lx, ly)
                kind = "through" if lead else "pass"
                options.append((q, kind, (tx, ty, n)))
        # dribble / carry (Action.dribble always dashes at 100: not when tired)
        base = math.degrees(math.atan2(-by, GX - bx))
        for da in ((0.0, -25.0, 25.0, -50.0, 50.0, -80.0, 80.0) if wm.self.stamina > 2800 else ()):
            a = math.radians(base + da)
            tx, ty = bx + 6.0 * math.cos(a), by + 6.0 * math.sin(a)
            if abs(tx) > 51.0 or abs(ty) > 32.0:
                continue
            t_me = 8
            safe = min((reach(o, tx, ty, KR) for o in opps), default=99) - t_me
            p = 0.9 if safe >= 2 else (0.6 if safe >= 0 else 0.2)
            q = p * V_ours(tx, ty) + (1 - p) * V_lost(bx, by)
            options.append((q, "dribble", (tx, ty)))
        # hold
        hold_p = 0.9 if near > 4.0 else (0.6 if near > 2.0 else 0.3)
        options.append((hold_p * V_ours(bx, by) * 0.97 + (1 - hold_p) * V_lost(bx, by), "hold", None))
        # clear: probably lost, but far from our goal
        options.append((0.35 * BASE + 0.65 * V_lost(min(bx + 35.0, 40.0), by * 0.5), "clear", None))
        options.sort(key=lambda o: -o[0])
        q, kind, arg = options[0]
        if kind == "shoot":
            tgt = Vector2D(GX, arg)
            note(agent, "shoot", p=round(q, 2))
            if near > 3.0:
                Action.kick(agent, tgt, 1)
            else:
                Action.kick_one_step(agent, tgt)
        elif kind in ("pass", "through"):
            tx, ty, n = arg
            note(agent, kind, q=round(q, 2))
            Action.kick(agent, Vector2D(tx, ty), n, accept_late=4)
        elif kind == "dribble":
            note(agent, "dribble", q=round(q, 2))
            Action.dribble(agent, Vector2D(arg[0], arg[1]))
        elif kind == "clear":
            note(agent, "clear")
            Action.clear(agent)
        else:
            note(agent, "hold")
            Action.hold(agent)
        Action.clear(agent)

    # ---------------- off the ball ----------------
    def off_ball(self, agent):
        try:
            self._off_ball(agent)
        except Exception as e:
            note(agent, "EXC", where="off_ball", err=repr(e)[:120])
            Action.go_to_point(agent, Tools.home_position(agent))

    def _off_ball(self, agent):
        wm = agent.wm
        mates, opps, ball = snap(agent)
        ph, inter, t_us, t_them, rp = phase(mates, opps, ball)
        u = wm.self.uniform_number
        stamina = wm.self.stamina
        if ph in ("ours_loose", "contested") and inter == u:
            if wm.self.stamina < 2700:
                note(agent, "intercept_tired")
                Action.go_to_point(agent, Vector2D(rp[0], rp[1]), max_dash_power=self._cap(wm, 100.0))
                return
            note(agent, "intercept")
            Action.intercept(agent)
            return
        if ph in ("ours", "ours_loose") and self.PLAN2_ATT:
            self._attack_roles(agent, mates, opps, ball, ph, inter)
            return
        if ph in ("theirs", "theirs_loose", "contested") and self.PLAN2_DEF:
            self._defend_roles(agent, mates, opps, ball, ph, inter, rp)
            return
        StarterAgent.off_ball(self, agent)

    def _attack_roles(self, agent, mates, opps, ball, ph, inter):
        wm = agent.wm
        u = wm.self.uniform_number
        bx, by = ball[0], ball[1]
        carrier_u = inter
        others = [m for m in mates if m.u != carrier_u]
        offside = max(wm.offside_line_x, bx, 0.0)
        # runner: on the shoulder of the last line, in the most open lane
        rx = min(offside - 0.7, 44.0)
        best = None
        for ry in (-20.0, -12.0, -5.0, 5.0, 12.0, 20.0):
            space = min((math.hypot(o.x - rx, o.y - ry) for o in opps if not o.gk), default=30.0)
            s = space - 0.08 * abs(ry - by * 0.4)
            if best is None or s > best[0]:
                best = (s, ry)
        runner_t = (rx, best[1])
        # support: 12 m from the ball, forward angles, open lane
        sbest = None
        base = math.degrees(math.atan2(-by, GX - bx))
        for da in (-60.0, -35.0, 35.0, 60.0, -90.0, 90.0):
            a = math.radians(base + da)
            sx, sy = bx + 12.0 * math.cos(a), by + 12.0 * math.sin(a)
            if abs(sx) > 50.0 or abs(sy) > 31.0 or sx > offside - 0.5:
                continue
            lane = min((self._seg_dist(bx, by, sx, sy, o.x, o.y) for o in opps), default=20.0)
            s = min(lane, 6.0) + 0.05 * (sx - bx)
            if sbest is None or s > sbest[0]:
                sbest = (s, (sx, sy))
        support_t = sbest[1] if sbest else (bx - 8.0, by)
        anchor_t = (max(-40.0, min(bx - 20.0, 5.0)), by * 0.3)
        roles = [runner_t, support_t, anchor_t]
        names = ["runner", "support", "anchor"]
        asg = assign(others, roles, [1.0, 1.0, 1.2])
        j = asg.get(u)
        if j is None:
            Action.go_to_point(agent, Tools.home_position(agent))
            return
        tx, ty = roles[j]
        note(agent, names[j])
        power = 100.0 if (names[j] == "runner" or wm.self.stamina > 4500) else 60.0
        power = self._cap(wm, power)
        Action.go_to_point(agent, Vector2D(tx, ty), max_dash_power=power)

    @staticmethod
    def _cap(wm, power):
        st = wm.self.stamina
        if st >= 3500:
            return power
        if st <= 2600:
            return min(power, 30.0)
        return min(power, 30.0 + (st - 2600.0) / 900.0 * 70.0)

    @staticmethod
    def _seg_dist(ax, ay, bx, by, px, py):
        dx, dy = bx - ax, by - ay
        L2 = dx * dx + dy * dy
        if L2 < 1e-9:
            return math.hypot(px - ax, py - ay)
        t = max(0.0, min(1.0, ((px - ax) * dx + (py - ay) * dy) / L2))
        return math.hypot(px - (ax + t * dx), py - (ay + t * dy))

    def _defend_roles(self, agent, mates, opps, ball, ph, inter, rp):
        wm = agent.wm
        u = wm.self.uniform_number
        bx, by = (ball[0], ball[1]) if ph == "theirs" else rp
        gx, gy = OUR_GOAL
        if bx < -33.0 and abs(by) > 9.0:
            pux, puy, _ = unit(bx, by, gx, 7.0 if by > 0 else -7.0)
        else:
            pux, puy, _ = unit(bx, by, gx, gy)
        ux, uy, dBG = unit(bx, by, gx, gy)
        presser_t = (bx + pux * 1.5, by + puy * 1.5)
        cover_t = (bx + ux * min(8.0, dBG * 0.4), by + uy * min(8.0, dBG * 0.4))
        if abs(by) > 12.0 and bx < -15.0:
            guard_t = (-41.0, 2.0 if by > 0 else -2.0)
        else:
            k = max(9.0, min(18.0, dBG - 10.0))
            guard_t = (gx - ux * k, gy - uy * k)
        # most dangerous other opponent: closest to our goal, not the ball holder
        cands = [o for o in opps if not o.gk and math.hypot(o.x - bx, o.y - by) > 3.0]
        if cands:
            o = min(cands, key=lambda o: math.hypot(o.x - gx, o.y - gy))
            mx, my, _ = unit(o.x, o.y, gx, gy)
            marker_t = (o.x + mx * 2.0, o.y + my * 2.0)
        else:
            marker_t = (gx + 15.0, 0.0)
        if self.DEF_VARIANT == "D":
            bvx, bvy = ball[2], ball[3]
            nx, ny = ball[0] + bvx * 2.0, ball[1] + bvy * 2.0     # where the ball will be in ~2 cycles
            presser_t = (nx + ux * 0.6, ny + uy * 0.6)
            cover_t = (bx + ux * min(5.0, dBG * 0.3), by + uy * min(5.0, dBG * 0.3))
            if abs(by) > 12.0 and bx < -15.0:
                guard_t = (-39.0, 9.0 if by > 0 else -9.0)
        if self.DEF_VARIANT == "B" and abs(by) > 12.0 and bx < -15.0:
            guard_t = (-39.0, 9.0 if by > 0 else -9.0)
        pool = [m for m in mates if not (ph == "contested" and m.u == inter)]
        roles, names, w = [presser_t, cover_t, guard_t, marker_t], ["press", "cover", "guard", "mark"], [1.6, 1.0, 1.1, 1.0]
        if self.DEF_VARIANT == "C" and bx < -20.0:
            # mark every runner near our box from the ball side (cut the pass lane), sweep the rest
            danger = sorted((o for o in opps if not o.gk and math.hypot(o.x - bx, o.y - by) > 2.5
                             and math.hypot(o.x - gx, o.y - gy) < 30.0),
                            key=lambda o: math.hypot(o.x - gx, o.y - gy))[:3]
            tgts = []
            for o in danger:
                lx, ly, ld = unit(o.x, o.y, bx, by)          # toward the ball
                mx, my, _ = unit(o.x, o.y, gx, gy)           # toward our goal
                k = min(1.5, ld * 0.3)
                tgts.append((o.x + lx * k + mx * 0.7, o.y + ly * k + my * 0.7))
            while len(tgts) < 3:
                tgts.append((-42.0, 0.0) if not tgts else (-45.0, 6.0 if by < 0 else -6.0))
            roles = [presser_t] + tgts
            names = ["press", "mark", "mark2", "mark3"]
            w = [1.6, 1.2, 1.1, 1.0]
        if self.DEF_VARIANT == "A" and bx < -15.0:
            danger = sorted((o for o in opps if not o.gk and math.hypot(o.x - bx, o.y - by) > 3.0
                             and math.hypot(o.x - gx, o.y - gy) < 35.0),
                            key=lambda o: math.hypot(o.x - gx, o.y - gy))
            marks = []
            for o in danger[:2]:
                mx, my, _ = unit(o.x, o.y, gx, gy)
                marks.append((o.x + mx * 1.5, o.y + my * 1.5))
            while len(marks) < 2:
                marks.append((gx + 12.0, 6.0 if len(marks) else -6.0))
            sweep_t = (bx + (-41.0 - bx) * 0.45, by + (0.0 - by) * 0.45)
            roles, names, w = [presser_t, marks[0], marks[1], sweep_t], ["press", "mark", "mark2", "sweep"], [1.6, 1.2, 1.1, 1.0]
        if len(pool) < 4:
            roles, names, w = roles[1:], names[1:], w[1:]
        asg = assign(pool, roles, w)
        j = asg.get(u)
        if j is None:
            Action.go_to_point(agent, Tools.home_position(agent))
            return
        name = names[j]
        thr = 0.75 if self.DEF_VARIANT == "D" else 0.9
        if (name == "press" and wm.kickable_opponent_existance
                and wm.self.tackle_probability >= thr):
            me = wm.self
            away = math.degrees(math.atan2(by - gy, bx - gx))
            note(agent, "tackle")
            Action.tackle(agent, norm(away - me.body_direction), False)
            return
        tx, ty = roles[j]
        note(agent, name)
        power = 100.0 if name in ("press", "cover") or wm.self.stamina > 5000 else 70.0
        power = self._cap(wm, power)
        Action.go_to_point(agent, Vector2D(tx, ty), max_dash_power=power)


class Plan2Full(Plan2):
    pass


class Plan2NoThrough(Plan2):
    USE_THROUGH = False


class Plan2DefOnly(Plan2):
    PLAN2_ATT = False


class Plan2AttOnly(Plan2):
    PLAN2_DEF = False


class Plan3A(Plan2):
    DEF_VARIANT = "A"


class Plan3B(Plan2):
    DEF_VARIANT = "B"


class Plan3Z(Plan2):
    DEF_VARIANT = "zonal"


class Plan3C(Plan2):
    DEF_VARIANT = "C"


class Plan3D(Plan2):
    DEF_VARIANT = "D"
