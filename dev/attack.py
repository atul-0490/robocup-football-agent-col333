#!/usr/bin/env python3
"""Attack diagnostics for BOTH teams from kept rcg logs (+ our traces). Dev only.

    .venv/bin/python dev/attack.py --glob 'd10_full_*' [--team CAND]

Measured the same way for us and for the opponent:
  * shots: every kick after which the free ball would cross the goal line
    between the posts (+0.5 m), with distance, angle, speed and outcome
  * carrying: metres gained toward the opponent goal per cycle while one
    player keeps the ball (consecutive own touches), and how far carries go
  * how possessions that reach the attacking third end
For us only (needs the trace):
  * what the ball carrier does when the field ahead is OPEN (no outfield
    opponent within 8 m in a +-35 deg cone toward goal) vs closed
  * dribble decisions: target direction relative to goal, length
All positions in each team's own attacking frame (attacks +x).
"""
import argparse
import collections
import glob
import math
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import analyze as A  # noqa: E402

HALF, POST = 52.5, 7.01
DECAY = 0.94


def shot_path(x, y, vx, vy, sgn):
    """Team-frame ball state -> (crosses their goal line in posts?, y at line, cycles)."""
    for n in range(1, 60):
        x += vx
        y += vy
        vx *= DECAY
        vy *= DECAY
        if x >= HALF:
            return abs(y) <= POST + 0.5, y, n
        if abs(y) > 34.0 or math.hypot(vx, vy) < 0.05:
            return False, y, n
    return False, y, 60


def frames_by_cycle(m):
    out = {}
    for fr in m["frames"]:
        out.setdefault(fr["c"], fr)       # first show of the cycle
    return out


def team_view(m, who):
    """sgn that turns rcg coords into `who`'s attacking frame."""
    return m["sgn"] if who == "us" else -m["sgn"]


