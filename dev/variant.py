#!/usr/bin/env python3
"""Write an agent variant with some P entries overridden. Dev only.

    .venv/bin/python dev/variant.py dev/snapshots/v2/agent.py dev/variants/v2_deep/agent.py \
        DEF_LINE_MAX=-10 PRESS_ZONE=-15

Values are Python literals. The override block is inserted right after the
closing brace of the module-level `P = {...}` dict, so the file stays a
single valid agent.py.
"""
import ast
import os
import sys


def main():
    src, dst, *pairs = sys.argv[1:]
    text = open(src).read()
    over = {}
    for p in pairs:
        k, v = p.split("=", 1)
        over[k] = ast.literal_eval(v)
    tree = ast.parse(text)
    end = None
    for node in tree.body:
        if isinstance(node, ast.Assign) and any(getattr(t, "id", None) == "P" for t in node.targets):
            end = node.end_lineno
    if end is None:
        sys.exit("no module-level P = {...} found")
    lines = text.splitlines(keepends=True)
    for k in over:
        if f'"{k}"' not in text:
            sys.exit(f"P has no key {k!r}")
    block = "P.update(" + repr(over) + ")  # variant override\n"
    lines.insert(end, block)
    os.makedirs(os.path.dirname(dst), exist_ok=True)
    open(dst, "w").write("".join(lines))
    print(dst, over)


if __name__ == "__main__":
    main()
