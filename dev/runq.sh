#!/bin/bash
# Run batches one after another: dev/runq.sh "tag|agent file|opp|N[|keep]" ...
# keep = traces on and logs kept (for replay analysis).
# Waits first for any running batch.py / tune.sh to finish (one queue at a time).
set -u
cd "$(dirname "$0")/.."
PY=.venv/bin/python
while [ "$(ps -eo args | grep -c '[d]ev/tune.sh\|[b]atch.py run')" -gt 0 ]; do sleep 20; done
for spec in "$@"; do
  IFS='|' read -r tag f opp n extra <<< "$spec"
  flags="--no-trace"; [ "${extra:-}" = "keep" ] && flags="--keep"
  $PY dev/batch.py run --tag "$tag" --cand "$f" --opp "$opp" -n "$n" -j 12 $flags > /dev/null 2>&1
  $PY dev/batch.py summary "$tag" | cut -c1-130
done
