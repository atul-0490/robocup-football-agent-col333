#!/usr/bin/env python3
"""What happens after every restart (kick-off, kick-in, corner, free kick,
goal kick, keeper restart), from rcg replays. Dev only.

    .venv/bin/python dev/restarts.py --team CAND logs/r1_ctl_full_*.rcg
    .venv/bin/python dev/restarts.py --team CAND --by-arm logs/r1_*_full_*.rcg

For every restart: who takes it (us / them), its type and zone, then in
play: who controls the ball first after the taker (pass completed or
lost), how long the taking side keeps it, and whether a goal follows
within 100 / 200 cycles of play. Coordinates are in our frame (our goal at
x = -52.5). "Control" = a field player or keeper within kickable distance
of the ball, or a kick / tackle / catch flag.
"""
import argparse
import collections
import glob
import json
import math
import os
import re
import sys

RE_SHOW = re.compile(r"^\(show\s+(-?\d+)\s+(.*)\)\s*$")
RE_TEAM = re.compile(r"^\(team\s+-?\d+\s+(\S+)\s+(\S+)\s+(\d+)\s+(\d+)")
RE_PLAYMODE = re.compile(r"^\(playmode\s+(-?\d+)\s+(\S+?)\)")
RE_BALL = re.compile(
    r"\(\(?b\)?\s+(-?[\d.eE+-]+)\s+(-?[\d.eE+-]+)"
    r"\s+(-?[\d.eE+-]+)\s+(-?[\d.eE+-]+)\)")
RE_PLAYER = re.compile(
    r"\(\((l|r)\s+(\d+)\)\s+(\d+)\s+(0x[0-9a-fA-F]+|\d+)\s+"
    r"(-?[\d.eE+-]+)\s+(-?[\d.eE+-]+)\s+(-?[\d.eE+-]+)\s+(-?[\d.eE+-]+)")

KICK, GOALIE, CATCH, TACKLE = 0x2, 0x8, 0x10, 0x1000
KICK_R = 1.085
CATCH_R = 1.3

# mode family by prefix; the suffix is the side that takes the restart
FAMILY = [("kick_off_", "kickoff"), ("kick_in_", "kickin"), ("corner_kick_", "corner"),
          ("goal_kick_", "goalkick"), ("indirect_free_kick_", "ifk"),
          ("free_kick_", "freekick"), ("goalie_catch_ball_", "catch")]
# offence modes: suffix = the side that committed it
OFFENCE = ("foul_charge_", "foul_push_", "offside_", "back_pass_", "free_kick_fault_",
           "catch_fault_", "illegal_defense_")


def parse(path):
    """-> names, list of frames (in file order) with the mode they were shown in."""
    names = {"l": "?", "r": "?"}
    mode = "before_kick_off"
    frames = []
    modes = []
    with open(path, "rt", errors="replace") as fin:
        if not fin.readline().startswith("ULG"):
            return None, None, None
        for line in fin:
            if line.startswith("(playmode"):
                m = RE_PLAYMODE.match(line)
                if m:
                    mode = m.group(2)
                    modes.append((int(m.group(1)), mode, len(frames)))
                continue
            if line.startswith("(team"):
                m = RE_TEAM.match(line)
                if m:
                    names = {"l": m.group(1), "r": m.group(2)}
                continue
            if not line.startswith("(show"):
                continue
            m = RE_SHOW.match(line.rstrip("\n"))
            if not m:
                continue
            body = m.group(2)
            bm = RE_BALL.search(body)
            if not bm:
                continue
            pl = {}
            for mp in RE_PLAYER.finditer(body):
                side, unum, _t, st, x, y, vx, vy = mp.groups()
                st = int(st, 16) if st.startswith("0x") else int(st)
                if st == 0:
                    continue
                pl[(side, int(unum))] = (float(x), float(y), st, float(vx), float(vy))
            frames.append((int(m.group(1)), mode,
                           tuple(float(bm.group(i)) for i in range(1, 5)), pl))
    return names, frames, modes


def family(mode):
    for pre, fam in FAMILY:
        if mode.startswith(pre):
            return fam, mode[len(pre):]
    return None, None


