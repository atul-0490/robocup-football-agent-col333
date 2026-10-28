#!/bin/bash
# One-knob screen: dev/tune.sh <prefix> <N> <opp> <base agent> "name|K=V K=V" ...
# Writes dev/variants/<prefix>_<name>/agent.py and runs tag <prefix>_<name>_<oppname>.
set -u
cd "$(dirname "$0")/.."
PRE=$1; N=$2; OPP=$3; BASE=$4; shift 4
ON=$(basename "$OPP" .py); ON=${ON#:}
PY=.venv/bin/python
for spec in "$@"; do
  name=${spec%%|*}; kv=${spec#*|}
  f=dev/variants/${PRE}_${name}/agent.py
  if [ "$kv" = "-" ]; then mkdir -p "$(dirname $f)"; cp "$BASE" "$f"
  else $PY dev/variant.py "$BASE" "$f" $kv || exit 1; fi
  $PY dev/batch.py run --tag ${PRE}_${name}_${ON} --cand "$f" --opp "$OPP" -n $N -j ${J:-4} --no-trace > /dev/null 2>&1
  $PY dev/batch.py summary ${PRE}_${name}_${ON} | cut -c1-120
done
