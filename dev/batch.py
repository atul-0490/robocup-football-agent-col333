#!/usr/bin/env python3
"""Batch runner and A/B statistics (plan.md §5.3, §5.5). Dev only.

Run N matches of a candidate against one opponent, J at a time:

    .venv/bin/python dev/batch.py run --tag v0a_full \
        --cand dev/snapshots/v0a_atul_head/agent.py --opp full -n 30 -j 8 --port-base 7000

Summaries and A/B comparisons from the JSONL files in dev/results/:

    .venv/bin/python dev/batch.py summary v0a_full v0b_full
    .venv/bin/python dev/batch.py compare v1_full v0a_full

Specs (same as a3.py): `full`, `:Agent2`, a path to agent.py, `path:Class`,
or `mine` for src/student/agent.py.

Facts this relies on (measured 2026-10-22, see dev/RESULTS.md):
  * the repo path has a space and rcssserver re-splits its argv on spaces,
    so matches are launched through a space-free symlink (A3_ROOT);
  * the server, not the command line, decides which team is left, so
    scores are mapped by team name and the real side is recorded;
  * there is no server::random_seed, so matches cannot be paired: the
    A/B SE is the unpaired sqrt(SE_a^2 + SE_b^2).
"""
import argparse
import glob
import json
import math
import os
import random
import re
import shutil
import signal
import subprocess
import sys
import threading
import time
from concurrent.futures import ThreadPoolExecutor

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(HERE)
LINK = os.environ.get("A3_ROOT", os.path.expanduser("~/col333a3"))
RESULTS = os.path.join(HERE, "results")
sys.path.insert(0, HERE)
import rcgstats  # noqa: E402

RE_RESULT = re.compile(r"result\s*:\s*(\S+)\s+(\d+)-(\d+)\s+(\S+)\s+\[(.*)\]")
RE_WALL = re.compile(r"wall clock\s*:\s*(\d+)s")
BUDGET_MS = 75000.0


def root():
    """A path to the repo without spaces, for the server's argv."""
    if " " not in REPO:
        return REPO
    if os.path.islink(LINK) and os.path.realpath(LINK) == os.path.realpath(REPO):
        return LINK
    sys.exit(f"repo path has a space; create the link first:\n"
             f"  ln -sfn '{REPO}' {LINK}")


def spec_arg(spec, base):
    """-> the --left/--right value for a3.py (None = src/student/agent.py)."""
    s = spec.strip()
    if s.lower() in ("mine", ""):
        return None
    if s.lower() == "full" or s.startswith(":"):
        return s
    path, cls = s, None
    if ":" in s:
        head, tail = s.rsplit(":", 1)
        if tail.isidentifier():
            path, cls = head, tail
    if not os.path.isabs(path):
        path = os.path.join(base, path)
    if not os.path.isfile(path):
        sys.exit(f"no such agent file: {path}")
    return path + (":" + cls if cls else "")


# ------------------------------------------------------------------ one match

def _pct(xs, p):
    if not xs:
        return 0.0
    xs = sorted(xs)
    return xs[min(len(xs) - 1, int(round(p / 100.0 * (len(xs) - 1))))]


def _timing(base, stamp, team):
    rows = []
    for p in glob.glob(os.path.join(base, "runlogs", "timing", stamp, f"{team}_*.json")):
        try:
            rows.append(json.load(open(p)))
        except (OSError, ValueError):
            pass
    if not rows:
        return None
    cpu = [v for r in rows for v in r.get("cpu_ms", [])]
    wall = [v for r in rows for v in r.get("wall_ms", [])]
    spend = max(r.get("spent_ms", 0.0) or 0.0 for r in rows)
    return {"players": len(rows),
            "max_spend_ms": round(spend, 1),
            "max_budget_pct": round(100.0 * spend / BUDGET_MS, 2),
            "cut_short": sum(r.get("killed", 0) or 0 for r in rows),
            "budget_spent": sum(1 for r in rows if r.get("broke_at")),
            "startup_ms": round(max(r.get("startup_ms", 0.0) for r in rows), 1),
            "cpu_p50": round(_pct(cpu, 50), 2), "cpu_p99": round(_pct(cpu, 99), 2),
            "cpu_max": round(max(cpu) if cpu else 0.0, 2),
            "wall_p99": round(_pct(wall, 99), 2),
            "wall_max": round(max(wall) if wall else 0.0, 2)}