def next_ball(mode):
    """The side a stoppage favours: the scorer, or the side whose restart it is."""
    if mode.startswith("goal_"):
        return mode[-1]
    if any(mode.startswith(p) for p in OFFENCE):
        return "r" if mode.endswith("_l") else "l"
    return family(mode)[1]


def controller(fr, last):
    """(side, unum) in control of the ball in this frame, or None."""
    _c, _m, ball, pl = fr
    bx, by = ball[0], ball[1]
    best = None
    for key, (x, y, st, _vx, _vy) in pl.items():
        if st & (KICK | TACKLE | CATCH):
            return key
        d = math.hypot(x - bx, y - by)
        r = CATCH_R if st & GOALIE else KICK_R
        if d < r and (best is None or d < best[0]):
            best = (d, key)
    return best[1] if best else None


def analyse(path, team):
    names, frames, modes = parse(path)
    if not frames:
        return None
    if team not in names.values():
        return None
    us = "l" if names["l"] == team else "r"
    flip = 1.0 if us == "l" else -1.0
    out = []
    # index frames by position; find each switch into play_on after a restart
    n = len(frames)
    i = 0
    prev_mode = None
    restart_mode, origin = None, None
    events = []                       # (frame index, kind) goals
    for k, fr in enumerate(frames):
        if fr[1].startswith("goal_") and (k == 0 or frames[k - 1][1] != fr[1]):
            events.append((k, "goal", fr[1][-1]))
    goal_frames = [(k, s) for k, _kind, s in events]
    while i < n:
        c, mode, ball, pl = frames[i]
        if mode != "play_on":
            fam, side = family(mode)
            if fam is not None:
                if fam == "catch":
                    origin = "catch"
                restart_mode = (fam, side)
            elif any(mode.startswith(p) for p in OFFENCE):
                origin = mode.rsplit("_", 1)[0]
            prev_mode = mode
            i += 1
            continue
        if prev_mode is not None and prev_mode != "play_on" and restart_mode is not None:
            fam, side = restart_mode
            if fam == "freekick" and origin == "catch":
                fam = "keeper"
            ev = follow(frames, i, side, us, flip, goal_frames)
            ev.update({"type": fam, "taker": "us" if side == us else "them",
                       "origin": origin or "", "c": c})
            out.append(ev)
            restart_mode, origin = None, None
        prev_mode = mode
        i += 1
    return {"file": os.path.basename(path), "us": us, "events": out,
            "names": names}


def follow(frames, i0, taker, us, flip, goal_frames):
    """Outcome of the restart whose play starts at frame i0."""
    c0, _m, ball, pl = frames[i0]
    # the taker kicked in the last set-play frame(s): the kick flag, else the
    # taking side's player nearest the ball there
    taker_unum = None
    k0 = i0 - 1
    if k0 >= 0:
        _c, _mm, b0, p0 = frames[k0]
        ball = b0
        best = None
        for (side, unum), (x, y, st, _vx, _vy) in p0.items():
            if side != taker:
                continue
            d = math.hypot(x - b0[0], y - b0[1])
            if st & KICK:
                d = -1.0
            if best is None or d < best[0]:
                best = (d, unum)
        if best is not None:
            taker_unum = best[1]
    bx, by = ball[0] * flip, ball[1] * flip
    first_other = None
    lost_at = None
    play_cycles = 0
    last_c = c0
    stop = None
    for k in range(i0, len(frames)):
        c, mode, b, ppl = frames[k]
        if mode != "play_on":
            stop = (k, mode, play_cycles)
            break
        if c != last_c:
            play_cycles += c - last_c
            last_c = c
        if play_cycles > 3000:
            break
        if lost_at is not None:
            continue
        ctl = controller(frames[k], None)
        if ctl is None:
            continue
        if first_other is None and ctl != (taker, taker_unum):
            first_other = (ctl[0], ctl[1], play_cycles,
                           frames[k][2][0] * flip, frames[k][2][1] * flip)
        if ctl[0] != taker and lost_at is None:
            lost_at = (play_cycles, frames[k][2][0] * flip, frames[k][2][1] * flip)
    # goals after the restart, within 100/200 cycles of game time
    goal = None
    for k, side in goal_frames:
        if k < i0:
            continue
        cg = frames[k][0]
        if cg - c0 <= 200:
            goal = ("us" if side == us else "them", cg - c0)
        break
    end = None
    if stop is not None and lost_at is None:
        end = stop[1]
    if lost_at is not None:
        keep = lost_at[0]
    elif stop is not None:
        # play stopped first: kept if the restart (or the goal) is the taker's
        keep = 999 if next_ball(stop[1]) == taker else stop[2]
    else:
        keep = 999
    res = {
        "x": round(bx, 1), "y": round(by, 1),
        "next": None if first_other is None else
        ("same" if first_other[0] == taker else "other"),
        "next_t": None if first_other is None else first_other[2],
        "next_x": None if first_other is None else round(first_other[3], 1),
        "keep": keep,
        "lost_x": None if lost_at is None else round(lost_at[1], 1),
        "lost_y": None if lost_at is None else round(lost_at[2], 1),
        "end": end,
        "goal": goal,
        "end_goal": None if stop is None or not stop[1].startswith("goal_") else
        ("us" if stop[1][-1] == us else "them"),
        "end_t": None if stop is None else stop[2],
    }
    return res


