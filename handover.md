# COL333 A3: Session Handover

Short state for whoever works on this next (human or coding agent). The full story, the strategy in detail and the repo map are in `explanation.md`. Every measured number is in `dev/RESULTS.md`.

- **Updated:** 2026-10-28 (Wed). Phase 1 is due **Thu 29 Oct 2026, 17:00 IST = 11:30 UTC** (Gradescope; this machine's clock is UTC). Phase 2 (class tournament) is early November.
- **`src/student/agent.py` == v27** (2026-10-28 21:45, owner's choice): v21 + `FWD_FIX` (a free ball rolling forward means attack only if we win it) + `RS_KEEP` (after our kick-in / free kick / corner / goal kick: backward passes allowed and losses weighted 1.4× for 40 cycles). Screen vs full at N=15: fwd +0.53 ± 0.40, keep +0.20 ± 0.41 vs interleaved control — **not yet significant**; round rs3 measures v27 itself. v21 stays in `dev/snapshots/v21/agent.py` as the fallback. Details: `dev/RESULTS.md`, "Restart round".
- Earlier the same day: v25 (counter mode) briefly, then v21 restored by the owner (19:24).
- **`final/`**: a clean copy for sharing: the TA starter code exactly as shipped (`508c1a1`) + our agent (v21) + `report.txt` + plan and docs, without `dev/` or test files. Rebuild it after changing the agent or docs (command in §4).
- **Git:** one branch, `main` (local). `parth` was merged into it on 2026-10-28 (`a0a1497`). Commit under the owner's name only, no co-author line. Push only when the owner says so.
- **Submitted files:** `src/student/agent.py` (class `Agent1`; keep `Agent2`) and `report.txt` (≤ 2 pages, first line = names + entry numbers). Nothing else is graded.

---

## 1. Hard rules (break one = lost match or exclusion)

1. **API only:** `Action.*`, `Tools.*`, `agent.wm`, `agent.budget`, `agent.server_params`, `agent.memory` (an object, not a dict), `note()`. Imports: stdlib, `pyrusgeom`, `src.student.interface`. No numpy/scipy, threads, files, network, `print`, `agent.player_types`, `agent.strategy`, `agent.add_action`.
2. **Never raise.** A traceback marks the match INVALID. Wrap entry points in `except Exception`. **Never catch `BaseException`** (`BudgetExceeded` is one).
3. **Budget:** 75 s CPU per player per match; 1 s wall per decision; 5 cut-offs bench the player; > 1.5 s disconnects. v21 uses ≤ 15–20 % of the budget.
4. **Python 3.11 at grading.** This machine's `.venv` is 3.12.3. Python 3.11.18 is installed with uv (2026-10-28): run the final check as `~/.local/share/uv/python/cpython-3.11-linux-x86_64-gnu/bin/python3.11 dev/make_submission.py` (stdlib only, no venv needed).
5. **Our code runs only in PlayOn, for players 2–5.** The goalie and all set pieces are the framework's.
6. **No decision from a single match.** Per-match goal difference has sd ≈ 1.4. Adopt a change only if Δ ≥ 2·SE at N ≥ 60–100 per arm against an interleaved control, and it is not worse vs starter and `:Agent2`.

## 2. Where things stand

| version | vs full (HELIOS) | vs starter | vs :Agent2 |
|---|---|---|---|
| v0a (Atul's first agent) | −5.57 ± 0.18 | +1.20 | +1.80 |
| v10 | −2.88 ± 0.23 | +3.95 | +8.70 |
| **v21 (submit)** | **−2.16 ± 0.14** (N=100); pooled N=196 **−2.16 ± 0.10** | **+4.03 ± 0.25** | **+9.20 ± 0.27** |
| head (Atul, `b0f888b`) | −2.43 ± 0.16 (N=53) | +4.45 | +8.65 |

Tested since v21, none adopted (details in `dev/RESULTS.md`): v22 rounds (~70 arms: CONTEST_M, knock variants, imitation ranker, all-in attack, shot-line marks, traps…), XG_SIM (`v21xg`), Atul's head, and the v23 switches (SUPPORT, SUP_REST, SHOT_CORNER, LAST_SHOT, DEF_BLOCK). **Pattern:** every screen above +0.5 at N=36 shrank to |Δ| ≤ 0.2 on confirmation. Single changes to v21 move GD by ≲ 0.2 goals per match.

Known weaknesses (from replays):
- We score ~0.7 a match vs full and concede ~2.8. About half the goals against follow our own touch in our third.
- `_xg` (the value of having the ball near goal) disagrees with `_goal_p` (the real shot model): byline spots beside the post rate 0.93 while a shot from the carrier scores 0.04, so carriers sometimes dribble at the corner and never shoot. Fixing `_xg` alone (XG_SIM) cost goals; the shot model may be too pessimistic.
- `src/decision_makers/goalie_decision_maker.py` (`b0f888b`) is the **TA's updated keeper** (corner, then pass to an open mate or long after ≤ 35 cycles), not a local edit. Test with it; never revert it to `508c1a1`.

## 3. Next actions

1. Before Thu 17:00: run `dev/make_submission.py` on Python 3.11, upload `submission/agent.py` and `submission/report.txt`, check the uploaded files.
2. Before submitting, check `docs/REFERENCES.md` (papers and repos consulted) for the plagiarism check.
3. Tournament (Phase 2): measure candidates against the zoo (`dev/snapshots/v0a_atul_head`, `v1`, `v8`, `v10`, `p3d:Plan3D`) as well as full. The neutral v23 switches (LAST_SHOT, SUPPORT, DEF_BLOCK) are untested there.

## 4. Commands

```bash
# one match (team names must differ; --left/--right choose the code)
.venv/bin/python a3.py match MINE FULL --right full -p 6000
.venv/bin/python a3.py match V21 FULL --left dev/snapshots/v21/agent.py --right full -p 6000
.venv/bin/python a3.py watch                 # replays in the browser
.venv/bin/python a3.py why -t MINE           # decision labels from the trace

# batches and statistics (results -> dev/results/<tag>.jsonl)
.venv/bin/python dev/batch.py run --tag x_full --cand dev/snapshots/v21/agent.py --opp full -n 36 -j 4 --no-trace
.venv/bin/python dev/batch.py summary x_full
.venv/bin/python dev/batch.py compare x_full ab_v21_full
.venv/bin/python dev/rank.py --ctl s23_ctl_full ab_v21_full a20_kdlall_full --arms 's23_*_full'

# a variant with P overrides, a one-knob screen, a queue, the final check
.venv/bin/python dev/variant.py dev/snapshots/v23/agent.py dev/variants/try/agent.py SUPPORT=True
J=4 dev/tune.sh t1 36 full dev/snapshots/v21/agent.py "ctl|-" "ls|LAST_SHOT=True"
J=4 dev/final_eval.sh fin dev/snapshots/v21/agent.py 60 20
.venv/bin/python dev/bench.py src/student/agent.py -n 1500     # must print "0 failures"
.venv/bin/python dev/make_submission.py                         # needs Python 3.11

# rebuild final/ (starter code + our agent + report + docs); afterwards re-add the "About this folder" note at the top of final/explanation.md
rm -rf final && mkdir final && git archive 508c1a1 | tar -x -C final && cp src/student/agent.py final/src/student/ && cp report.txt explanation.md AGENT.md game-api.md notion-page.pdf final/ && mkdir -p final/docs && cp docs/REFERENCES.md final/docs/

# replay diagnostics (needs the rcg in logs/; traces need matches run with traces on)
.venv/bin/python dev/analyze.py --team MINE <stamp> [...]
.venv/bin/python dev/rcgstats.py logs/<stamp>.rcg
```

## 5. Gotchas

- **Parallel matches on this machine (8 cores, 5 GB): `-j 4`.** More, or running `bench.py` alongside, makes servers miss a3.py's 30 s kick-off window (`INVALID: NO_SHOW_DATA`). Parth's 20-core machine ran `-j 12`. The queue scripts read `J` (default 4).
- **Interleave controls.** Separate v21 control batches ranged −1.86 … −2.53. Run the control in alternating blocks within the same queue.
- **Sides:** the server decides who is left; `batch.py` maps scores by team name.
- **No seed:** matches cannot be repeated or paired; SE is unpaired.
- **Orphan proxies** can join the next match on the same port; `batch.py` kills them per port. Never `pkill -f sample_player` (matches your own shell).
- **World model:** `Vector2D.x()` is a method; `wm.teammates` includes our goalie (filter `is_goalie`); filter `uniform_number > 0`; `Tools.get_opponents_from_ball` drops the opponent with our unum; some `Tools` helpers can raise.
- **Coordination:** compute reach for every player with the same function (`_estimate`); never mix `intercept_table.self_reach_steps` with teammates' `ball_reach_steps`.
- **Tackles** only work in the forward arc (`tackle_back_dist = 0`).
- **Candidate files** must not live in `src/student/` (gitignored except `agent.py` and `interface.py`). Use `dev/snapshots/<v>/agent.py` or `dev/variants/` (gitignored).
- **Disk:** `logs/` and `runlogs/` (gitignored) grow by ~25 MB a match. Delete old ones once parsed.
- **Laptop on battery** throttles and matches stop kicking off. Keep it on mains power during batches.

## Session log

- 2026-10-15/16 (Atul): framework set up; basic bot; 188-round single-match loop vs full (0 wins, no gain).
- 2026-10-22 (Parth + Claude): measurement harness (`batch.py`, `bench.py`); baselines; clean v1 (−4.30 vs full).
- 2026-10-22/23: core-logic rework → v10 (−2.88): calibrated P, soft search, goal-side man marking, offside marks, online calibration.
- 2026-10-24: attack rework → v12 (balls in behind, power shots, xG value).
- 2026-10-25: plan-2 prototype and switches; v16 (hard stamina rules), v18 (tactical fouls, +0.38).
- 2026-10-25/26: one-knob tuning (nothing better); v21 (knock-ons + exposed-dribble posterior, +0.49). v22 rounds (~70 arms) not adopted.
- 2026-10-27/28 (Atul + Claude): Atul's head and XG_SIM A/B (not better); v23 switches (not better); `parth` merged into `main`; repo cleanup (`analysis/`, intermediate snapshots, one-off scripts removed); `explanation.md` written; v21 restored to `src/student/agent.py`; `runlogs/` cleared; `final/` created.
