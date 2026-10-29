#!/usr/bin/env python3
"""Formation tables for the agent's barycentric (Delaunay) formation. Dev only.

    .venv/bin/python dev/formations.py dia                 # print the P overrides
    .venv/bin/python dev/variant.py BASE OUT $(.venv/bin/python dev/formations.py compact --args)

A formation is a set of samples: ball position -> the four field slots
(centre back, left half, right half, centre forward), in our team frame (we
attack +x). The agent finds the Delaunay triangle that contains the ball
and blends the three samples' slots with the ball's barycentric weights,
as HELIOS does (Akiyama & Noda 2008; the framework's
src/strategy/formation_file.py). The agent cannot read files, so the
samples and the triangles are written into P (FORM_PTS, FORM_TRI).

Formations:
  dia      the framework's 5-a-side formation (my-formations normal-formation.conf,
           roles 2, 7, 8, 11 = ROLE_MAP for players 2-5): a 1-2-1 diamond, 115 samples
  compact  dia pulled 3 m toward our goal and 20 % narrower around the ball (y)
  deep     dia pulled 6 m toward our goal while the ball is in our half
  up       dia with the halves and the forward 4 m higher while the ball is in their half
  box      futsal 2-2 box: two backs at the centre back's depth, 14 m apart, and
           two front men 4 m ahead of the halves' depth, narrower (9 m apart, so
           no pass goes through the middle), the block shifted toward the ball
  three1   futsal 3-1 (most solid): three backs at the centre back's depth + 3 m,
           20 m wide, shifted toward the ball; the forward stays as in dia
"""
import argparse
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(HERE)
CONF = os.path.join(REPO, "my-formations", "formations-dt", "normal-formation.conf")
SLOTS = ("2", "7", "8", "11")       # CB, half L, half R, CF  (framework ROLE_MAP)


def samples(kind):
    data = json.load(open(CONF))["data"]
    out = []
    for d in data:
        bx, by = d["ball"]["x"], d["ball"]["y"]
        if kind in ("box", "three1"):
            out.append(_shape(kind, bx, by, d))
            continue
        slots = []
        for r in SLOTS:
            x, y = d[r]["x"], d[r]["y"]
            if kind == "compact":
                x -= 3.0
                y = by + 0.8 * (y - by)
            elif kind == "deep" and bx < 0.0:
                x -= 6.0
            elif kind == "up" and bx > 0.0 and r != "2":
                x += 4.0
            x = max(-50.0, min(50.0, x))
            y = max(-32.0, min(32.0, y))
            slots += [round(x, 2), round(y, 2)]
        out.append((round(bx, 2), round(by, 2), *slots))
    return out


def _shape(kind, bx, by, d):
    """Futsal shapes built on the diamond's depths for this ball position."""
    cb = (d["2"]["x"], d["2"]["y"])
    half_x = min(d["7"]["x"], d["8"]["x"])
    cf = (d["11"]["x"], d["11"]["y"])
    shift = 0.4 * by
    if kind == "box":
        slots = [(cb[0], shift - 7.0), (half_x + 4.0, 0.6 * by - 4.5),
                 (half_x + 4.0, 0.6 * by + 4.5), (cb[0], shift + 7.0)]
    else:
        x = cb[0] + 3.0
        slots = [(x, shift), (x, shift - 10.0), (x, shift + 10.0), cf]
    flat = []
    for x, y in slots:
        flat += [round(max(-50.0, min(50.0, x)), 2), round(max(-32.0, min(32.0, y)), 2)]
    return (round(bx, 2), round(by, 2), *flat)


def triangles(pts):
    from scipy.spatial import Delaunay   # dev side only; the agent gets the result
    tri = Delaunay([(p[0], p[1]) for p in pts]).simplices
    return tuple(tuple(int(i) for i in t) for t in tri)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("kind", choices=("dia", "compact", "deep", "up", "box", "three1"))
    ap.add_argument("--args", action="store_true", help="print as variant.py KEY=VALUE args")
    a = ap.parse_args()
    pts = tuple(samples(a.kind))
    tri = triangles(pts)
    if a.args:
        print("FORM_PTS=" + repr(pts).replace(" ", "") + " FORM_TRI=" + repr(tri).replace(" ", ""))
    else:
        print(f"{len(pts)} samples, {len(tri)} triangles", file=sys.stderr)
        print(repr(pts))
        print(repr(tri))


if __name__ == "__main__":
    main()
