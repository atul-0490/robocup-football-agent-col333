#!/usr/bin/env python3
"""Rule and event counts from one version-6 rcg, keyed by TEAM NAME.

    .venv/bin/python dev/rcgstats.py logs/<stamp>.rcg [...]

Play modes carry the side that committed the offence as their suffix
(rcssserver referee.cpp): foul_charge_l = a foul by the left team,
offside_l = a left player offside, back_pass_l = left keeper caught a
left back-pass. Card and charge bits are the rcssserver PlayerState flags.
"""
import json
import re
import sys

RE_TEAM = re.compile(r"^\(team\s+-?\d+\s+(\S+)\s+(\S+)\s+(\d+)\s+(\d+)")
RE_PLAYMODE = re.compile(r"^\(playmode\s+(-?\d+)\s+(\S+?)\)")
RE_PLAYER = re.compile(r"\(\((l|r)\s+(\d+)\)\s+\d+\s+(0x[0-9a-fA-F]+|\d+)\s")
RE_CMDS = re.compile(r"\(c((?:\s+\d+)+)\)")

# rcssserver PlayerState bits
TACKLE = 0x1000
TACKLE_FAULT = 0x2000
FOUL_CHARGED = 0x20000
YELLOW = 0x40000
RED = 0x80000

OFFENCES = ("foul_charge", "offside", "back_pass", "free_kick_fault",
            "catch_fault", "illegal_defense")
RESTARTS = ("indirect_free_kick", "free_kick", "kick_in", "corner_kick",
            "goal_kick", "goalie_catch_ball", "penalty")


def parse(path):
    names = {"l": "?", "r": "?"}
    score = {"l": 0, "r": 0}
    modes = []                       # (cycle, mode)
    yellow, red, charged = set(), set(), {"l": 0, "r": 0}
    missed = {"l": 0, "r": 0}
    last_state = {}
    cmds = {}
    with open(path, errors="replace") as fh:
        for line in fh:
            if line.startswith("(team"):
                m = RE_TEAM.match(line)
                if m:
                    names["l"], names["r"] = m.group(1), m.group(2)
                    score["l"], score["r"] = int(m.group(3)), int(m.group(4))
            elif line.startswith("(playmode"):
                m = RE_PLAYMODE.match(line)
                if m:
                    modes.append((int(m.group(1)), m.group(2)))
            elif line.startswith("(show"):
                for chunk in line.split("((")[1:]:
                    mp = RE_PLAYER.match("((" + chunk)
                    if not mp:
                        continue
                    side, unum, st = mp.group(1), int(mp.group(2)), mp.group(3)
                    st = int(st, 16) if st.startswith("0x") else int(st)
                    if st == 0:
                        continue
                    key = (side, unum)
                    if st & YELLOW:
                        yellow.add(key)
                    if st & RED:
                        red.add(key)
                    prev = last_state.get(key, 0)
                    if st & FOUL_CHARGED and not prev & FOUL_CHARGED:
                        charged[side] += 1
                    if st & TACKLE_FAULT and not prev & TACKLE_FAULT:
                        missed[side] += 1
                    last_state[key] = st
                    mc = RE_CMDS.search(chunk)
                    if mc:
                        cmds[key] = [int(x) for x in mc.group(1).split()]
    return names, score, modes, yellow, red, charged, missed, cmds


def stats(path):
    names, score, modes, yellow, red, charged, missed, cmds = parse(path)
    out = {"left": names["l"], "right": names["r"],
           "score": {names["l"]: score["l"], names["r"]: score["r"]},
           "by_team": {}}
    for side in ("l", "r"):
        t = {k: 0 for k in OFFENCES}
        t.update({"restart_" + k: 0 for k in RESTARTS})
        for _c, mode in modes:
            for k in OFFENCES:
                if mode == f"{k}_{side}":
                    t[k] += 1
            for k in RESTARTS:
                if mode == f"{k}_{side}":
                    t["restart_" + k] += 1
        t["yellow"] = sum(1 for s, _u in yellow if s == side)
        t["red"] = sum(1 for s, _u in red if s == side)
        t["times_charged"] = charged[side]      # our players frozen by THEIR fouls
        t["tackle_missed"] = missed[side]
        # (c kick dash turn catch move turn_neck change_view change_focus
        #    tackle pointto attentionto say): tackle is index 8
        mine = [c for (s, u), c in cmds.items() if s == side and u > 1]
        t["tackles"] = sum(c[8] for c in mine if len(c) > 8)
        t["kicks"] = sum(c[0] for c in mine if c)
        out["by_team"][names[side]] = t
    out["modes"] = modes
    return out


if __name__ == "__main__":
    for p in sys.argv[1:]:
        s = stats(p)
        s.pop("modes")
        print(p)
        print(json.dumps(s, indent=1))
