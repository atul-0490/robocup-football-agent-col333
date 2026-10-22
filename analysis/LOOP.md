# Replay pipeline loop

Each wake advances one step. Do not start a second copy of a step that is already running. Do not edit the plan file. Do not let analysts edit `src/student/agent.py`. The model for every analyst is `grok-4.7-xhigh`. Keep 3 or 4 of them in flight.

The steps below can be tightened. The stop rule cannot. A missing note does not hold the round: if an analyst has produced no file and its transcript has not grown for a few minutes, close that topic from the summaries in `analysis/notes/` and move on. Record the shortcut in `analysis/MILESTONES.md`. One development match against Helios is enough to choose the next patch. The block of 12 is only the exit test, and only for the `Agent1` that just played.

## Step

1. If a note listed in `analysis/loop-state.json` is missing and fewer than 4 analysts are in flight, start the next missing analyst. The prompt is in this file. They write only their note.
2. When `positioning`, `passes`, `shots`, `defence`, `physics`, `helios`, `budget`, and `search` all exist for this round, and `agent.py` has not been patched from them yet: write or append `analysis/SYNTHESIS.md`, then change only `Agent1` in `src/student/agent.py`. One patch per round.
3. Rematch, traces on, different ports. One match is evidence for the next round, not a reason to stop:
   - `.venv/bin/python a3.py match MINE SIMPLE --right :Agent2 -p 6000`
   - `.venv/bin/python a3.py match MINE FULL --right full -p 6100`
   Summarize both with `analysis/summarize.py`. A win is more goals for MINE than for the opponent. Read the team names in the replay, because Helios can end up on the left. Record the scores in `loop-state.json`. Move `notes/` to `notes/round-<N>/` and clear the round's note list so the next wave is about the new matches.
4. If that Helios match is a win, play 11 more `MINE FULL --right full` matches on ports 6300 and up, one port apart. This block of 12 is the current `Agent1` only. Count a win only when MINE's goals are strictly greater. Append the 12 results to `loop-state.json`.
5. If the block has more than 10 wins, stop. Otherwise start the next round's four analysts (positioning, passes, shots, defence) against the new summaries, including the losses from the block. Physics, Helios, budget, and search follow when a slot is free. Same rules as `analysis/BRIEF.md`.

## Stop

The loop does not stop because a match was lost, drawn, or only a little better than the one before it. A loss to Agent2 starts another round; it does not end the loop.

Stop, and do not arm another wake, only when:

- The user says stop.
- The current `Agent1` has beaten Helios in more than 10 of 12 matches. That is 11 or 12 wins. A draw is not a win.

## Analyst prompts

Shared context for every analyst: read `analysis/BRIEF.md` and `game-api.md`. The current summaries are the paths in `loop-state.json`. In the Helios match the server may put Helios on the left even when the command asked for MINE on the left. Trust the summary's team names and team-frame coordinates. Write only the note path you were given. Proposals are changes to `Agent1`'s existing search, not new files and not Helios code.

- Positioning: shape of unums 2–5 against Helios and against Agent2. Methods `_roles`, `_attack_jobs`, `_run_point`, `_safety_point`, `_link_point`, `_defense_tasks`. Note `analysis/notes/positioning.md`.
- Passes: length, progress, turnovers. Methods `_score_pass`, `_lane_taken`, `_lead_passes`, `_outlet`. Note `analysis/notes/passes.md`.
- Shots: where goals are struck from. Methods `_shots`, `_shot_late`, `_finish_from`, `_v_have`. Note `analysis/notes/shots.md`.
- Defence: conceded goals, one chaser, tackle. Methods `_roles`, `_tackle`, `_defense_tasks`. Note `analysis/notes/defence.md`.
- Physics: `_launch`, `_cycles`, `_race_margin` against `ball_decay` 0.94, `ball_speed_max` 3, coast 50 m, `kick_rand` 0.1. Note `analysis/notes/physics.md`.
- Helios: positioning and pass geometry from the replays only. No source paste. Note `analysis/notes/helios.md`.
- Budget: CPU left and stamina from the traces, `_power`. Note `analysis/notes/budget.md`.
- Search: candidates the value function never sees, and clears that fire because every pass fails. Note `analysis/notes/search.md`.
