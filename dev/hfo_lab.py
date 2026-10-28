#!/usr/bin/env python3
"""Half Field Offense (HFO) episodes for our agent on the TA's server. Dev only.

    .venv/bin/python dev/hfo_lab.py --tag hl_v27 --cand dev/snapshots/v27/agent.py \
        --opp full -n 2 --half 300 --port 7600

HFO (LARG, github.com/LARG/HFO) measures attack and defence separately: short
episodes on half a field, reset after every goal, ball out, capture by the
defence or timeout. Its rules live in a patched rcssserver and its teams are
agent2d binaries, so our team (proxy + gRPC brains) cannot join it. This
reproduces its episode rules with a trainer (the server's offline-coach
port) in an ordinary a3.py match, so our real agent plays the real `full`:

  * episodes alternate: ATTACK (we attack their half) and DEFEND (they attack ours);
  * start: ball at x 5-20 m into the attacked half, |y| <= 20 (random); the
    attacker nearest the ball on it, the other attackers within 15 m of the
    ball, the defenders between the ball and their goal, keepers in goal,
    everyone standing; stamina restored (recover);
  * end: GOAL; OUT (ball off the pitch or back over the halfway line);
    CAPTURED (a defender or the defending keeper controls the ball for 2
    cycles); STOP (any referee stoppage: foul, offside, ...); TIME (after
    EP_MAX cycles, or EP_UNTOUCHED cycles without a touch).

Each episode is a row in dev/results/<tag>.jsonl (match stamp, kind, result,
cycles, shots). `--summary <tags>` prints goal rates per kind.
"""
import argparse
import json
import math
import os
import random
import re
import socket
import subprocess
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(HERE)
RESULTS = os.path.join(HERE, "results")
sys.path.insert(0, HERE)
import batch  # noqa: E402

HALF, WIDTH, GOAL_HALF = 52.5, 34.0, 7.01
KICK_R, CATCH_R = 1.085, 1.3
EP_MAX, EP_UNTOUCHED = 200, 60
RE_BALL = re.compile(r"\(\(b\)\s+(-?[\d.e+-]+)\s+(-?[\d.e+-]+)\s+(-?[\d.e+-]+)\s+(-?[\d.e+-]+)\)")
RE_PLAYER = re.compile(r'\(\(p\s+"?([^"\s)]+)"?\s+(\d+)(\s+goalie)?\)\s+(-?[\d.e+-]+)\s+(-?[\d.e+-]+)'
                       r'\s+(-?[\d.e+-]+)\s+(-?[\d.e+-]+)')
RE_TIME = re.compile(r"^\(see_global\s+(\d+)")


def log(msg):
    sys.stderr.write(msg + "\n")
    sys.stderr.flush()


