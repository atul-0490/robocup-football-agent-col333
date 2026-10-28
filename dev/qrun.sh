#!/bin/bash
# File-driven batch queue: dev/qrun.sh <queue file>. Each line "tag|agent|opp|N[|keep]";
# the first line is popped and run, so the file can be edited while it runs.
set -u
cd "$(dirname "$0")/.."
Q=$1; PY=.venv/bin/python
while [ "$(ps -eo args | grep -c '[d]ev/runq.sh\|[b]atch.py run')" -gt 0 ]; do sleep 20; done
while true; do
  spec=$(head -1 "$Q"); [ -z "$spec" ] && break
  sed -i 1d "$Q"
  IFS='|' read -r tag f opp n extra <<< "$spec"
  flags="--no-trace"; [ "${extra:-}" = "keep" ] && flags="--keep"
  $PY dev/batch.py run --tag "$tag" --cand "$f" --opp "$opp" -n "$n" -j "${J:-8}" $flags > /dev/null 2>&1
  $PY dev/batch.py summary "$tag" | cut -c1-130
done
