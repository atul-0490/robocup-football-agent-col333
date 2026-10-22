#!/usr/bin/env python3
"""Compact match summary from a version-6 rcg and the student traces.

    .venv/bin/python analysis/summarize.py logs/<stamp>.rcg
    .venv/bin/python analysis/summarize.py --stamp <stamp>

Writes analysis/summaries/<stamp>.json and a short .md view of it.
Coordinates in the rcg are absolute: +x is the right-hand goal.
Team-frame numbers use the agent convention, own goal at x=-52.5.
"""

import collections
import glob
import json
import math
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
LOGS = os.path.join(ROOT, "logs")
TRACE_ROOT = os.path.join(ROOT, "runlogs", "trace")
OUT = os.path.join(ROOT, "analysis", "summaries")

RE_SHOW = re.compile(r"^\(show\s+(-?\d+)\s+(.*)\)\s*$")
RE_TEAM = re.compile(r"^\(team\s+-?\d+\s+(\S+)\s+(\S+)\s+(\d+)\s+(\d+)")
RE_PLAYMODE = re.compile(r"^\(playmode\s+(-?\d+)\s+(\S+?)\)")
RE_BALL = re.compile(
    r"\(\(?b\)?\s+(-?[\d.eE+-]+)\s+(-?[\d.eE+-]+)"
    r"\s+(-?[\d.eE+-]+)\s+(-?[\d.eE+-]+)\)")
RE_PLAYER = re.compile(
    r"\(\((l|r)\s+(\d+)\)\s+(\d+)\s+(0x[0-9a-fA-F]+|\d+)\s+"
    r"(-?[\d.eE+-]+)\s+(-?[\d.eE+-]+)\s+(-?[\d.eE+-]+)\s+(-?[\d.eE+-]+)\s+"
    r"(-?[\d.eE+-]+)\s+(-?[\d.eE+-]+)")
RE_STAMINA = re.compile(r"\(s\s+(-?[\d.eE+-]+)")
RE_PARAM = re.compile(r"\((ball_decay|ball_speed_max|goal_width|pitch_half_length) (-?[\d.]+)\)")

KICK = 0x02
GOALIE = 0x08

# Restart whose suffix is the side that committed the offence.
OFFENCE = {
    "offside_l": ("l", "offside"),
    "offside_r": ("r", "offside"),
    "foul_charge_l": ("l", "foul"),
    "foul_charge_r": ("r", "foul"),
    "back_pass_l": ("l", "back_pass"),
    "back_pass_r": ("r", "back_pass"),
}
GOAL_MODE = {"goal_l": "l", "goal_r": "r"}


def _f(v, n=2):
    return round(float(v), n)


def _team_xy(side, x, y):
    if side == "l":
        return x, y
    return -x, -y


def _other(side):
    return "r" if side == "l" else "l"


def parse_rcg(path):
    """Return params, frames, names, final score, mode changes."""
    params = {"ball_decay": 0.94, "ball_speed_max": 3.0,
              "goal_width": 14.02, "pitch_half_length": 52.5}
    frames = []
    names = {"l": "?", "r": "?"}
    score = {"l": 0, "r": 0}
    modes = []
    with open(path, "rt", errors="replace") as fin:
        header = fin.readline()
        if not header.startswith("ULG"):
            raise SystemExit(f"{path}: not a text rcg ({header!r})")
        for line in fin:
            if line.startswith("(server_param"):
                for key, val in RE_PARAM.findall(line):
                    params[key] = float(val)
            elif line.startswith("(team"):
                m = RE_TEAM.match(line)
                if m:
                    names = {"l": m.group(1), "r": m.group(2)}
                    score = {"l": int(m.group(3)), "r": int(m.group(4))}
            elif line.startswith("(playmode"):
                m = RE_PLAYMODE.match(line)
                if m:
                    modes.append((int(m.group(1)), m.group(2)))
            else:
                m = RE_SHOW.match(line.rstrip("\n"))
                if not m:
                    continue
                body = m.group(2)
                bm = RE_BALL.search(body)
                if not bm:
                    continue
                players = {}
                for chunk in body.split("((")[1:]:
                    mp = RE_PLAYER.search("((" + chunk)
                    if not mp:
                        continue
                    side, unum, _typ, state, x, y, vx, vy, bd, nk = mp.groups()
                    st = int(state, 16) if str(state).startswith("0x") else int(state)
                    if st == 0:
                        continue
                    sm = RE_STAMINA.search(chunk)
                    players[(side, int(unum))] = {
                        "st": st,
                        "x": _f(x), "y": _f(y),
                        "vx": _f(vx, 3), "vy": _f(vy, 3),
                        "body": _f(bd, 1),
                        "neck": _f(nk, 1),
                        "stamina": _f(sm.group(1), 0) if sm else 0.0,
                        "goalie": bool(st & GOALIE),
                        "kick": bool(st & KICK),
                    }
                frames.append({
                    "c": int(m.group(1)),
                    "ball": [_f(bm.group(i)) for i in range(1, 5)],
                    "players": players,
                })
    return params, frames, names, score, modes