class Trainer:
    def __init__(self, port, us, them, out, stamp, rng):
        self.addr = ("127.0.0.1", port)
        self.sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        self.sock.settimeout(1.0)
        self.us, self.them, self.out, self.stamp, self.rng = us, them, out, stamp, rng
        self.side = None              # our side, "l" or "r"
        self.ep = None
        self.kind_next = "attack"
        self.mode = "before_kick_off"
        self.episodes = 0
        self.seen = 0
        self.waited = 0

    def send(self, msg):
        self.sock.sendto((msg + "\0").encode(), self.addr)

    def connect(self, tries=120):
        for k in range(tries):
            self.send("(init (version 15))")
            try:
                data, addr = self.sock.recvfrom(65536)
            except socket.timeout:
                continue
            except ConnectionRefusedError:
                time.sleep(1.0)
                continue
            log(f"trainer: after {k + 1} tries got {data[:60]!r} from {addr}")
            if b"init ok" in data or b"(init" in data:
                self.addr = addr          # the server answers from its own port
                self.send("(eye on)")
                self.send("(ear on)")
                return True
        return False

    # -------------------------------------------------- world from see_global

    def parse(self, msg):
        m = RE_TIME.match(msg)
        if not m:
            return None
        bm = RE_BALL.search(msg)
        if not bm:
            return None
        ball = tuple(float(bm.group(i)) for i in range(1, 5))
        players = []
        for pm in RE_PLAYER.finditer(msg):
            team, unum, goalie, x, y, vx, vy = pm.groups()
            players.append((team, int(unum), bool(goalie), float(x), float(y)))
        return int(m.group(1)), ball, players

    # ------------------------------------------------------------- episodes

    def att_dir(self, attacker_side):
        return 1.0 if attacker_side == "l" else -1.0

    def start(self, cycle, players):
        """Place everyone for the next episode and restart play."""
        kind = self.kind_next
        self.kind_next = "defend" if kind == "attack" else "attack"
        att_team = self.us if kind == "attack" else self.them
        def_team = self.them if kind == "attack" else self.us
        att_side = self.side if kind == "attack" else ("r" if self.side == "l" else "l")
        d = self.att_dir(att_side)
        rng = self.rng
        bx, by = rng.uniform(5.0, 20.0), rng.uniform(-20.0, 20.0)
        att = sorted(u for t, u, g, _x, _y in players if t == att_team and not g)
        dfn = sorted(u for t, u, g, _x, _y in players if t == def_team and not g)
        att_gk = [u for t, u, g, _x, _y in players if t == att_team and g]
        def_gk = [u for t, u, g, _x, _y in players if t == def_team and g]
        moves = [f"(move (ball) {bx * d:.2f} {by * d:.2f} 0 0 0)"]
        if att:
            carrier = rng.choice(att)
            for u in att:
                if u == carrier:
                    x, y = bx - 0.7, by
                else:
                    x = min(HALF - 3.0, max(1.0, bx + rng.uniform(-10.0, 15.0)))
                    y = max(-WIDTH + 2.0, min(WIDTH - 2.0, by + rng.uniform(-15.0, 15.0)))
                moves.append(f"(move (player {att_team} {u}) {x * d:.2f} {y * d:.2f} "
                             f"{0.0 if d > 0 else 180.0} 0 0)")
        for u in dfn:
            x = rng.uniform(min(bx + 4.0, HALF - 8.0), HALF - 6.0)
            y = rng.uniform(-14.0, 14.0)
            moves.append(f"(move (player {def_team} {u}) {x * d:.2f} {y * d:.2f} "
                         f"{180.0 if d > 0 else 0.0} 0 0)")
        for u in def_gk:
            moves.append(f"(move (player {def_team} {u}) {(HALF - 2.0) * d:.2f} 0 "
                         f"{180.0 if d > 0 else 0.0} 0 0)")
        for u in att_gk:
            moves.append(f"(move (player {att_team} {u}) {-(HALF - 2.0) * d:.2f} 0 "
                         f"{0.0 if d > 0 else 180.0} 0 0)")
        for m in moves:
            self.send(m)
        self.send("(recover)")
        self.send("(change_mode play_on)")
        self.ep = {"stamp": self.stamp, "kind": kind, "c0": cycle, "ball0": [round(bx, 1), round(by, 1)],
                   "att_side": att_side, "last_touch": cycle, "capt": 0, "touch_att": 0,
                   "shots": 0, "prev_ball": None, "settle": 3}

    def finish(self, cycle, result):
        ep = self.ep
        self.ep = None
        if ep is None:
            return
        row = {"stamp": ep["stamp"], "kind": ep["kind"], "result": result,
               "cycles": cycle - ep["c0"], "ball0": ep["ball0"], "shots": ep["shots"],
               "att_touches": ep["touch_att"]}
        with open(self.out, "a") as fh:
            fh.write(json.dumps(row) + "\n")
        self.episodes += 1

    def step(self, cycle, ball, players):
        if self.side is None:
            for t, u, g, x, y in players:
                if t == self.us and g:
                    self.side = "l" if x < 0 else "r"
            if self.side is None:
                return
        ep = self.ep
        if ep is None:
            self.start(cycle, players)
            return
        if ep["settle"] > 0:              # the moves land over the next cycle or two
            ep["settle"] -= 1
            ep["c0"] = cycle
            ep["last_touch"] = cycle
            return
        d = self.att_dir(ep["att_side"])
        bx, by, bvx, bvy = ball[0] * d, ball[1] * d, ball[2] * d, ball[3] * d
        att_team = self.us if ep["kind"] == "attack" else self.them
        if bx > HALF and abs(by) < GOAL_HALF + 0.1:
            return self.finish(cycle, "GOAL")
        if abs(ball[0]) > HALF or abs(ball[1]) > WIDTH or bx < -0.5:
            return self.finish(cycle, "OUT")
        att_ctl = def_ctl = False
        for t, u, g, x, y in players:
            dist = math.hypot(x - ball[0], y - ball[1])
            if t == att_team and dist < KICK_R:
                att_ctl = True
            elif t != att_team and dist < (CATCH_R if g else KICK_R):
                def_ctl = True
        if att_ctl or def_ctl:
            ep["last_touch"] = cycle
        if att_ctl and not def_ctl:
            ep["touch_att"] += 1
        ep["capt"] = ep["capt"] + 1 if (def_ctl and not att_ctl) else 0
        if ep["capt"] >= 2:
            return self.finish(cycle, "CAPTURED")
        # a shot: a fast ball heading for the goal mouth
        if bvx > 1.2 and bx > HALF - 30.0:
            t = (HALF - bx) / bvx
            if abs(by + bvy * t) < GOAL_HALF + 1.0 and ep.get("shot_c", -9) < cycle - 5:
                ep["shots"] += 1
                ep["shot_c"] = cycle
        if cycle - ep["c0"] > EP_MAX or cycle - ep["last_touch"] > EP_UNTOUCHED:
            return self.finish(cycle, "TIME")

    def hear(self, msg):
        m = re.match(r"^\(hear\s+(?:(\d+)\s+referee|referee\s+(\d+))\s+(\S+)\)", msg)
        if not m:
            return
        mode = m.group(3)
        cycle = int(m.group(1) or m.group(2))
        self.mode = mode
        if mode == "play_on":
            return
        if self.ep is not None and self.ep["settle"] <= 0:
            if mode.startswith("goal_"):
                self.finish(cycle, "GOAL")
            else:
                self.finish(cycle, "STOP:" + re.sub(r"_[lr]$", "", mode))

    def loop(self, alive):
        idle = 0
        while alive():
            try:
                data, _ = self.sock.recvfrom(65536)
            except socket.timeout:
                idle += 1
                if idle > 60:
                    return
                continue
            idle = 0
            msg = data.decode(errors="replace").rstrip("\0")
            if msg.startswith("(see_global"):
                parsed = self.parse(msg)
                if parsed:
                    cyc, ball, players = parsed
                    self.seen += 1
                    if self.seen in (1, 50) or self.seen % 2000 == 0:
                        log(f"trainer: see_global #{self.seen} cycle {cyc} mode {self.mode} "
                            f"players {len(players)} episodes {self.episodes}")
                    if self.mode in ("before_kick_off", "time_over", "half_time"):
                        if self.ep is not None:
                            self.finish(cyc, "STOP:" + self.mode)
                        if (self.mode != "time_over" and len(players) >= 10
                                and self.seen - self.waited > 30):
                            # nobody kicked off: start the episodes ourselves
                            self.waited = self.seen
                            self.mode = "play_on"
                            self.step(cyc, ball, players)
                    else:
                        self.step(cyc, ball, players)
            elif msg.startswith("(hear"):
                self.hear(msg)
            elif msg.startswith("(think"):
                self.send("(done)")