def _trace(base, stamp, team):
    """Intercept stacks and error labels for one team's trace."""
    d = os.path.join(base, "runlogs", "trace", stamp, team)
    files = glob.glob(os.path.join(d, "*.jsonl"))
    if not files:
        return None
    per_cycle = {}
    errors = 0
    labels = {}
    for p in files:
        for line in open(p, errors="replace"):
            try:
                r = json.loads(line)
            except ValueError:
                continue
            acts = r.get("actions", [])
            if any(a.get("kind") == "body_intercept" for a in acts):
                per_cycle[r["c"]] = per_cycle.get(r["c"], 0) + 1
            for n in r.get("notes", []):
                lab = n.get("note", "?")
                labels[lab] = labels.get(lab, 0) + 1
                if lab.endswith("error"):
                    errors += 1
    return {"intercept_stacks": sum(1 for v in per_cycle.values() if v >= 2),
            "error_notes": errors,
            "labels": dict(sorted(labels.items(), key=lambda kv: -kv[1])[:25])}


def _grep(path, needles):
    try:
        text = open(path, errors="replace").read()
    except OSError:
        return {n: 0 for n in needles}
    return {n: text.count(n) for n in needles}


def kill_orphans(port):
    """Proxies (sample_player/sample_coach) still attached to this server port.

    start.py runs them in their own session, so a3's process-group cleanup
    misses them when a match ends early; a leftover one would join the next
    match that reuses the port."""
    killed = 0
    for pid in os.listdir("/proc"):
        if not pid.isdigit():
            continue
        try:
            argv = open(f"/proc/{pid}/cmdline", "rb").read().split(b"\0")
        except OSError:
            continue
        if not argv or not argv[0].endswith((b"sample_player", b"sample_coach")):
            continue
        for k in range(len(argv) - 1):
            if argv[k] == b"-p" and argv[k + 1] == str(port).encode():
                try:
                    os.kill(int(pid), signal.SIGKILL)
                    killed += 1
                except OSError:
                    pass
    return killed


def cleanup(base, stamp):
    for p in glob.glob(os.path.join(base, "logs", stamp + ".rc[gl]")):
        os.remove(p)
    for p in glob.glob(os.path.join(base, "runlogs", stamp + "_*")):
        if os.path.isdir(p):
            shutil.rmtree(p, ignore_errors=True)
        else:
            os.remove(p)
    for sub in ("trace", "timing"):
        shutil.rmtree(os.path.join(base, "runlogs", sub, stamp), ignore_errors=True)


def play(base, i, a, port, cand, opp):
    """One match. Returns the JSONL row."""
    cand_left = (i % 2 == 0)
    name_c, name_o = a.cand_name, a.opp_name
    stamp = f"{a.tag}_{i:03d}_{random.randrange(16**4):04x}"
    if cand_left:
        names, specs = (name_c, name_o), (cand, opp)
    else:
        names, specs = (name_o, name_c), (opp, cand)
    argv = [os.path.join(base, ".venv", "bin", "python"), os.path.join(base, "a3.py"),
            "match", names[0], names[1], "-p", str(port), "--stamp", stamp,
            "-o", "server::text_logging=false"]
    for flag, spec in (("--left", specs[0]), ("--right", specs[1])):
        if spec is not None:
            argv += [flag, spec]
    if not a.trace:
        argv.append("--no-trace")
    for ov in a.override:
        argv += ["-o", ov]
    out_path = os.path.join(base, "runlogs", stamp + "_a3.txt")
    os.makedirs(os.path.dirname(out_path), exist_ok=True)
    t0 = time.time()
    with open(out_path, "wb") as fh:
        proc = subprocess.Popen(argv, cwd=base, stdout=fh, stderr=subprocess.STDOUT,
                                start_new_session=True)
        try:
            proc.wait(timeout=a.timeout)
        except subprocess.TimeoutExpired:
            os.killpg(proc.pid, signal.SIGTERM)
            time.sleep(3)
            try:
                os.killpg(proc.pid, signal.SIGKILL)
            except ProcessLookupError:
                pass
    orphans = kill_orphans(port)
    text = open(out_path, errors="replace").read()
    row = {"tag": a.tag, "i": i, "stamp": stamp, "port": port, "orphans": orphans,
           "cand": a.cand, "opp": a.opp, "asked_left": cand_left,
           "elapsed_s": round(time.time() - t0, 1), "valid": False,
           "problems": [], "date": time.strftime("%Y-%m-%d %H:%M")}
    m = RE_RESULT.search(text)
    w = RE_WALL.search(text)
    if w:
        row["wall_s"] = int(w.group(1))
    if not m:
        row["problems"].append("NO_RESULT")
        row["tail"] = text[-600:]
    else:
        left, ls, rs, right, tag = m.group(1), int(m.group(2)), int(m.group(3)), m.group(4), m.group(5)
        score = {left: ls, right: rs}
        if name_c not in score or name_o not in score:
            row["problems"].append(f"NAMES {left}/{right}")
        else:
            row["gf"], row["ga"] = score[name_c], score[name_o]
            row["gd"] = row["gf"] - row["ga"]
            row["cand_left"] = (left == name_c)
            row["valid"] = tag.strip() == "valid"
            if not row["valid"]:
                row["problems"].append(tag.strip())
    for who, nm in (("cand", name_c), ("opp", name_o)):
        flags = _grep(os.path.join(base, "runlogs", f"{stamp}_{nm}.out"),
                      ("Traceback (most recent call last)", "BENCHED", "BUDGET SPENT",
                       "BUDGET FORFEIT", "STUDENT CODE RAISED", "SandboxViolation"))
        row[who + "_flags"] = {k.split(" (")[0]: v for k, v in flags.items() if v}
        row[who + "_timing"] = _timing(base, stamp, nm)
        if who == "cand" and a.trace:
            row["cand_trace"] = _trace(base, stamp, nm)
    rcg = os.path.join(base, "logs", stamp + ".rcg")
    if os.path.exists(rcg):
        try:
            st = rcgstats.stats(rcg)
            for who, nm in (("cand", name_c), ("opp", name_o)):
                t = st["by_team"].get(nm, {})
                row[who + "_rules"] = {k: v for k, v in t.items() if v and k != "cmds"}
        except Exception as exc:          # stats are a bonus, never fatal
            row["problems"].append(f"RCGSTATS {type(exc).__name__}")
    if not a.keep:
        cleanup(base, stamp)
    return row


