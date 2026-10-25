#!/usr/bin/env python3
"""Learn the opponent's defensive shape from kept replays. Dev only.

    .venv/bin/python dev/formation.py --glob 's15_stamnd_full_*' 's17_*_full_*' [--out table.py]

For every frame inside one of OUR possession spells (so the opponent is
defending; --phase attack: one of THEIR spells), take the ball and the opponent's 4 field players in the
opponent's own frame (it attacks +x), bin by ball position (GX x GY cells)
and average each uniform number's position per cell. Prints a Python
literal: {(ix, iy): ((x2, y2), (x3, y3), (x4, y4), (x5, y5)), ...} and the
per-cell sample counts. Used to build FORM_DEF in the agent (our own table
learned by watching matches, not anyone's code).
"""
import argparse
import collections
import glob
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import analyze as A  # noqa: E402

HALF, WIDTH = 52.5, 34.0
GX, GY = 15, 8


def cell(bx, by):
    ix = int((bx + HALF) / (2 * HALF) * GX)
    iy = int((by + WIDTH) / (2 * WIDTH) * GY)
    return max(0, min(GX - 1, ix)), max(0, min(GY - 1, iy))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--glob", nargs="+", required=True)
    ap.add_argument("--team", default="CAND")
    ap.add_argument("--out")
    ap.add_argument("--phase", choices=("defend", "attack"), default="defend",
                    help="defend: frames of OUR spells; attack: frames of THEIR spells")
    a = ap.parse_args()
    paths = []
    for g in a.glob:
        paths += sorted(glob.glob(os.path.join(A.BASE, "logs", g + ".rcg")))
    acc = collections.defaultdict(lambda: [[0.0, 0.0, 0] for _ in range(4)])
    nmatch = nframe = 0
    for p in paths:
        try:
            m = A.load(p, a.team)
        except Exception as exc:  # a truncated replay: skip it
            print("skip", p, exc, file=sys.stderr)
            continue
        nmatch += 1
        opp = "r" if m["side"] == "l" else "l"
        osg = 1.0 if opp == "l" else -1.0          # opponent frame: it attacks +x
        fbc = {}
        for fr in m["frames"]:
            fbc.setdefault(fr["c"], fr)
        for s in A.spells(m, A.touches_of(m)):
            if s["who"] != ("us" if a.phase == "defend" else "them"):
                continue
            for c in range(s["start_c"], s["end_c"]):
                fr = fbc.get(c)
                if fr is None:
                    continue
                bx, by = fr["ball"][0] * osg, fr["ball"][1] * osg
                k = cell(bx, by)
                for (sd, u), pl in fr["players"].items():
                    if sd != opp or pl["goalie"] or not 2 <= u <= 5:
                        continue
                    slot = acc[k][u - 2]
                    slot[0] += pl["x"] * osg
                    slot[1] += pl["y"] * osg
                    slot[2] += 1
                nframe += 1
    table, counts = {}, {}
    for k, slots in acc.items():
        if min(sl[2] for sl in slots) < 20:
            continue
        table[k] = tuple((round(sl[0] / sl[2], 1), round(sl[1] / sl[2], 1)) for sl in slots)
        counts[k] = min(sl[2] for sl in slots)
    print(f"# {nmatch} matches, {nframe} defending frames, {len(table)}/{GX * GY} cells", file=sys.stderr)
    name = "FORM_DEF" if a.phase == "defend" else "FORM_ATT"
    text = name + " = " + repr(dict(sorted(table.items()))) + "\n"
    if a.out:
        open(a.out, "w").write(text)
    else:
        print(text)
    for iy in reversed(range(GY)):
        print(" ".join(f"{counts.get((ix, iy), 0):5d}" for ix in range(GX)), file=sys.stderr)


if __name__ == "__main__":
    main()
