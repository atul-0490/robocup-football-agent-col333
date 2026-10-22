#!/bin/bash
# B3 baselines (plan.md §12): v0a and v0b vs full (30), :Agent2 (20), starter (20).
# Usage: dev/run_baselines.sh <jobs>
set -u
cd "$(dirname "$0")/.."
J=${1:-8}
PY=.venv/bin/python
for v in v0a_atul_head v0b_atul_r188; do
  short=${v%%_*}
  $PY dev/batch.py run --tag ${short}_full    --cand dev/snapshots/$v/agent.py --opp full                    -n 30 -j $J --port-base 7000
  $PY dev/batch.py run --tag ${short}_agent2  --cand dev/snapshots/$v/agent.py --opp :Agent2                 -n 20 -j $J --port-base 7000
  $PY dev/batch.py run --tag ${short}_starter --cand dev/snapshots/$v/agent.py --opp dev/opponents/starter.py -n 20 -j $J --port-base 7000
done
$PY dev/batch.py summary v0a_full v0b_full v0a_agent2 v0b_agent2 v0a_starter v0b_starter
$PY dev/batch.py compare v0b_full v0a_full