def run(a):
    base = root()
    cand, opp = spec_arg(a.cand, base), spec_arg(a.opp, base)
    os.makedirs(RESULTS, exist_ok=True)
    out = os.path.join(RESULTS, a.tag + ".jsonl")
    lock = threading.Lock()
    slots = list(range(a.jobs))
    slot_lock = threading.Lock()
    done = [0]
    start = a.start

    launch = [0.0]
    launch_lock = threading.Lock()

    def job(i):
        with slot_lock:
            slot = slots.pop()
        # Stagger launches: ~12 Python brains start per match, and a burst of
        # them delays kick-off past a3's 30 s "replay stopped growing" check.
        with launch_lock:
            wait = launch[0] + a.stagger - time.time()
            if wait > 0:
                time.sleep(wait)
            launch[0] = time.time()
        try:
            port = a.port_base + 10 * slot
            row = play(base, i, a, port, cand, opp)
            if "NO_RESULT" in row["problems"] and "already in use" in row.get("tail", ""):
                row = play(base, i, a, port + 5 * a.jobs * 10, cand, opp)
            # A match that never kicked off is a harness start-up race (a3
            # stops waiting after 30 s without replay growth); no student code
            # has run in PlayOn yet, so it is safe to replay it.
            tries = 0
            while (tries < 2 and not row["valid"]
                   and any("NO_SHOW_DATA" in p for p in row["problems"])):
                tries += 1
                time.sleep(5)
                row = play(base, i, a, port, cand, opp)
                row["retries"] = tries
        finally:
            with slot_lock:
                slots.append(slot)
        with lock:
            with open(out, "a") as fh:
                fh.write(json.dumps(row) + "\n")
            done[0] += 1
            gd = row.get("gd", "?")
            t = row.get("cand_timing") or {}
            print(f"[{done[0]:>3}/{a.n}] {row['stamp']:<28} gd={gd!s:>3} "
                  f"{'valid' if row['valid'] else 'INVALID ' + ','.join(row['problems'])} "
                  f"wall={row.get('wall_s', '?')}s cut={t.get('cut_short', '?')} "
                  f"budget={t.get('max_budget_pct', '?')}%", flush=True)
        return row

    with ThreadPoolExecutor(max_workers=a.jobs) as ex:
        list(ex.map(job, range(start, start + a.n)))
    summary([a.tag])


# ------------------------------------------------------------------ statistics

def load(tag):
    path = tag if tag.endswith(".jsonl") else os.path.join(RESULTS, tag + ".jsonl")
    rows = []
    for line in open(path):
        line = line.strip()
        if line:
            rows.append(json.loads(line))
    return rows


