#!/usr/bin/env python3
"""Batch match diagnostics from kept rcg logs + our traces. Dev only.

    .venv/bin/python dev/analyze.py --team CAND <stamp-or-rcg> [...]
    .venv/bin/python dev/analyze.py --team CAND --glob 'diag_v1_full_*'

Aggregates over every match given (never trust one match):
  * possession spells: how each side gains and loses the ball, where, how long
  * how every conceded goal developed (where their spell started, how ours ended)
  * our decision labels (from the trace) scored by what happened next
  * shape: our players goal-side of the ball / pressure on their holder
All positions in OUR team frame (we attack +x).
"""
import argparse
import collections
import glob
import json
import math
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(HERE)
sys.path.insert(0, os.path.join(REPO, "analysis"))
import summarize as S  # Atul's parser (read-only use)  # noqa: E402

LINK = os.path.expanduser("~/col333a3")
BASE = LINK if os.path.isdir(LINK) else REPO
KICK, CATCH, TACKLE = 0x2, 0x10, 0x1000
GOAL = 0x8
KR = 1.085


def load(stamp_or_path, team):
    rcg = stamp_or_path if stamp_or_path.endswith(".rcg") else os.path.join(BASE, "logs", stamp_or_path + ".rcg")
    stamp = os.path.basename(rcg)[:-4]
    params, frames, names, score, modes = S.parse_rcg(rcg)
    side = "l" if names["l"] == team else "r"
    sgn = 1.0 if side == "l" else -1.0
    trace = collections.defaultdict(list)
    for p in glob.glob(os.path.join(BASE, "runlogs", "trace", stamp, team, "*.jsonl")):
        for line in open(p, errors="replace"):
            try:
                r = json.loads(line)
            except ValueError:
                continue
            trace[r["c"]].append(r)
    return dict(stamp=stamp, frames=frames, names=names, score=score, modes=modes,
                side=side, sgn=sgn, trace=trace)


def touches_of(m):
    """Every cycle a player kicked, tackled or caught near the ball, merged into
    bursts. side is 'us'/'them'."""
    out = []
    last_key = None
    for fr in m["frames"]:
        bx, by = fr["ball"][0], fr["ball"][1]
        hit = []
        for (side, unum), p in fr["players"].items():
            if p["st"] & (KICK | TACKLE | CATCH) and math.hypot(p["x"] - bx, p["y"] - by) < 3.0:
                hit.append((side, unum, p))
        if not hit:
            continue
        side, unum, p = min(hit, key=lambda h: math.hypot(h[2]["x"] - bx, h[2]["y"] - by))
        who = "us" if side == m["side"] else "them"
        kind = "catch" if p["st"] & CATCH else ("tackle" if p["st"] & TACKLE else "kick")
        key = (who, unum)
        if key == last_key and out and fr["c"] - out[-1]["until"] <= 2:
            out[-1]["until"] = fr["c"]
            continue
        out.append(dict(c=fr["c"], until=fr["c"], who=who, unum=unum, kind=kind,
                        goalie=p["goalie"], x=bx * m["sgn"], y=by * m["sgn"]))
        last_key = key
    return out


def restarts(m):
    out = []
    for c, mode in m["modes"]:
        if mode in ("play_on", "before_kick_off", "time_over"):
            continue
        suf = mode[-1]
        who = None
        if suf in "lr" and mode[-2] == "_":
            who = "us" if suf == m["side"] else "them"
            base = mode[:-2]
        else:
            base = mode
        out.append((c, base, who))
    return out


def spells(m, touches):
    """Maximal runs of touches by one side, cut at restarts."""
    rs = restarts(m)
    sp = []
    cur = None
    ri = 0
    for t in touches:
        while ri < len(rs) and rs[ri][0] <= t["c"]:
            if cur is not None:
                cur["end"] = ("restart", rs[ri][1], rs[ri][2])
                cur["end_c"] = rs[ri][0]
                sp.append(cur)
                cur = None
            ri += 1
        if cur is not None and cur["who"] == t["who"]:
            cur["touches"].append(t)
            continue
        if cur is not None:
            nxt = t
            cur["end"] = ("lost", nxt["kind"], nxt["who"])
            cur["end_c"] = t["c"]
            sp.append(cur)
        cur = dict(who=t["who"], start_c=t["c"], touches=[t], start_x=t["x"], start_y=t["y"],
                   how=t["kind"])
    if cur is not None:
        cur["end"] = ("end", None, None)
        cur["end_c"] = cur["touches"][-1]["until"]
        sp.append(cur)
    return sp


