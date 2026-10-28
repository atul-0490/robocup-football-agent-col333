#!/usr/bin/env python3
"""Interleaved A/B runner: several arms against one opponent, one match at a
time per slot, arms in round-robin order so every arm sees the same machine
conditions. Dev only.

    .venv/bin/python dev/arena.py --prefix r1 --opp full -n 40 -j 4 \
        ctl=dev/snapshots/v21/agent.py sc=dev/variants/v23_sc/agent.py

Rows go to dev/results/<prefix>_<arm>_<opp>.jsonl (same format as batch.py,
so `batch.py summary/compare` and `rank.py` work on them). With --rcg the
replay of every match is kept as logs/<stamp>.rcg (about 4 MB each) for
dev/restarts.py; the rest of the match output is deleted as usual.
"""
import argparse
import glob
import json
import os
import random
import shutil
import sys
import threading
import time
from concurrent.futures import ThreadPoolExecutor

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import batch  # noqa: E402


def main():
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("arms", nargs="+", help="name=agent spec")
    ap.add_argument("--prefix", required=True)
    ap.add_argument("--opp", default="full")
    ap.add_argument("-n", type=int, default=40, help="matches per arm")
    ap.add_argument("-j", "--jobs", type=int, default=4)
    ap.add_argument("--start", type=int, default=0)
    ap.add_argument("--port-base", type=int, default=7000)
    ap.add_argument("--rcg", action="store_true", help="keep the replays")
    ap.add_argument("--trace", action="store_true")
    ap.add_argument("--stagger", type=float, default=4.0)
    ap.add_argument("--timeout", type=int, default=600)
    a = ap.parse_args()

    base = batch.root()
    opp = batch.spec_arg(a.opp, base)
    oname = os.path.basename(a.opp.rstrip("/")).replace(".py", "").lstrip(":") or "opp"
    arms = []
    for spec in a.arms:
        name, path = spec.split("=", 1)
        arms.append((name, path, batch.spec_arg(path, base),
                     f"{a.prefix}_{name}_{oname}"))
    os.makedirs(batch.RESULTS, exist_ok=True)

    # round robin, with the arm order rotated each round
    jobs = []
    for i in range(a.start, a.start + a.n):
        k = i % len(arms)
        for arm in arms[k:] + arms[:k]:
            jobs.append((i, arm))

    lock = threading.Lock()
    slots = list(range(a.jobs))
    launch = [0.0]
    done = [0]

    def job(item):
        i, (name, path, cand, tag) = item
        with lock:
            slot = slots.pop()
        with lock:
            wait = launch[0] + a.stagger - time.time()
            launch[0] = max(time.time(), launch[0] + a.stagger)
        if wait > 0:
            time.sleep(wait)
        ns = argparse.Namespace(tag=tag, cand=path, opp=a.opp, cand_name="CAND",
                                opp_name="OPP", trace=a.trace, keep=True,
                                override=[], timeout=a.timeout)
        try:
            port = a.port_base + 10 * slot
            row = batch.play(base, i, ns, port, cand, opp)
            tries = 0
            while (tries < 2 and not row["valid"]
                   and any("NO_SHOW_DATA" in p or "NO_RESULT" in p for p in row["problems"])):
                tidy(base, row["stamp"], keep_rcg=False, keep_trace=False)
                tries += 1
                time.sleep(5)
                row = batch.play(base, i, ns, port, cand, opp)
                row["retries"] = tries
            tidy(base, row["stamp"], keep_rcg=a.rcg and row["valid"], keep_trace=a.trace)
        finally:
            with lock:
                slots.append(slot)
        with lock:
            with open(os.path.join(batch.RESULTS, tag + ".jsonl"), "a") as fh:
                fh.write(json.dumps(row) + "\n")
            done[0] += 1
            t = row.get("cand_timing") or {}
            print(f"[{done[0]:>4}/{len(jobs)}] {row['stamp']:<30} gd={row.get('gd', '?')!s:>3} "
                  f"{'valid' if row['valid'] else 'INVALID ' + ','.join(row['problems'])} "
                  f"cut={t.get('cut_short', '?')} budget={t.get('max_budget_pct', '?')}%",
                  flush=True)
        return row

    with ThreadPoolExecutor(max_workers=a.jobs) as ex:
        list(ex.map(job, jobs))
    batch.summary([arm[3] for arm in arms])


def tidy(base, stamp, keep_rcg, keep_trace):
    """Delete a match's output except (optionally) its replay and trace."""
    for p in glob.glob(os.path.join(base, "logs", stamp + ".rcl")):
        os.remove(p)
    if not keep_rcg:
        for p in glob.glob(os.path.join(base, "logs", stamp + ".rcg")):
            os.remove(p)
    for p in glob.glob(os.path.join(base, "runlogs", stamp + "_*")):
        if os.path.isdir(p):
            shutil.rmtree(p, ignore_errors=True)
        else:
            os.remove(p)
    shutil.rmtree(os.path.join(base, "runlogs", "timing", stamp), ignore_errors=True)
    if not keep_trace:
        shutil.rmtree(os.path.join(base, "runlogs", "trace", stamp), ignore_errors=True)


if __name__ == "__main__":
    random.seed()
    main()