def analyse(ms, verbose):
    shots = {"us": [], "them": []}
    carry = {"us": [], "them": []}         # (metres gained, cycles) per carry
    third_end = {"us": collections.Counter(), "them": collections.Counter()}
    third_n = {"us": 0, "them": 0}
    open_lab = collections.Counter()
    closed_lab = collections.Counter()
    drib_dir = collections.Counter()
    drib_len = collections.Counter()
    poss_cycles = {"us": 0, "them": 0}
    for m in ms:
        fbc = frames_by_cycle(m)
        tch = A.touches_of(m)
        restarts = A.restarts(m)
        goals = [(c, w) for c, b, w in restarts if b == "goal"]
        # ---- shots: a kick whose next-cycle free ball goes in the posts
        for t in tch:
            if t["kind"] != "kick" or t["goalie"]:
                continue
            fr = fbc.get(t["until"] + 1)
            if fr is None:
                continue
            s = team_view(m, t["who"])
            bx, by, bvx, bvy = (v * s for v in fr["ball"])
            on, yline, n = shot_path(bx, by, bvx, bvy, s)
            if not on:
                continue
            dist = math.hypot(HALF - t["x"] * (1 if t["who"] == "us" else -1),
                              0 - t["y"] * (1 if t["who"] == "us" else -1))
            scored = any(t["c"] < c <= t["until"] + n + 6 and w == t["who"] for c, w in goals)
            shots[t["who"]].append(dict(c=t["c"], dist=round(dist, 1),
                                        speed=round(math.hypot(bvx, bvy), 2),
                                        cycles=n, yline=round(yline, 1), scored=scored))
        # ---- carries: consecutive touches by one player
        prev = None
        for t in tch:
            sx = 1 if t["who"] == "us" else -1
            if prev is not None and prev["who"] == t["who"] and prev["unum"] == t["unum"] \
                    and t["c"] - prev["until"] <= 8:
                cur["gain"] = t["x"] * sx - cur["x0"]
                cur["cyc"] = t["until"] - cur["c0"]
            else:
                if prev is not None and cur["cyc"] >= 3:
                    carry[prev["who"]].append((cur["gain"], cur["cyc"]))
                cur = dict(x0=t["x"] * sx, c0=t["c"], gain=0.0, cyc=0)
            prev = t
        # ---- possessions reaching the attacking third, and possession time
        for s in A.spells(m, tch):
            who = s["who"]
            sx = 1 if who == "us" else -1
            poss_cycles[who] += s["end_c"] - s["start_c"]
            if max(t["x"] * sx for t in s["touches"]) > 17.5:
                third_n[who] += 1
                end = s["end"]
                if end[0] == "restart" and end[1] == "goal" and end[2] == who:
                    third_end[who]["GOAL"] += 1
                elif end[0] == "restart":
                    third_end[who]["restart:" + str(end[1]) + (":" + end[2] if end[2] else "")] += 1
                elif end[0] == "lost":
                    third_end[who]["lost(" + s["touches"][-1]["kind"] + ")"] += 1
                else:
                    third_end[who][end[0]] += 1
        # ---- our decisions with open vs closed field ahead
        for c, rows in m["trace"].items():
            fr = fbc.get(c)
            if fr is None:
                continue
            s = m["sgn"]
            them = [(p["x"] * s, p["y"] * s) for (sd, u), p in fr["players"].items()
                    if sd != m["side"] and not p["goalie"]]
            for r in rows:
                if not r.get("kickable"):
                    continue
                labs = [n for n in r.get("notes", []) if n["note"] in
                        ("pass", "pass-hold", "dribble", "shoot", "clear", "hold", "leave")]
                if not labs:
                    continue
                lab = labs[-1]["note"]
                bx, by = r["ball"]
                gdir = math.atan2(-by, HALF - bx)
                blocked = False
                for ox, oy in them:
                    d = math.hypot(ox - bx, oy - by)
                    if d > 8.0:
                        continue
                    a = math.atan2(oy - by, ox - bx)
                    da = abs((a - gdir + math.pi) % (2 * math.pi) - math.pi)
                    if math.degrees(da) < 35.0:
                        blocked = True
                zone = "opp3rd" if bx > 17.5 else ("mid" if bx > -17.5 else "own3rd")
                key = (zone, lab)
                (closed_lab if blocked else open_lab)[key] += 1
                if lab == "dribble":
                    acts = [a for a in r.get("actions", []) if a.get("kind") == "body_dribble"]
                    if acts and "target_point" in acts[0]:
                        tx, ty = acts[0]["target_point"]
                        ang = math.degrees(math.atan2(ty - by, tx - bx) - gdir)
                        ang = (ang + 180) % 360 - 180
                        drib_dir[("open" if not blocked else "closed",
                                  "fwd<30" if abs(ang) < 30 else ("side<90" if abs(ang) < 90 else "back"))] += 1
                        L = math.hypot(tx - bx, ty - by)
                        drib_len["<6" if L < 6 else ("6-10" if L < 10 else ">=10")] += 1
    n = len(ms)
    print(f"== {n} matches")
    for who in ("us", "them"):
        sh = shots[who]
        sc = sum(s["scored"] for s in sh)
        print(f"  {who:<4} possession {poss_cycles[who] / n:6.0f} cyc/match   on-target shots {len(sh) / n:4.2f}/match"
              f"  goals from them {sc / n:4.2f}/match ({100 * sc / max(1, len(sh)):.0f}%)")
        if sh:
            print(f"        shot dist mean {sum(s['dist'] for s in sh) / len(sh):5.1f} m   speed mean"
                  f" {sum(s['speed'] for s in sh) / len(sh):4.2f} m/c   cycles-to-line mean"
                  f" {sum(s['cycles'] for s in sh) / len(sh):4.1f}")
            for lo, hi in ((0, 1.8), (1.8, 2.4), (2.4, 3.1)):
                b = [s for s in sh if lo <= s["speed"] < hi]
                if b:
                    print(f"          speed {lo:.1f}-{hi:.1f}: n={len(b):3d}  scored {100 * sum(s['scored'] for s in b) / len(b):3.0f}%"
                          f"  dist {sum(s['dist'] for s in b) / len(b):4.1f}")
        cr = carry[who]
        if cr:
            g = sum(c[0] for c in cr)
            cy = sum(c[1] for c in cr)
            long = sum(1 for c in cr if c[0] > 10)
            print(f"        carries {len(cr) / n:5.1f}/match  gain {g / len(cr):+5.1f} m over {cy / len(cr):4.1f} cyc"
                  f"  = {g / max(1, cy):+.2f} m/cyc   carries >10 m: {long / n:.1f}/match")
        te = third_end[who]
        print(f"        possessions reaching the attacking third: {third_n[who] / n:4.1f}/match ->"
              + "  ".join(f"{k} {v / n:.2f}" for k, v in te.most_common(6)))
    print("  OUR carrier, field ahead OPEN (no opp within 8 m in +-35 deg toward goal):")
    for z in ("own3rd", "mid", "opp3rd"):
        tot = sum(v for (zz, _l), v in open_lab.items() if zz == z)
        if tot:
            print(f"     {z:<7} {tot / n:6.1f}/match  " + "  ".join(
                f"{l} {100 * v / tot:.0f}%" for (zz, l), v in sorted(open_lab.items(), key=lambda kv: -kv[1]) if zz == z))
    print("  OUR carrier, field ahead CLOSED:")
    for z in ("own3rd", "mid", "opp3rd"):
        tot = sum(v for (zz, _l), v in closed_lab.items() if zz == z)
        if tot:
            print(f"     {z:<7} {tot / n:6.1f}/match  " + "  ".join(
                f"{l} {100 * v / tot:.0f}%" for (zz, l), v in sorted(closed_lab.items(), key=lambda kv: -kv[1]) if zz == z))
    if drib_dir:
        print("  dribble target direction vs goal:", {f"{k[0]}/{k[1]}": v for k, v in sorted(drib_dir.items())},
              " length:", dict(drib_len))
    if verbose:
        for who in ("us", "them"):
            for s in shots[who][:40]:
                print("   ", who, s)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--glob", required=True)
    ap.add_argument("--team", default="CAND")
    ap.add_argument("-v", action="store_true")
    a = ap.parse_args()
    files = sorted(glob.glob(os.path.join(A.BASE, "logs", a.glob + ".rcg")))
    ms = [A.load(os.path.basename(f)[:-4], a.team) for f in files]
    analyse(ms, a.v)


if __name__ == "__main__":
    main()