def _mode_at(modes, cycle):
    cur = "before_kick_off"
    for c, name in modes:
        if c > cycle:
            break
        cur = name
    return cur


def _mode_changes(modes):
    out = []
    prev = None
    for c, name in modes:
        if name != prev:
            out.append({"c": c, "mode": name})
            prev = name
    return out


def _simulate_goal(ball, side, decay, half, post):
    """True if the ball, left alone, crosses that side's attacking line in the posts."""
    x, y, vx, vy = ball
    attack = 1.0 if side == "l" else -1.0
    if vx * attack <= 0.15:
        return False
    for _ in range(35):
        if abs(x) >= half and (x * attack) > 0:
            break
        x += vx
        y += vy
        vx *= decay
        vy *= decay
        if abs(y) > 34.0 and abs(x) < half:
            return False
    if abs(x) < half or (x * attack) < 0:
        return False
    # Step back onto the line.
    if abs(vx) < 1e-6:
        return False
    over = (abs(x) - half) / abs(vx)
    y_line = y - vy * over
    return abs(y_line) <= post + 0.4


def _touches(frames, decay, half, post):
    """One record per kicking burst. A burst is the same player kicking on consecutive cycles."""
    touches = []
    active = None
    for fr in frames:
        kicking = [key for key, p in fr["players"].items() if p["kick"] and not p["goalie"]]
        if len(kicking) != 1:
            active = None
            continue
        key = kicking[0]
        if active == key and touches:
            touches[-1]["until"] = fr["c"]
            continue
        side, unum = key
        pl = fr["players"][key]
        ball = fr["ball"]
        dist = math.hypot(ball[0] - pl["x"], ball[1] - pl["y"])
        if dist > 3.0:
            active = None
            continue
        touches.append({
            "c": fr["c"],
            "until": fr["c"],
            "side": side,
            "unum": unum,
            "ball": ball[:],
            "speed": round(math.hypot(ball[2], ball[3]), 2),
            "at": [pl["x"], pl["y"]],
            "shot": _simulate_goal(ball, side, decay, half, post),
        })
        active = key
    return touches


def _relate(touches, changes, half):
    """Label each touch from the next touch or the next restart."""
    change_at = [(c["c"], c["mode"]) for c in changes]
    passes = []
    turnovers = []
    shots = []
    dribbles = 0
    for i, t in enumerate(touches):
        nxt = touches[i + 1] if i + 1 < len(touches) else None
        restart = None
        for c, mode in change_at:
            if c <= t["c"]:
                continue
            if mode == "play_on":
                continue
            if nxt is not None and c > nxt["c"]:
                break
            restart = (c, mode)
            break
        if t["shot"] or (restart and restart[1] in GOAL_MODE):
            scored = bool(restart and GOAL_MODE.get(restart[1]) == t["side"])
            shots.append({
                "c": t["c"], "side": t["side"], "unum": t["unum"],
                "ball": t["ball"][:2], "scored": scored,
                "restart": None if restart is None else restart[1],
            })
        if nxt is None:
            continue
        gap = nxt["c"] - t["until"]
        moved = math.hypot(nxt["ball"][0] - t["ball"][0], nxt["ball"][1] - t["ball"][1])
        if nxt["side"] == t["side"] and nxt["unum"] == t["unum"] and (gap <= 6 or moved < 4.0):
            dribbles += 1
            continue
        length = round(moved, 1)
        if nxt["side"] == t["side"] and nxt["unum"] != t["unum"] and moved >= 4.0:
            dx = nxt["ball"][0] - t["ball"][0]
            progress = round(dx if t["side"] == "l" else -dx, 1)
            passes.append({
                "c": t["c"], "side": t["side"],
                "from": t["unum"], "to": nxt["unum"],
                "length": length, "progress": progress,
                "receive_c": nxt["c"],
            })
        elif nxt["side"] != t["side"] and moved >= 2.0 and gap <= 40:
            turnovers.append({
                "c": t["c"], "side": t["side"], "unum": t["unum"],
                "to": nxt["unum"], "at_c": nxt["c"],
                "ball": t["ball"][:2], "length": length,
            })
    return passes, turnovers, shots, dribbles


