#!/usr/bin/env python3
"""Follow every ball in behind (trace note "through") and every possession
that reaches the final third. Dev only; needs kept rcg + traces.

    .venv/bin/python dev/behind.py --glob 'diag16_full_*' 'a4_v12tb_full_*' [-v]

For each ball in behind: who touched it first, where the runner received it,
the defenders around him then (goal-side, nearest, nearest chaser behind),
the runner's decisions until our spell ended, and how it ended.
All positions in our attacking frame (+x).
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

HALF = 52.5


def our_xy(m, x, y):
    return x * m["sgn"], y * m["sgn"]


def players(m, fr):
    us, them = [], []
    for (sd, u), p in fr["players"].items():
        x, y = our_xy(m, p["x"], p["y"])
        vx, vy = our_xy(m, p["vx"], p["vy"])
        rec = dict(u=u, x=x, y=y, vx=vx, vy=vy, goalie=p["goalie"], st=p.get("stamina", 0))
        (us if sd == m["side"] else them).append(rec)
    return us, them


def decisions(m, unum, c0, c1):
    """On-ball notes of player unum between cycles c0..c1."""
    out = []
    for c in range(c0, c1 + 1):
        for r in m["trace"].get(c, ()):
            if r["unum"] != unum or not r.get("kickable"):
                continue
            ns = [n for n in r.get("notes", ()) if n["note"] not in ("through",)]
            if ns:
                out.append((c, ns[-1]["note"], ns[-1]))
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--glob", nargs="+", required=True)
    ap.add_argument("--team", default="CAND")
    ap.add_argument("-v", action="store_true")
    a = ap.parse_args()
    paths = []
    for g in a.glob:
        paths += sorted(glob.glob(os.path.join(A.BASE, "logs", g + ".rcg")))
    tot = collections.Counter()
    ends = collections.Counter()
    first_dec = collections.Counter()
    all_dec = collections.Counter()
    recv = []
    f3_end = collections.Counter()
    f3_last = collections.Counter()
    f3_n = 0
    shots_x = []
    nmatch = 0
    for path in paths:
        stamp = os.path.basename(path)[:-4]
        if not os.path.isdir(os.path.join(A.BASE, "runlogs", "trace", stamp)):
            continue
        m = A.load(path, a.team)
        nmatch += 1
        fbc = {}
        for fr in m["frames"]:
            fbc.setdefault(fr["c"], fr)
        touches = A.touches_of(m)
        sps = A.spells(m, touches)
        # final-third possessions: our spells with a touch at x > 17.5
        for s in sps:
            if s["who"] != "us" or max(t["x"] for t in s["touches"]) < 17.5:
                continue
            f3_n += 1
            e = s["end"]
            f3_end[f"{e[0]}:{e[1]}:{e[2]}"] += 1
            last = s["touches"][-1]
            ds = decisions(m, last["unum"], last["c"] - 1, last["until"])
            f3_last[ds[-1][1] if ds else "?"] += 1
        # through balls
        thr = []
        for c in sorted(m["trace"]):
            for r in m["trace"][c]:
                if any(n["note"] == "through" for n in r.get("notes", ())):
                    thr.append((c, r["unum"]))
        for c, passer in thr:
            tot["played"] += 1
            nxt = next((t for t in touches if t["c"] > c + 1), None)
            if nxt is None:
                continue
            if nxt["who"] != "us":
                tot["them_first" if not nxt["goalie"] else "keeper_first"] += 1
                continue
            if nxt["unum"] == passer:
                tot["passer_again"] += 1
                continue
            tot["won"] += 1
            fr = fbc.get(nxt["c"])
            us, them = players(m, fr)
            me = next((p for p in us if p["u"] == nxt["unum"]), None)
            bx, by = our_xy(m, fr["ball"][0], fr["ball"][1])
            field = [o for o in them if not o["goalie"] and o["u"] > 0]
            gk = next((o for o in them if o["goalie"]), None)
            goal_side = sum(1 for o in field if o["x"] > bx)
            near = min(math.hypot(o["x"] - bx, o["y"] - by) for o in field)
            behind = [o for o in field if o["x"] <= bx]
            chase = min((math.hypot(o["x"] - bx, o["y"] - by) for o in behind), default=99)
            dgoal = math.hypot(HALF - bx, by)
            # spell that starts with this touch
            sp = next((s for s in sps if s["who"] == "us" and s["start_c"] <= nxt["c"] <= s["end_c"]), None)
            end = sp["end"] if sp else ("?", None, None)
            ds = decisions(m, nxt["unum"], nxt["c"], sp["end_c"] if sp else nxt["c"] + 30)
            mine = [d for d in ds]
            labs = [d[1] for d in mine]
            if labs:
                first_dec[labs[0]] += 1
            for l in labs:
                all_dec[l] += 1
            # runner's progress: max x of our touches in the spell
            maxx = max((t["x"] for t in sp["touches"]), default=bx) if sp else bx
            shot = any(l == "shoot" for l in labs) or any(
                l in ("shoot", "shoot-hold", "shoot-now") for _, l, _ in
                [d for t in (sp["touches"] if sp else []) for d in decisions(m, t["unum"], t["c"], t["until"])])
            # goal within 60 cycles?
            goal = any(c2 for c2, mode in m["modes"] if nxt["c"] <= c2 <= nxt["c"] + 60
                       and mode.startswith("goal_") and mode.endswith(m["side"]))
            ends[f"{end[0]}:{end[1]}:{end[2]}"] += 1
            stam = me["st"] if me else 0
            recv.append(dict(stamp=stamp, c=nxt["c"], x=bx, y=by, dgoal=dgoal, gs=goal_side,
                             near=near, chase=chase, gk=(gk["x"], gk["y"]) if gk else None,
                             labs=labs, maxx=maxx, end=end, shot=shot, goal=goal,
                             dur=(sp["end_c"] - nxt["c"]) if sp else 0, stam=stam))
    print(f"matches {nmatch}  balls in behind {tot['played']}  ({tot['played']/max(1,nmatch):.2f}/match)")
    print("  first touch:", dict(tot))
    if recv:
        n = len(recv)
        print(f"  won by runner {n}: shot {sum(r['shot'] for r in recv)}, goal<=60c {sum(r['goal'] for r in recv)}")
        def med(k):
            v = sorted(r[k] for r in recv)
            return v[len(v) // 2]
        print(f"  at receipt: median x {med('x'):.1f}, dist to goal {med('dgoal'):.1f}, "
              f"defenders goal-side {med('gs')}, nearest {med('near'):.1f}, nearest chaser {med('chase'):.1f}, "
              f"stamina {med('stam'):.0f}, spell len {med('dur')} cycles, max x {med('maxx'):.1f}")
        print("  goal-side counts:", collections.Counter(r["gs"] for r in recv))
        print("  first decision:", first_dec.most_common())
        print("  all runner decisions:", all_dec.most_common())
        print("  spell end:", ends.most_common())
        if a.v:
            for r in recv:
                print(f"   {r['stamp'][-8:]} c{r['c']} recv({r['x']:.1f},{r['y']:.1f}) d{r['dgoal']:.0f} gs{r['gs']} "
                      f"near{r['near']:.1f} chase{r['chase']:.1f} gk{tuple(round(v,1) for v in r['gk']) if r['gk'] else None} "
                      f"st{r['stam']:.0f} maxx{r['maxx']:.1f} dur{r['dur']} end{r['end']} shot{int(r['shot'])} goal{int(r['goal'])} "
                      f"{' '.join(r['labs'][:14])}")
    print(f"final-third possessions {f3_n} ({f3_n/max(1,nmatch):.2f}/match)")
    print("  end:", f3_end.most_common(12))
    print("  last decision of last toucher:", f3_last.most_common(12))


if __name__ == "__main__":
    main()