def zone(x):
    if x < -17.5:
        return "own3"
    if x < 17.5:
        return "mid"
    return "opp3"


def report(rows, title):
    print(f"\n=== {title}: {len({r['file'] for r in rows})} matches, {len(rows)} restarts")
    groups = collections.defaultdict(list)
    for r in rows:
        groups[(r["taker"], r["type"], zone(r["x"]))].append(r)
    nm = len({r['file'] for r in rows}) or 1
    print(f"{'taker':<5} {'type':<9} {'zone':<5} {'n':>4} {'/m':>5}  {'2nd touch ours%':>15} "
          f"{'kept>=20c%':>10} {'GF<=100':>7} {'GA<=100':>7} {'GF<=200':>7} {'GA<=200':>7}")
    tot = collections.Counter()
    for key in sorted(groups):
        g = groups[key]
        taker = key[0]
        nn = len(g)
        # second touch = first control by anyone other than the taker
        ours2 = sum(1 for r in g if r["next"] is not None and
                    ((r["next"] == "same") == (taker == "us")))
        known = sum(1 for r in g if r["next"] is not None)
        kept = sum(1 for r in g if r["keep"] >= 20)
        gf1 = sum(1 for r in g if r["goal"] and r["goal"][0] == "us" and r["goal"][1] <= 100)
        ga1 = sum(1 for r in g if r["goal"] and r["goal"][0] == "them" and r["goal"][1] <= 100)
        gf2 = sum(1 for r in g if r["goal"] and r["goal"][0] == "us")
        ga2 = sum(1 for r in g if r["goal"] and r["goal"][0] == "them")
        tot["gf1"] += gf1
        tot["ga1"] += ga1
        tot["gf2"] += gf2
        tot["ga2"] += ga2
        print(f"{taker:<5} {key[1]:<9} {key[2]:<5} {nn:>4} {nn / nm:>5.2f}  "
              f"{(100.0 * ours2 / known if known else 0):>14.0f}% "
              f"{100.0 * kept / nn:>9.0f}% {gf1:>7} {ga1:>7} {gf2:>7} {ga2:>7}")
    print(f"goals within 200 cycles of a restart: GF {tot['gf2']} ({tot['gf2'] / nm:.2f}/m), "
          f"GA {tot['ga2']} ({tot['ga2'] / nm:.2f}/m)")