def _shape(frames, modes, names):
    """Mean team-frame position of each uniform while that side last touched the ball."""
    last = None
    sums = {s: {"possess": collections.defaultdict(lambda: [0.0, 0.0, 0]),
                "defend": collections.defaultdict(lambda: [0.0, 0.0, 0])}
            for s in ("l", "r")}
    ball_bins = {s: collections.Counter() for s in ("l", "r")}
    poss_cycles = {"l": 0, "r": 0}
    mode_i = 0
    cur = "before_kick_off"
    changes = _mode_changes(modes)
    for fr in frames:
        while mode_i < len(changes) and changes[mode_i]["c"] <= fr["c"]:
            cur = changes[mode_i]["mode"]
            mode_i += 1
        if cur != "play_on":
            continue
        kickers = [k for k, p in fr["players"].items() if p["kick"] and not p["goalie"]]
        if len(kickers) == 1:
            last = kickers[0][0]
        if last is None:
            continue
        poss_cycles[last] += 1
        bx, by = _team_xy(last, fr["ball"][0], fr["ball"][1])
        ball_bins[last][int(bx // 10) * 10] += 1
        for side in ("l", "r"):
            phase = "possess" if side == last else "defend"
            for unum in range(1, 6):
                p = fr["players"].get((side, unum))
                if p is None:
                    continue
                tx, ty = _team_xy(side, p["x"], p["y"])
                acc = sums[side][phase][unum]
                acc[0] += tx
                acc[1] += ty
                acc[2] += 1
    def pack(acc):
        out = {}
        for unum, (sx, sy, n) in sorted(acc.items()):
            if n == 0:
                continue
            out[str(unum)] = [round(sx / n, 1), round(sy / n, 1), n]
        return out
    shape = {}
    for side in ("l", "r"):
        shape[names[side]] = {
            "side": side,
            "possess_cycles": poss_cycles[side],
            "when_we_have_it": pack(sums[side]["possess"]),
            "when_they_have_it": pack(sums[side]["defend"]),
            "ball_x_bins_team_frame": {str(k): ball_bins[side][k]
                                       for k in sorted(ball_bins[side])},
        }
    return shape, poss_cycles


def _samples(frames, modes, stride=80):
    changes = _mode_changes(modes)
    mode_i = 0
    cur = "before_kick_off"
    out = []
    play_seen = 0
    for fr in frames:
        while mode_i < len(changes) and changes[mode_i]["c"] <= fr["c"]:
            cur = changes[mode_i]["mode"]
            mode_i += 1
        if cur != "play_on":
            continue
        play_seen += 1
        if play_seen % stride != 1:
            continue
        row = {"c": fr["c"], "ball": fr["ball"][:2]}
        for side in ("l", "r"):
            row[side] = []
            for unum in range(1, 6):
                p = fr["players"].get((side, unum))
                if p is None:
                    continue
                tx, ty = _team_xy(side, p["x"], p["y"])
                row[side].append([unum, round(tx, 1), round(ty, 1), int(p["stamina"])])
        out.append(row)
    return out


def _events(changes, names):
    events = []
    for c in changes:
        mode = c["mode"]
        if mode in GOAL_MODE:
            events.append({"c": c["c"], "type": "goal", "side": GOAL_MODE[mode],
                           "team": names[GOAL_MODE[mode]]})
        elif mode in OFFENCE:
            side, kind = OFFENCE[mode]
            events.append({"c": c["c"], "type": kind, "by": names[side], "side": side})
        elif mode.startswith(("free_kick", "indirect_free_kick", "kick_in",
                              "corner_kick", "goal_kick")):
            events.append({"c": c["c"], "type": mode})
    return events


def _load_traces(stamp):
    root = os.path.join(TRACE_ROOT, stamp)
    by_team = {}
    if not os.path.isdir(root):
        return by_team
    for path in glob.glob(os.path.join(root, "*", "*.jsonl")):
        team = os.path.basename(os.path.dirname(path))
        rows = by_team.setdefault(team, [])
        with open(path) as fin:
            for line in fin:
                line = line.strip()
                if not line:
                    continue
                try:
                    rows.append(json.loads(line))
                except ValueError:
                    continue
    return by_team


def _trace_summary(rows):
    notes = collections.Counter()
    actions = collections.Counter()
    stacks = 0
    by_cycle = collections.defaultdict(list)
    stamina_min = {}
    cpu_max = 0.0
    left_min = None
    over_200 = 0
    over_500 = 0
    decisions = []
    for row in rows:
        by_cycle[row.get("c")].append(row)
        for n in row.get("notes") or []:
            notes[n.get("note", "?")] += 1
            if n.get("note") in ("pass", "pass-hold", "pass-drop", "shoot", "clear",
                                 "dribble", "hold", "tackle", "on-ball-error",
                                 "off-ball-error"):
                if len(decisions) < 160:
                    decisions.append({
                        "c": row.get("c"),
                        "unum": row.get("unum"),
                        "note": n.get("note"),
                        "fields": {k: v for k, v in n.items() if k != "note"},
                        "ball": row.get("ball"),
                        "pos": row.get("pos"),
                    })
        for a in row.get("actions") or []:
            actions[a.get("kind", "?")] += 1
        ms = float(row.get("ms") or 0.0)
        cpu_max = max(cpu_max, ms)
        if ms > 200:
            over_200 += 1
        if ms > 500:
            over_500 += 1
        if "left_ms" in row:
            left = float(row["left_ms"])
            left_min = left if left_min is None else min(left_min, left)
        unum = str(row.get("unum"))
        stam = row.get("stamina")
        if stam is not None:
            stamina_min[unum] = min(float(stam), stamina_min.get(unum, 1e18))
    for c, group in by_cycle.items():
        n = sum(1 for r in group if any(
            a.get("kind") == "body_intercept" for a in r.get("actions") or []))
        if n >= 2:
            stacks += 1
    return {
        "rows": len(rows),
        "cycles": len(by_cycle),
        "notes": dict(notes.most_common()),
        "actions": dict(actions.most_common()),
        "intercept_stacks": stacks,
        "stamina_min": {k: int(v) for k, v in stamina_min.items()},
        "cpu": {
            "max_ms": round(cpu_max, 1),
            "min_left_ms": None if left_min is None else round(left_min, 1),
            "decisions_over_200ms": over_200,
            "decisions_over_500ms": over_500,
        },
        "decisions": decisions,
    }


def _rates(side, touches, passes, turnovers, shots):
    ours = [t for t in touches if t["side"] == side]
    return {
        "touches": len(ours),
        "passes": sum(1 for p in passes if p["side"] == side),
        "pass_progress_mean": _mean([p["progress"] for p in passes if p["side"] == side]),
        "pass_length_mean": _mean([p["length"] for p in passes if p["side"] == side]),
        "turnovers": sum(1 for t in turnovers if t["side"] == side),
        "shots": sum(1 for s in shots if s["side"] == side),
        "goals_from_shot_path": sum(1 for s in shots if s["side"] == side and s["scored"]),
    }


def _mean(xs):
    if not xs:
        return None
    return round(sum(xs) / len(xs), 2)


def summarize(rcg_path):
    stamp = os.path.basename(rcg_path)
    if stamp.endswith(".rcg"):
        stamp = stamp[:-4]
    params, frames, names, score, modes = parse_rcg(rcg_path)
    changes = _mode_changes(modes)
    half = params["pitch_half_length"]
    post = params["goal_width"] / 2.0
    touches = _touches(frames, params["ball_decay"], half, post)
    passes, turnovers, shots, dribbles = _relate(touches, changes, half)
    shape, poss = _shape(frames, modes, names)
    traces = {}
    for team, rows in _load_traces(stamp).items():
        traces[team] = _trace_summary(rows)
    change_counts = collections.Counter(c["mode"] for c in changes)
    summary = {
        "stamp": stamp,
        "rcg": os.path.relpath(rcg_path, ROOT),
        "coords": ("rcg absolute: +x is the right-hand goal, left team attacks +x. "
                   "Shape, samples, and pass progress are in team frame: own goal at -52.5."),
        "left": names["l"],
        "right": names["r"],
        "score": {names["l"]: score["l"], names["r"]: score["r"]},
        "score_side": score,
        "cycles": frames[-1]["c"] if frames else 0,
        "params": params,
        "playmode_changes": dict(change_counts),
        "events": _events(changes, names),
        "possession_cycles": {names["l"]: poss["l"], names["r"]: poss["r"]},
        "dribble_bursts": dribbles,
        "sides": {
            names["l"]: _rates("l", touches, passes, turnovers, shots),
            names["r"]: _rates("r", touches, passes, turnovers, shots),
        },
        "passes": passes[:80],
        "turnovers": turnovers[:80],
        "shots": shots,
        "shape": shape,
        "samples_team_frame": _samples(frames, modes),
        "traces": traces,
        "mode_lines": len(modes),
    }
    os.makedirs(OUT, exist_ok=True)
    json_path = os.path.join(OUT, stamp + ".json")
    md_path = os.path.join(OUT, stamp + ".md")
    with open(json_path, "w") as fout:
        json.dump(summary, fout, indent=1)
    with open(md_path, "w") as fout:
        fout.write(_markdown(summary))
    return json_path, md_path, summary


def _markdown(s):
    lines = [
        f"# {s['left']} vs {s['right']}",
        "",
        f"Stamp `{s['stamp']}`. Score {s['score']}. Cycles {s['cycles']}.",
        "",
        s["coords"],
        "",
        "## Restarts",
        "",
    ]
    for ev in s["events"]:
        extra = " ".join(f"{k}={v}" for k, v in ev.items() if k not in ("c", "type"))
        lines.append(f"- c{ev['c']} {ev['type']} {extra}".rstrip())
    lines += ["", "## Open-play actions", ""]
    for name, rates in s["sides"].items():
        lines.append(
            f"- {name}: touches {rates['touches']}, passes {rates['passes']} "
            f"(mean length {rates['pass_length_mean']}, mean progress {rates['pass_progress_mean']}), "
            f"turnovers {rates['turnovers']}, shots {rates['shots']} "
            f"of which the path scored {rates['goals_from_shot_path']}")
    poss = s["possession_cycles"]
    lines.append(f"- possession cycles (last field touch): {poss}")
    lines += ["", "## Shape in team frame (mean x, y, samples)", ""]
    for name, sh in s["shape"].items():
        lines.append(f"### {name}")
        lines.append(f"- with the ball: `{json.dumps(sh['when_we_have_it'])}`")
        lines.append(f"- without the ball: `{json.dumps(sh['when_they_have_it'])}`")
        lines.append(f"- ball x bins: `{json.dumps(sh['ball_x_bins_team_frame'])}`")
    lines += ["", "## Traces", ""]
    if not s["traces"]:
        lines.append("No student trace for this stamp. Helios does not write one.")
    for team, tr in s["traces"].items():
        lines.append(f"### {team}")
        lines.append(f"- notes: `{json.dumps(tr['notes'])}`")
        lines.append(f"- actions: `{json.dumps(tr['actions'])}`")
        lines.append(f"- intercept stacks (2+ in one cycle): {tr['intercept_stacks']}")
        lines.append(f"- stamina min: `{json.dumps(tr['stamina_min'])}`")
        lines.append(f"- cpu: `{json.dumps(tr['cpu'])}`")
        lines.append("- decisions:")
        for d in tr["decisions"][:40]:
            lines.append(f"  - c{d['c']} #{d['unum']} {d['note']} {d['fields']} ball={d['ball']}")
        if len(tr["decisions"]) > 40:
            lines.append(f"  - … {len(tr['decisions']) - 40} more in the json")
    lines += ["", "## Samples, team frame, about every 80 open-play cycles", ""]
    for row in s["samples_team_frame"]:
        lines.append(f"- c{row['c']} ball={row['ball']} L={row['l']} R={row['r']}")
    lines.append("")
    return "\n".join(lines)


def main(argv):
    paths = []
    if len(argv) >= 2 and argv[1] == "--stamp":
        for stamp in argv[2:]:
            paths.append(os.path.join(LOGS, stamp + ".rcg"))
    elif len(argv) >= 2:
        paths = argv[1:]
    else:
        raise SystemExit("usage: summarize.py <file.rcg> | --stamp <stamp>...")
    for path in paths:
        if not os.path.isfile(path):
            raise SystemExit(f"missing {path}")
        jp, mp, summary = summarize(path)
        score = summary["score"]
        print(f"{summary['left']} {score[summary['left']]}-{score[summary['right']]} "
              f"{summary['right']}  {mp}")


if __name__ == "__main__":
    main(sys.argv)
