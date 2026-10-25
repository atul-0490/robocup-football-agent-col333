#!/usr/bin/env python3
"""Pre-submission checks (plan.md §10), then copy the two graded files.

    .venv/bin/python dev/make_submission.py [--agent src/student/agent.py]

Checks (any FAIL exits 1 and copies nothing):
  * agent.py parses and compiles under this interpreter (must be 3.11);
  * imports only the allowlist (stdlib math/time/heapq/itertools/collections/
    functools, pyrusgeom, src.student.interface);
  * no print/open/exec/eval/__import__/os/sys, no agent.player_types /
    .strategy / .add_action, no agent.memory[...], no `except BaseException`
    or bare `except:`; foul=True tackles are reported (v18 uses them on
    purpose: A/B vs full +0.37, dev/RESULTS.md "Tactical fouls"), not failed;
  * classes Agent1 and Agent2 exist, Agent1 overrides on_ball and off_ball,
    and both are wrapped in try/except Exception;
  * report.txt exists, first line names the team, <= 2 pages (~110 lines).
Then copies agent.py and report.txt into submission/.
"""
import argparse
import ast
import os
import py_compile
import shutil
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(HERE)
ALLOWED = {"math", "time", "heapq", "itertools", "collections", "functools",
           "pyrusgeom", "src.student.interface"}
BANNED_CALLS = {"print", "open", "exec", "eval", "compile", "__import__", "input"}
BANNED_ATTRS = {"player_types", "strategy", "add_action"}


def check(agent_path, report_path):
    fails, oks = [], []
    src = open(agent_path).read()
    if sys.version_info[:2] != (3, 11):
        fails.append(f"interpreter is {sys.version.split()[0]}, not 3.11")
    try:
        py_compile.compile(agent_path, doraise=True)
        oks.append("compiles")
    except py_compile.PyCompileError as exc:
        fails.append(f"does not compile: {exc}")
        return fails, oks
    tree = ast.parse(src)
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for a in node.names:
                root = a.name.split(".")[0]
                if a.name not in ALLOWED and root not in ALLOWED:
                    fails.append(f"line {node.lineno}: import {a.name}")
        elif isinstance(node, ast.ImportFrom):
            mod = node.module or ""
            if mod not in ALLOWED and mod.split(".")[0] not in ALLOWED - {"src"}:
                fails.append(f"line {node.lineno}: from {mod} import ...")
        elif isinstance(node, ast.Call):
            f = node.func
            if isinstance(f, ast.Name) and f.id in BANNED_CALLS:
                fails.append(f"line {node.lineno}: call to {f.id}()")
            for kw in node.keywords:
                if kw.arg == "foul" and isinstance(kw.value, ast.Constant) and kw.value.value is True:
                    oks.append(f"line {node.lineno}: tackle(foul=True) (deliberate tactical foul)")
        elif isinstance(node, ast.Attribute) and node.attr in BANNED_ATTRS:
            fails.append(f"line {node.lineno}: .{node.attr}")
        elif isinstance(node, ast.Subscript):
            v = node.value
            if isinstance(v, ast.Attribute) and v.attr == "memory":
                fails.append(f"line {node.lineno}: agent.memory[...]")
        elif isinstance(node, ast.ExceptHandler):
            if node.type is None:
                fails.append(f"line {node.lineno}: bare except")
            elif isinstance(node.type, ast.Name) and node.type.id == "BaseException":
                fails.append(f"line {node.lineno}: except BaseException")
        elif isinstance(node, ast.Name) and node.id in ("os", "sys", "numpy", "threading"):
            fails.append(f"line {node.lineno}: uses {node.id}")
    classes = {n.name: n for n in tree.body if isinstance(n, ast.ClassDef)}
    for name in ("Agent1", "Agent2"):
        if name not in classes:
            fails.append(f"class {name} missing")
    a1 = classes.get("Agent1")
    if a1 is not None:
        meths = {n.name: n for n in a1.body if isinstance(n, ast.FunctionDef)}
        for m in ("on_ball", "off_ball"):
            fn = meths.get(m)
            if fn is None:
                fails.append(f"Agent1.{m} missing")
                continue
            wrapped = any(isinstance(st, ast.Try) and any(
                isinstance(h.type, ast.Name) and h.type.id == "Exception" for h in st.handlers)
                for st in fn.body)
            if not wrapped:
                fails.append(f"Agent1.{m} is not wrapped in try/except Exception")
        oks.append("Agent1/Agent2 present, entry points wrapped")
    if not os.path.isfile(report_path):
        fails.append("report.txt missing")
    else:
        lines = open(report_path).read().splitlines()
        if not lines or not lines[0].strip():
            fails.append("report.txt first line is empty (names + entry numbers)")
        elif "<" in lines[0]:
            fails.append(f"report.txt first line still has a placeholder: {lines[0]!r}")
        if len(lines) > 110:
            fails.append(f"report.txt has {len(lines)} lines (> ~2 pages)")
        if "PENDING" in "\n".join(lines):
            fails.append("report.txt still contains PENDING")
        oks.append(f"report.txt {len(lines)} lines")
    return fails, oks


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--agent", default=os.path.join(REPO, "src", "student", "agent.py"))
    ap.add_argument("--report", default=os.path.join(REPO, "report.txt"))
    ap.add_argument("--out", default=os.path.join(REPO, "submission"))
    a = ap.parse_args()
    fails, oks = check(a.agent, a.report)
    for o in oks:
        print("  ok  ", o)
    for f in fails:
        print("  FAIL", f)
    if fails:
        print(f"{len(fails)} problem(s); nothing copied")
        return 1
    os.makedirs(a.out, exist_ok=True)
    shutil.copy(a.agent, os.path.join(a.out, "agent.py"))
    shutil.copy(a.report, os.path.join(a.out, "report.txt"))
    print(f"copied agent.py and report.txt to {a.out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