def stats(rows):
    valid = [r for r in rows if r.get("valid")]
    gds = [r["gd"] for r in valid]
    n = len(gds)
    mean = sum(gds) / n if n else float("nan")
    sd = math.sqrt(sum((g - mean) ** 2 for g in gds) / (n - 1)) if n > 1 else float("nan")
    se = sd / math.sqrt(n) if n > 1 else float("nan")
    ct = [r.get("cand_timing") or {} for r in rows]
    tr = [r.get("cand_trace") for r in valid if r.get("cand_trace")]
    rules = [r.get("cand_rules") or {} for r in valid]
    orules = [r.get("opp_rules") or {} for r in valid]
    s = {
        "N": n, "total": len(rows), "invalid": len(rows) - n,
        "W": sum(g > 0 for g in gds), "D": sum(g == 0 for g in gds), "L": sum(g < 0 for g in gds),
        "GF": sum(r["gf"] for r in valid) / n if n else 0.0,
        "GA": sum(r["ga"] for r in valid) / n if n else 0.0,
        "GD": mean, "SD": sd, "SE": se,
        "cut_short": sum(t.get("cut_short", 0) or 0 for t in ct),
        "budget_spent": sum(t.get("budget_spent", 0) or 0 for t in ct),
        "max_budget_pct": max((t.get("max_budget_pct", 0) or 0 for t in ct), default=0),
        "cpu_p99_max": max((t.get("cpu_p99", 0) or 0 for t in ct), default=0),
        "cpu_max": max((t.get("cpu_max", 0) or 0 for t in ct), default=0),
        "wall_max": max((t.get("wall_max", 0) or 0 for t in ct), default=0),
        "exceptions": sum((r.get("cand_flags") or {}).get("Traceback", 0) for r in rows),
        "benched": sum((r.get("cand_flags") or {}).get("BENCHED", 0) for r in rows),
        "stacks": (sum(t["intercept_stacks"] for t in tr) / len(tr)) if tr else None,
        "error_notes": sum(t["error_notes"] for t in tr) if tr else None,
        "fouls": sum(r.get("foul_charge", 0) for r in rules) / n if n else 0,
        "yellow": sum(r.get("yellow", 0) for r in rules),
        "red": sum(r.get("red", 0) for r in rules),
        "offside": sum(r.get("offside", 0) for r in rules) / n if n else 0,
        "back_pass": sum(r.get("back_pass", 0) for r in rules),
        "opp_fouls": sum(r.get("foul_charge", 0) for r in orules) / n if n else 0,
        "left_share": (sum(1 for r in valid if r.get("cand_left")) / n) if n else 0,
        "wall_s": (sum(r.get("wall_s", 0) for r in valid) / n) if n else 0,
    }
    return s


def fmt(tag, s):
    stk = "-" if s["stacks"] is None else f"{s['stacks']:.1f}"
    return (f"{tag:<22} N={s['N']:<3} GD {s['GD']:+.2f} ± {s['SE']:.2f} (sd {s['SD']:.2f})  "
            f"W/D/L {s['W']}/{s['D']}/{s['L']}  GF {s['GF']:.2f} GA {s['GA']:.2f}  "
            f"invalid {s['invalid']} cut {s['cut_short']} bench {s['benched']} exc {s['exceptions']}  "
            f"budget≤{s['max_budget_pct']:.1f}% p99 {s['cpu_p99_max']:.0f}ms max {s['cpu_max']:.0f}ms  "
            f"stacks/m {stk}  fouls/m {s['fouls']:.2f} Y {s['yellow']} R {s['red']} "
            f"offside/m {s['offside']:.2f} bp {s['back_pass']}  left {100 * s['left_share']:.0f}%  "
            f"wall {s['wall_s']:.0f}s")


def summary(tags):
    for tag in tags:
        print(fmt(tag, stats(load(tag))))


def compare(cand, base):
    a, b = stats(load(cand)), stats(load(base))
    d = a["GD"] - b["GD"]
    se = math.sqrt(a["SE"] ** 2 + b["SE"] ** 2)
    print(fmt(cand, a))
    print(fmt(base, b))
    verdict = ("ADOPT (Δ ≥ 2·SE)" if d >= 2 * se else
               "not worse (Δ > −2·SE)" if d > -2 * se else "WORSE (Δ ≤ −2·SE)")
    print(f"Δ = {d:+.2f} ± {se:.2f}  ->  {verdict}")


def main():
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    r = sub.add_parser("run")
    r.add_argument("--tag", required=True)
    r.add_argument("--cand", required=True)
    r.add_argument("--opp", required=True)
    r.add_argument("-n", type=int, default=30)
    r.add_argument("-j", "--jobs", type=int, default=6)
    r.add_argument("--start", type=int, default=0, help="first match index (to extend a tag)")
    r.add_argument("--port-base", type=int, default=7000)
    r.add_argument("--cand-name", default="CAND")
    r.add_argument("--opp-name", default="OPP")
    r.add_argument("--no-trace", dest="trace", action="store_false", default=True)
    r.add_argument("--keep", action="store_true")
    r.add_argument("--timeout", type=int, default=600)
    r.add_argument("--stagger", type=float, default=4.0, help="seconds between match launches")
    r.add_argument("-o", "--override", action="append", default=[])
    s = sub.add_parser("summary")
    s.add_argument("tags", nargs="+")
    c = sub.add_parser("compare")
    c.add_argument("cand")
    c.add_argument("base")
    a = ap.parse_args()
    if a.cmd == "run":
        run(a)
    elif a.cmd == "summary":
        summary(a.tags)
    else:
        compare(a.cand, a.base)


if __name__ == "__main__":
    main()
