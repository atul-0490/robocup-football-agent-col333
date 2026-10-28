#!/bin/bash
# Evaluate one agent file against every TA-provided bot.
#   dev/final_eval.sh <tag> <agent.py> [n_full] [n_other]
# full = HELIOS reference; starter = the TA's initial-commit Agent1 (StarterAgent);
# :Agent2 = the TA's static Agent2.
set -u
cd "$(dirname "$0")/.."
TAG=$1; F=$2; NF=${3:-30}; NO=${4:-20}
PY=.venv/bin/python
$PY dev/bench.py "$F" -n 2000 | tail -4
$PY dev/batch.py run --tag ${TAG}_full    --cand "$F" --opp full                    -n $NF -j ${J:-4}
$PY dev/batch.py run --tag ${TAG}_starter --cand "$F" --opp dev/opponents/starter.py -n $NO -j ${J:-4}
$PY dev/batch.py run --tag ${TAG}_agent2  --cand "$F" --opp :Agent2                 -n $NO -j ${J:-4}
$PY dev/batch.py summary ${TAG}_full ${TAG}_starter ${TAG}_agent2