def main():
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("files", nargs="+")
    ap.add_argument("--team", default="CAND")
    ap.add_argument("--by-arm", action="store_true",
                    help="group files by the tag prefix of their stamp")
    ap.add_argument("--json", help="write all rows to this file")
    ap.add_argument("--brief", action="store_true", help="one line per arm only")
    a = ap.parse_args()
    files = []
    for f in a.files:
        files.extend(sorted(glob.glob(f)) or [f])
    by = collections.defaultdict(list)
    allrows = []
    for f in files:
        try:
            res = analyse(f, a.team)
        except Exception as exc:  # one bad replay must not stop the report
            print(f"skip {f}: {type(exc).__name__} {exc}", file=sys.stderr)
            continue
        if res is None:
            continue
        arm = re.sub(r"_\d{3}_[0-9a-f]{4}\.rcg$", "", os.path.basename(f)) if a.by_arm else "all"
        for ev in res["events"]:
            ev["file"] = res["file"]
            ev["arm"] = arm
            by[arm].append(ev)
            allrows.append(ev)
    for arm in sorted(by):
        if a.brief:
            arm_line(by[arm], arm)
            continue
        report(by[arm], arm)
        sequences(by[arm])
    if a.json:
        with open(a.json, "w") as fh:
            json.dump(allrows, fh)



def sequences(rows):
    """Each restart starts a play sequence that runs to the next stoppage;
    every goal ends exactly one sequence. -> table of sequences by start."""
    groups = collections.defaultdict(list)
    for r in rows:
        groups[(r["taker"], r["type"])].append(r)
    nm = len({r['file'] for r in rows}) or 1
    print(f"\n--- sequences by restart ({nm} matches): goal = the goal that ended this sequence")
    print(f"{'taker':<5} {'type':<9} {'n/m':>5} {'recv%':>6} {'GA/seq':>7} {'GA/m':>6} "
          f"{'GA<=150c':>8} {'GF/seq':>7} {'GF/m':>6}")
    for key in sorted(groups):
        g = groups[key]
        n = len(g)
        recv = [r for r in g if r["next"] is not None]
        ok = sum(1 for r in recv if r["next"] == "same")
        ga = [r for r in g if r.get("end_goal") == "them"]
        gf = [r for r in g if r.get("end_goal") == "us"]
        ga150 = sum(1 for r in ga if r["end_t"] <= 150)
        print(f"{key[0]:<5} {key[1]:<9} {n / nm:>5.2f} {100.0 * ok / max(1, len(recv)):>5.0f}% "
              f"{len(ga) / n:>7.2f} {len(ga) / nm:>6.2f} {ga150:>8} {len(gf) / n:>7.2f} {len(gf) / nm:>6.2f}")


def arm_line(rows, arm):
    """One line per arm: restart-phase numbers that the v26 switches target."""
    files = {r["file"] for r in rows}
    nm = len(files) or 1

    def seqs(taker, types):
        return [r for r in rows if r["taker"] == taker and r["type"] in types]
    ko = seqs("them", ("kickoff",))
    sp = seqs("them", ("kickin", "freekick", "corner", "goalkick"))
    our = seqs("us", ("kickin", "freekick", "corner", "goalkick"))
    ourko = seqs("us", ("kickoff",))

    def ga(g):
        return sum(1 for r in g if r.get("end_goal") == "them")

    def gf(g):
        return sum(1 for r in g if r.get("end_goal") == "us")

    def rate(k, g):
        return f"{k / len(g):.2f}" if g else "  - "
    kept30 = sum(1 for r in our if r["keep"] >= 30)

    def direct(g):
        # their goal with no control of ours between the restart and the goal
        return sum(1 for r in g if r.get("end_goal") == "them" and r["lost_x"] is None)
    print(f"{arm:<22} m={nm:<3} their-KO GA/seq {rate(ga(ko), ko)} ({ga(ko)}/{len(ko)}, direct {direct(ko)})  "
          f"their-SP GA/seq {rate(ga(sp), sp)} ({ga(sp)}/{len(sp)}, direct {direct(sp)})  "
          f"our-SP kept30 {rate(kept30, our)} GA/seq {rate(ga(our), our)} GF/seq {rate(gf(our), our)} ({len(our)})  "
          f"our-KO GF/seq {rate(gf(ourko), ourko)} GA/seq {rate(ga(ourko), ourko)} ({len(ourko)})")


if __name__ == "__main__":
    main()