def run_match(a, i, base, cand, opp):
    stamp = f"{a.tag}_{i:03d}_{random.randrange(16 ** 4):04x}"
    names = ("CAND", "OPP")
    argv = [os.path.join(base, ".venv", "bin", "python"), os.path.join(base, "a3.py"),
            "match", names[0], names[1], "-p", str(a.port), "--stamp", stamp,
            "-t", str(a.half), "--no-trace", "-o", "server::text_logging=false",
            # the offline coach (trainer) needs coach mode; keep the referee on
            "-o", "server::coach=true", "-o", "server::coach_w_referee=true"]
    if cand is not None:
        argv += ["--left", cand]
    argv += ["--right", opp]
    out_txt = os.path.join(base, "runlogs", stamp + "_a3.txt")
    fh = open(out_txt, "wb")
    proc = subprocess.Popen(argv, cwd=base, stdout=fh, stderr=subprocess.STDOUT, start_new_session=True)
    time.sleep(3.0)
    tr = Trainer(a.port + 1, "CAND", "OPP", os.path.join(RESULTS, a.tag + ".jsonl"), stamp,
                 random.Random(i * 7919 + 13))
    if not tr.connect():
        print(f"{stamp}: trainer could not connect", flush=True)
    else:
        tr.loop(lambda: proc.poll() is None)
    try:
        proc.wait(timeout=60)
    except subprocess.TimeoutExpired:
        os.killpg(proc.pid, 15)
    fh.close()
    batch.kill_orphans(a.port)
    text = open(out_txt, errors="replace").read()
    res = batch.RE_RESULT.search(text)
    print(f"{stamp}: {tr.episodes} episodes; a3: {res.group(0) if res else text[-200:]!r}", flush=True)
    if not a.keep:
        batch.cleanup(base, stamp)


def summary(tags):
    for tag in tags:
        rows = [json.loads(l) for l in open(os.path.join(RESULTS, tag + ".jsonl")) if l.strip()]
        for kind in ("attack", "defend"):
            g = [r for r in rows if r["kind"] == kind]
            if not g:
                continue
            n = len(g)
            goals = sum(r["result"] == "GOAL" for r in g)
            p = goals / n
            se = math.sqrt(p * (1 - p) / n) if n > 1 else float("nan")
            res = {}
            for r in g:
                k = r["result"].split(":")[0]
                res[k] = res.get(k, 0) + 1
            shots = sum(r["shots"] for r in g) / n
            cyc = sum(r["cycles"] for r in g) / n
            print(f"{tag:<16} {kind:<6} n={n:<4} goal {100 * p:5.1f}% ± {100 * se:4.1f}  shots/ep {shots:.2f}  "
                  f"cycles {cyc:5.1f}  " + "  ".join(f"{k} {100 * v / n:.0f}%" for k, v in sorted(res.items())))


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--tag")
    ap.add_argument("--cand", default="dev/snapshots/v27/agent.py")
    ap.add_argument("--opp", default="full")
    ap.add_argument("-n", type=int, default=1, help="matches (each holds many episodes)")
    ap.add_argument("--half", type=int, default=300, help="half length in seconds (10 cycles each)")
    ap.add_argument("--port", type=int, default=7600)
    ap.add_argument("--keep", action="store_true")
    ap.add_argument("--summary", nargs="*")
    a = ap.parse_args()
    if a.summary:
        summary(a.summary)
        return
    base = batch.root()
    cand = batch.spec_arg(a.cand, base)
    opp = batch.spec_arg(a.opp, base)
    for i in range(a.n):
        run_match(a, i, base, cand, opp)
    summary([a.tag])


if __name__ == "__main__":
    random.seed()
    main()