def frame_at(m, c):
    for fr in m["frames"]:
        if fr["c"] == c:
            return fr
    return None


def zone(x):
    if x < -17.5:
        return "own3rd"
    if x < 17.5:
        return "mid3rd"
    return "opp3rd"


def analyse(ms, team, verbose):
    agg = collections.Counter()
    lost_how = collections.Counter()
    lost_zone = collections.Counter()
    gain_how = collections.Counter()
    gain_zone = collections.Counter()
    spell_len = {"us": [], "them": []}
    spell_prog = {"us": [], "them": []}
    goals = []
    label_out = collections.defaultdict(collections.Counter)
    goal_side = []
    press_d = []
    support_ahead = []
    our_shots = collections.Counter()
    for m in ms:
        tch = touches_of(m)
        sps = spells(m, tch)
        agg["matches"] += 1
        agg["GF"] += m["score"][m["side"]]
        agg["GA"] += m["score"]["r" if m["side"] == "l" else "l"]
        for s in sps:
            n = len(s["touches"])
            dur = s["end_c"] - s["start_c"]
            spell_len[s["who"]].append(dur)
            last = s["touches"][-1]
            spell_prog[s["who"]].append((last["x"] - s["start_x"]) * (1 if s["who"] == "us" else -1))
            agg[f"spells_{s['who']}"] += 1
            agg[f"touches_{s['who']}"] += n
            if s["who"] == "us":
                if s["end"][0] == "lost":
                    lost_how[f"{last['kind']}->{s['end'][1]}" + ("(short)" if dur <= 3 else "")] += 1
                    lost_zone[zone(last["x"])] += 1
                elif s["end"][0] == "restart":
                    lost_how[f"restart:{s['end'][1]}:{s['end'][2]}"] += 1
                gain_how[s["how"]] += 1
                gain_zone[zone(s["start_x"])] += 1
        # goals against: walk back from each goal_<them>
        for c, base, who in restarts(m):
            if base != "goal" or who != "them":
                continue
            prev = [s for s in sps if s["start_c"] < c]
            theirs = [s for s in prev if s["who"] == "them"]
            ours = [s for s in prev if s["who"] == "us"]
            last_t = theirs[-1] if theirs else None
            # start of their attack: earliest of their consecutive spells w/o our touch between
            att = None
            for s in reversed(prev):
                if s["who"] == "us":
                    break
                att = s
            our_last = ours[-1] if ours else None
            shot_t = last_t["touches"][-1] if last_t else None
            fr = frame_at(m, shot_t["c"]) if shot_t else None
            behind = None
            if fr:
                ours_pos = [(p["x"] * m["sgn"], p["y"] * m["sgn"]) for (sd, u), p in fr["players"].items()
                            if sd == m["side"] and not p["goalie"]]
                behind = sum(1 for x, y in ours_pos if x < shot_t["x"])
            goals.append(dict(stamp=m["stamp"], c=c,
                              att_start_c=att["start_c"] if att else None,
                              att_start_x=round(att["start_x"], 1) if att else None,
                              att_touches=sum(len(s["touches"]) for s in prev[len(prev) - 1::-1][:1]) if att else None,
                              cycles=(c - att["start_c"]) if att else None,
                              shot_x=round(shot_t["x"], 1) if shot_t else None,
                              shot_y=round(shot_t["y"], 1) if shot_t else None,
                              our_last_end=(our_last["end"] if our_last else None),
                              our_last_x=round(our_last["touches"][-1]["x"], 1) if our_last else None,
                              our_last_kind=our_last["touches"][-1]["kind"] if our_last else None,
                              ours_goal_side=behind))
        # shape samples every 5 cycles
        for fr in m["frames"][::5]:
            bx, by = fr["ball"][0] * m["sgn"], fr["ball"][1] * m["sgn"]
            ours = [(p["x"] * m["sgn"], p["y"] * m["sgn"]) for (sd, u), p in fr["players"].items()
                    if sd == m["side"] and not p["goalie"]]
            them = [(p["x"] * m["sgn"], p["y"] * m["sgn"]) for (sd, u), p in fr["players"].items()
                    if sd != m["side"] and not p["goalie"]]
            if not ours or not them:
                continue
            d_us = min(math.hypot(x - bx, y - by) for x, y in ours)
            d_them = min(math.hypot(x - bx, y - by) for x, y in them)
            if d_them < KR and d_us > KR:          # their ball
                goal_side.append(sum(1 for x, y in ours if x < bx))
                press_d.append(d_us)
            elif d_us < KR and d_them > KR:
                support_ahead.append(sum(1 for x, y in ours if x > bx + 2.0))
        # our labels -> outcome (next touch side within 25 cycles)
        tc = [t["c"] for t in tch]
        for c, rows in m["trace"].items():
            for r in rows:
                if not r.get("kickable"):
                    continue
                for n in r.get("notes", []):
                    lab = n.get("note")
                    if lab in ("pass", "dribble", "shoot", "clear", "hold", "pass-hold"):
                        nxt = next((t for t in tch if t["c"] > c + 1 and not (t["who"] == "us" and t["unum"] == r["unum"] and t["c"] <= c + 3)), None)
                        if nxt is None or nxt["c"] > c + 40:
                            out = "none/restart"
                        elif nxt["who"] == "us":
                            out = "kept" if nxt["unum"] != r["unum"] or lab in ("dribble", "hold") else "self"
                        else:
                            out = "lost"
                        label_out[lab][out] += 1
                        if lab == "shoot":
                            our_shots[out] += 1
    n = agg["matches"]
    print(f"== {n} matches  GF {agg['GF'] / n:.2f}  GA {agg['GA'] / n:.2f}")
    for who in ("us", "them"):
        L = spell_len[who]
        P = spell_prog[who]
        print(f"  spells {who:<4}: {agg['spells_' + who] / n:5.1f}/match  touches/spell "
              f"{agg['touches_' + who] / max(1, agg['spells_' + who]):.2f}  mean len {sum(L) / max(1, len(L)):.1f} cyc  "
              f"median {sorted(L)[len(L) // 2] if L else 0}  mean progress {sum(P) / max(1, len(P)):+.1f} m")
    print("  we GAIN the ball by:", dict(gain_how.most_common()), " in:", dict(gain_zone))
    print("  we LOSE the ball by (our last touch -> their touch):")
    for k, v in lost_how.most_common(14):
        print(f"      {v / n:5.2f}/match  {k}")
    print("  we lose it in:", {k: round(v / n, 2) for k, v in lost_zone.items()})
    print("  our decision labels -> next touch:")
    for lab, c in sorted(label_out.items(), key=lambda kv: -sum(kv[1].values())):
        tot = sum(c.values())
        print(f"      {lab:<10} {tot / n:6.1f}/match  " + "  ".join(f"{k} {100 * v / tot:.0f}%" for k, v in c.most_common()))
    if goal_side:
        h = collections.Counter(goal_side)
        print(f"  their ball: our players goal-side of ball: " + " ".join(f"{k}:{100 * h[k] / len(goal_side):.0f}%" for k in sorted(h))
              + f"   nearest of ours to ball: mean {sum(press_d) / len(press_d):.1f} m")
    if support_ahead:
        h = collections.Counter(support_ahead)
        print(f"  our ball: teammates >2 m ahead of ball: " + " ".join(f"{k}:{100 * h[k] / len(support_ahead):.0f}%" for k in sorted(h)))
    print(f"  conceded goals: {len(goals)}")
    st = collections.Counter()
    for g in goals:
        st["att_from_" + (zone(-g["att_start_x"]) if g["att_start_x"] is not None else "?")] += 1
        st["after_our_" + str(g["our_last_kind"])] += 1
    print("   ", dict(st))
    xs = [g["cycles"] for g in goals if g["cycles"] is not None]
    if xs:
        print(f"    cycles from their gain to goal: mean {sum(xs) / len(xs):.0f}, median {sorted(xs)[len(xs) // 2]}")
    gs = collections.Counter(g["ours_goal_side"] for g in goals)
    print(f"    our field players goal-side of the shooter at the shot: {dict(sorted(gs.items()))}")
    sx = [g["shot_x"] for g in goals if g["shot_x"] is not None]
    if sx:
        print(f"    shot x (our frame): mean {sum(sx) / len(sx):.1f}")
    if verbose:
        for g in goals:
            print("     ", g)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("items", nargs="*")
    ap.add_argument("--glob")
    ap.add_argument("--team", default="CAND")
    ap.add_argument("-v", action="store_true")
    a = ap.parse_args()
    items = list(a.items)
    if a.glob:
        items += [os.path.basename(p)[:-4] for p in sorted(glob.glob(os.path.join(BASE, "logs", a.glob + ".rcg")))]
    ms = [load(i, a.team) for i in items]
    analyse(ms, a.team, a.v)


if __name__ == "__main__":
    main()
