# COL333 A3: Session Handover

> Also in `AGENT.md` (Part E). Read that file.

- **Updated:** 2026-10-26 (Mon, ~01:00). **v21 is live** (`src/student/agent.py` == `dev/snapshots/v21/agent.py`) = v18 + knock-ons + exposed-dribble posterior. Committed on `parth`; `main` still has v12 (not pushed).
- **Phase-1 deadline:** Thu 29 Oct 2026, 17:00. Silent period from Wed 28 Oct. Phase 2 (tournament) is in early November.
- **Repo:** `/home/parth/Desktop/PARTH-RATHI/CS5/SEM 5/COL333/COL333-A3`*
- **Git:** work happens on branch `parth`; **`main` = `parth`, pushed to `origin/main` on 2026-10-24** (fast-forward from `e86e629`). Push only with the user's say-so.
- **This file is not part of the submission.** Gradescope gets only `src/student/agent.py` and `report.txt`.
- Do not commit claude as coauthor, commit only under owner's name.

---

## 1. Stop and read this first

**Hard rules.** Breaking one means exclusion or a lost match.

1. **Submission:** submit only `src/student/agent.py` (class **`Agent1`** is the final agent) and `report.txt` (≤ 2 pages; first line = names + entry numbers).
2. **API:** `agent.py` may use only the exposed API: `Action.*`, `Tools.*`, `agent.wm`, `agent.budget`, `agent.server_params`, `agent.memory`, `note()`.
   - Imports: stdlib (`math`, `time`, `heapq`, `itertools`, `collections`, `functools`), `pyrusgeom`, and `src.student.interface`.
   - Banned: numpy, scipy, threads, files, network, `print`, and the passthrough attributes (`agent.player_types`, `agent.strategy`, `agent.add_action`).
3. **Never raise.** Any traceback in a team's stdout marks the match **INVALID**. Use a top-level `except Exception` with fallback actions. **Never catch `BaseException`**: `BudgetExceeded` is one, and catching it is penalised.
4. **Budget:**
   - 75 s of CPU per player per match (import counts);
   - 1 s of wall time per decision;
   - 5 cut-offs bench the player; over 1.5 s disconnects them.
   - Atul's agent uses about 1.6% of the budget, so there is headroom, but always keep anytime/budget checks.
5. **Python 3.11** at grading. This machine's system Python is 3.12, so always use `.venv/bin/python`, which is 3.11.
6. **Traps** (details in `plan.md` §1 and `game-api.md`):
   - `agent.memory` is an object, not a dict.
   - `Tools.get_opponent_nearest_to(agent, Vector2D)`, `Tools.get_dash_power_to_keep_speed` and `Tools.predict_opponent_reach_step` (called with the docstring's signature) can raise.
   - Tackles only work in the forward arc: `tackle_back_dist = 0`, `max_back_tackle_power = 0`.
7. **Process rule: no decision from a single match.**
   - Every change goes through the batch A/B gate in `plan.md` §5.5: ≥ 30 matches per arm against `full`, sides alternating, adopt only if Δ ≥ 2·SE.
   - Atul's 188-round, one-match-per-patch loop produced 0 wins and no gain. Don't repeat it.

---

## 2. State of the work

### Code

| Path | What it is |
|---|---|
| `src/student/agent.py` | **v21** (promoted 2026-10-26) = v18 + `KNOCK` (one-touch knock-on into space, scored with the full-path race; not when stamina < HARD_FLOOR+300) + `DRIB_TACKLE_SAFE` in their half (`DTS_X` 0) with `DTS_LEARN` (exposed dribbles keep their own online posterior, prior 0.55 × zone table). Same file as `dev/snapshots/v21/agent.py`. `dev/snapshots/v20/agent.py` holds the same code with the switches off (plus `RUN_ONSIDE`, rejected). |
| `dev/snapshots/v18/agent.py` | **v18** (live 2026-10-25 → 26) = v16 + tactical fouls: foul=True only on a central holder (\|y\| < 18) in our half within 40 m of goal, outside our box, by an uncarded player. Same file as `dev/snapshots/v18/agent.py`; v17 switches (own-third/box options) all off. v16 = v12 + hard stamina protection. Below 2600 stamina the chaser walks to the meeting point instead of `Action.intercept` (which always sprints), and critical runs stop there too. Same file as `dev/snapshots/v16/agent.py`. It also carries the plan-2 switches that tested neutral (`CUTBACK_GUARD`, `PRESS_LEAD`, `DEF_P3D`), all off. Still holds `Agent2`, so **keep `Agent2`**. |
| `dev/snapshots/v12/agent.py` | v12 (live 2026-10-24 → 25) = v10 + attack rework: no offside clamp on the ball carrier, value capped below a goal and driven by xG, power shots with a shot model fitted on 220 real shots, balls in behind via a full-path race. v13/v14 are tested-but-not-adopted variants. |
| `dev/snapshots/v15/agent.py`, `dev/snapshots/p3d/agent.py` | v15 = v12 + plan-2 switches (all off). p3d = the `plan2.md` throwaway prototype (class `Plan3D`), worse than v12. |
| `plan2.md` | A from-scratch, football-first strategy (2026-10-25) built from the initial commit, plus its prototype rounds. Its ideas were tested inside v12 in `dev/RESULTS.md` ("Plan-2 combo round"). |
| `dev/snapshots/v0a_atul_head/agent.py` | Atul's agent at `e86e629` (**v0 = v0a**, the baseline). |
| `dev/snapshots/v0b_atul_r188/agent.py` | Atul's round-188 build (tied with v0a vs `full`, worse vs starter). |
| `dev/batch.py` | Batch runner + stats: `run`, `summary`, `compare`. JSONL goes to `dev/results/<tag>.jsonl`. |
| `dev/bench.py` | Fuzz + timing on synthetic worlds (no server). |
| `dev/probe_agent.py`, `dev/rcgstats.py` | Day-0 probes; rule/card/tackle counts from an rcg. |
| `dev/RESULTS.md` | **Every measured number.** Read it before planning. |

### Docs

| Path | Use |
|---|---|
| `plan.md` | **The agreed strategy.** Read the TL;DR, §0b (Atul's work and the combined plan), and §12 (execution checklist) first. |
| `game-api.md` | Atul's verified mechanics reference. Read it before coding. |
| `llm.md` | Atul's brief for coding agents. Where it conflicts with `plan.md` or `game-api.md`, those win (for example, it calls `agent.memory` a dict). |
| `analysis/notes/*.md` | Replay diagnoses (defence, passes, shots, positioning, physics, search, API audit). Useful evidence; read-only. |
| `analysis/summarize.py` | Builds a per-match summary from the rcg and traces. Reuse it in `dev/analyze.py`. |
| `analysis/MILESTONES.md`, `analysis/summaries/` | Atul's loop log and 742 summary files. Read-only. |

### Measured with batches (2026-10-22, `dev/RESULTS.md`)

| version | vs full | vs :Agent2 | vs starter |
|---|---|---|---|
| v0a | −5.57 ± 0.18 (N=30, 0/0/30) | +1.80 ± 0.30 (N=20) | +1.20 ± 0.20 (N=20) |
| v0b | −5.60 ± 0.19 (N=30) | +1.35 ± 0.20 | +0.45 ± 0.18 |
| v1 | −4.30 ± 0.19 (N=30, 0/0/30; GF 0.13, GA 4.43) | +4.50 ± 0.37 (20/0/0) | +2.50 ± 0.30 (20/0/0) |
| v10 | −2.88 ± 0.23 (N=40, 1/1/38; GF 0.28, GA 3.15) | +8.70 ± 0.29 (20/0/0) | +3.95 ± 0.28 (20/0/0) |
| v12 | −2.88 ± 0.19 (N=60, 0/4/56; GF 0.37, GA 3.25) | +9.55 ± 0.15 (20/0/0) | +3.80 ± 0.32 (20/0/0) |
| v16 | −2.85 ± 0.13 (N=100, 0/5/95; GF 0.38, GA 3.23) | +9.45 ± 0.15 (20/0/0) | +3.95 ± 0.35 (20/0/0) |
| v18 | −2.47 ± 0.14 (N=100); pooled controls −2.65 ± 0.09 (N=236) | +8.85 ± 0.26 (20/0/0) | +4.35 ± 0.30 (20); +4.42 ± 0.20 (N=40) |
| **v21 (live)** | **−2.16 ± 0.14** (N=100, 1/11/88; GF 0.68, GA 2.84) | **+9.20 ± 0.27** (20/0/0) | **+4.03 ± 0.25** (40/0/0) |

- v16 − v12: full +0.17 ± 0.26, starter +0.15 ± 0.48, Agent2 −0.10 ± 0.22. All within noise.
- Burn-out: 0/240 player-matches end with recovery < 1, against 12/96 for v12. That is why v16 was kept: a measured defect fixed at no cost.

- v1 − v0a: **+1.27 ± 0.26** vs full, +2.70 ± 0.48 vs Agent2, +1.30 ± 0.36 vs starter.
- v1: 0 intercept stacks (v0a had 66/match), 0 invalid, 0 cut-offs, ≤ 9.9% budget, 0 back-passes, 0 fouls.
- v10 − v1: **+1.42** vs full, **+4.20** vs Agent2, **+1.45** vs starter (all > 2·SE). 0 invalid, 0 cut-offs, ≤ 8.5% budget, offsides 0.05–0.2/match.
- **Still unsolved:** `full` still scores ~3.1/match and we score ~0.3. The TA bots are exactly `full`, the starter `Agent1` and the static `Agent2` from the initial commit; Atul only changed `agent.py`.

### Earlier evidence (Atul's single-match logs, superseded by the table above)

- **Against `full`:** 0 W / 0 D / 183 L. Mean GD −5.7 (sd ≈ 1.0, best −2). No trend across rounds.
- **Against `Agent2`:** 154 W / 29 D / 0 L. Mean GD +2.2, declining over the rounds (from +3.9 to ≈ +1.7).
- **Latest match vs `full`, 0–7:**
  - possession 239 vs 789 cycles;
  - 31 touches gave 8 turnovers and **0 shots**;
  - **70 cycles with 2+ of our players intercepting the same ball**;
  - CPU peaked at 124 ms, and 73.8 of 75 s were unused.
- **Diagnoses from `analysis/notes`:**
  - 5 of 6 Helios goals were cutback passes to an unmarked shooter at x ≈ 36–45, while our defenders stood flat on the goal line.
  - We rarely get the ball into the 35–45 m shooting pocket.
  - Passes with a small `arrive_in` roll 25–40 m past their target.
  - Our shape is narrow and our forwards play deep.
  - Atul's `_squad` mixes two reach-step sources, which is the likely cause of the double-chasing.

### Environment

- **This machine: set up** (2026-10-22). It has `uv` 0.13.5, `.venv` with Python 3.11.17, the binaries and the stubs. `doctor` is all good.
  - **The repo path has a space ("SEM 5"), and rcssserver re-splits its argv on spaces**, so `a3.py match` fails when run from the real path. Use the symlink `~/col333a3` and call the script by the link path: `cd ~/col333a3 && .venv/bin/python /home/parth/col333a3/a3.py match …`. `dev/batch.py` does this by itself.
- **Atul's machine: working.** He runs `.venv/bin/python a3.py match MINE FULL --right full -p 6100`.

---

## 3. Decisions already made (don't re-litigate)

1. **Start from Atul's code.**
   1. Measure v0a and v0b properly.
   2. Build a clean v1: keep his primitives, drop the cycle-specific patches (reuse map in `plan.md` §0b).
   3. Then work through the §12 Phase D items, each through the A/B gate.
2. **One shared reach estimator** for chaser and role decisions, computed identically by every player. This fixes the double-chasing.
3. **Counter-attacks behind `full`'s lone centre-back.** Formation data shows he sits around halfway while they attack.
4. **Defence:** keep Atul's cutback screen and shot-meet; add jockey, lane marks and counter-press.
5. **Rules that change tactics** (`plan.md` §2.1b):
   - Offside is mark-then-touch: only a teammate who was offside at our kick *and then touches the ball* is called.
   - A normal tackle can be called a foul when it goes "through" a dashing holder who is nearer to us than the ball.
   - If our keeper catches a ball a teammate kicked last, the opponent gets an indirect free kick in our box.
6. **No numpy.** **No `foul=True`** unless an A/B test supports it.
7. **Work split (Parth, 2026-10-23): we do everything from here**; Atul's work is input only.
8. **Core-logic findings (2026-10-23, `dev/RESULTS.md`)**: a turnover costs ~0.2–0.3 goals anywhere vs `full` (0.7 in our third); success P must be calibrated from logs and updated online per opponent; hard filters + a clearing fallback gave the ball away; ball-centric defence left the switch runner free → goal-side man-marking; marks matter for offside.

---

## 4. Next actions

**v21 is live and committed** (`parth`; not pushed): Δ vs v18 +0.49 ± 0.16 vs full (N=100 vs 236), starter −0.40 ± 0.32 (not worse), Agent2 +0.35, zoo (v10/v8/v1/p3d) pooled −0.16 ± 0.23 (not worse; v10 10/4/2).

**Still running when this was written:** `dev/qrun.sh` on the scratchpad queue file: kdl follow-ups (`a20_kd_*`: DTS_X −20 / 17.5, DRIB_TACKLE_R 1.2 / 1.8, KNOCK_SPEEDS + 2.2, KNOCK_X 0) and the one-knob screen re-based on v21 (`t20_*`, control `t20_ctl` / `t20_ctl2` = v21). Rank them with
`.venv/bin/python dev/rank.py --ctl t20_ctl_full t20_ctl2_full a20_kdlall_full --arms 't20_*_full' 'a20_kd_*_full'`. Confirm anything with z ≥ 2 at N=100 against a fresh v21 control before adopting (winner's curse: kdts0's later 64 matches gave +0.32, its first 36 +0.71).

**Ideas not yet tested:** breakaway shooting threshold (shoot earlier when the chaser will catch us), a second runner on breaks (the onside trailing run was −0.47: try a run toward the far post instead), V_LOSE_BASE in their half only.

**Before Thu 29 Oct 17:00:**
1. Final validation: `dev/final_eval.sh fin_live src/student/agent.py 60 30`.
2. Re-run `dev/make_submission.py` (report limit is 110 lines), commit, then the owner uploads `submission/agent.py` and `submission/report.txt` to Gradescope and checks the uploaded contents.
3. **Keep the laptop on mains power** during batches: on battery it throttles to 900 MHz and matches stop kicking off.

---

## 5. Commands

```bash
# --- one-time environment (plan.md §5.1) ---
curl -LsSf https://astral.sh/uv/install.sh | sh
~/.local/bin/uv python install 3.11
~/.local/bin/uv venv -p 3.11 .venv
~/.local/bin/uv pip install --python .venv/bin/python -r requirements.txt   # if psutil==5.8.0 fails: install unpinned psutil (local only)

cd scripts
./download-rcssserver.sh
./download-proxy.sh
cd rcssserver && ./rcssserver --appimage-extract && cd ..
cd proxy
for b in sample_player sample_coach sample_trainer; do
    mkdir -p extract_$b && cd extract_$b
    ../$b --appimage-extract >/dev/null
    cd ..
    mv $b $b.AppImage
    ln -s extract_$b/squashfs-root/AppRun $b
done
cd ../..

.venv/bin/python -m grpc_tools.protoc -I./idl --python_out=./ --pyi_out=./ --grpc_python_out=./ ./idl/*.proto
.venv/bin/python a3.py doctor

# (run the download scripts with `sh`, they are not executable in git)

# --- batches (the normal way to measure anything) ---
ln -sfn "$PWD" ~/col333a3                                   # once: space-free path for rcssserver
.venv/bin/python dev/batch.py run --tag v2_full --cand dev/snapshots/v2/agent.py --opp full -n 30 -j 12
.venv/bin/python dev/batch.py compare v2_full v1_full       # Δ ± SE and the gate verdict
.venv/bin/python dev/batch.py summary v1_full v1_agent2 v1_starter
.venv/bin/python dev/bench.py dev/snapshots/v2/agent.py -n 3000   # fuzz + timing, must print "0 failures"

# --- single matches: run from ~/col333a3 with the link path, e.g.
#     cd ~/col333a3 && .venv/bin/python /home/parth/col333a3/a3.py match MINE FULL --right full -p 6000
# --- matches (the two team names must differ; --left/--right choose the code) ---
.venv/bin/python a3.py match MINE FULL --right full -p 6000
.venv/bin/python a3.py match MINE SIMPLE --right :Agent2 -p 6010
.venv/bin/python a3.py match V0A FULL --left dev/snapshots/v0a_atul_head/agent.py --right full -p 6020 --stamp v0a_full_001
.venv/bin/python a3.py why -t MINE                       # label counts; also --chase, --stack intercept, --possession
.venv/bin/python a3.py watch                             # replays in the browser
.venv/bin/python analysis/summarize.py --stamp <stamp>   # Atul's per-match summary (needs the rcg and the trace)
```

---

## 6. Gotchas

- **Path with a space:** run matches through `~/col333a3` (see §2 Environment).
- **Team sides:** the server, not the command line, decides who is left. Map scores by team name (`batch.py` does, and records `cand_left`).
- **No simulator seed:** `server::random_seed` does not exist in rcssserver 19; matches are not repeatable. A/B uses unpaired SE.
- **Parallel matches** need a distinct `-p` (a3 uses UDP p…p+2; use a stride of 10) and a unique `--stamp`.
- **Safe parallelism is `-j 12` with the 4 s launch stagger** (≈ 9 matches/min, 0 cut-offs). Without the stagger, or at j=16, kick-off is delayed past a3's 30 s wait and the match is INVALID (NO_SHOW_DATA). `batch.py` retries those up to twice.
- **Orphan proxies:** `sample_player`/`sample_coach` can outlive an aborted match and join the next one on the same port. `batch.py` kills them per port. By hand: `ps -eo pid,args | awk '$2=="./sample_player"'`. Never `pkill -f sample_player`: it matches your own shell.
- **Traces** are on by default. `--no-trace` is faster, but intercept-stack metrics need traces.
- **Disk:** delete `logs/<stamp>.rcg` and `runlogs/<stamp>_*` after parsing (team DEBUG logs can be large).
- **Candidate files** must not live in `src/student/`: everything there except `agent.py` and `interface.py` is gitignored. Use `dev/snapshots/<v>/agent.py`.
- **World-model details:**
  - `Vector2D.x()` is a method, not an attribute.
  - `wm.teammates` includes our goalie, so filter `is_goalie`.
  - Filter players with `uniform_number > 0`.
- **Coordination:** never mix `wm.intercept_table.self_reach_steps` (the proxy's detailed self model) with teammates' `ball_reach_steps` (a simpler model). Compute reach for everyone with the same function.
- **Player motion:** the dash acceleration is 0.6 for this player type; Atul's `_cycles` hard-codes 0.62. v1 reads every constant from `server_params` (class `Phys`).
- **`Tools.get_opponents_from_ball`** drops the opponent whose unum equals ours. Don't use it.
- **`:Agent2` now loads v1's `Agent2`** (same static class as before).
- **Our code runs only in PlayOn**, and only for field players 2–5. The goalie and set plays are automatic (Helios).
- **Atul's repo-level `scripts/sample_*` symlinks** dangle on this machine. They are harmless.

---

## 7. Open questions and things we are waiting on

- The Piazza questions in `plan.md` §8 have **not been posted yet**. Do it before Wed 28 Oct, the start of the silent period.
- Atul has not yet agreed the work split, the branch policy, or whether to commit `plan.md` and `handover.md` to `main`.
- Which of v0a and v0b is stronger is unknown until task B3.

---

## 8. Prompt for the next session (improvement round after v18; written 2026-10-25)

Paste this as the first message to a fresh agent. The older Phases A–C prompt is in git history (`git show 26329f9:handover.md`).

```text
You are continuing COL333 Assignment 3: a RoboCup 2D 5-a-side football agent in the repo at
/home/parth/Desktop/PARTH-RATHI/CS5/SEM 5/COL333/COL333-A3 (branch `parth`). The owner wants the team
to get clearly better: beat the TA bots by as much as possible and win the class tournament. Phase 1
is due Thu 29 Oct 2026, 17:00 (silent period from Wed 28 Oct); the tournament (Phase 2) is in early
November.

The live agent is v18 (src/student/agent.py == dev/snapshots/v18/agent.py, commit 26329f9):
  vs full (HELIOS)  -2.47 +- 0.14  (N=100; GF 0.41, GA 2.88; 2 W / 6 D / 92 L)
  vs starter        +4.35 +- 0.30  (N=20)
  vs :Agent2        +8.85 +- 0.26  (N=20)
  vs older styles (N=12 each): Atul's v0a +4.08, v1 +1.08, v8 +0.83, v10 +0.42 (5 W / 4 D / 3 L),
  plan-2 prototype p3d +1.00.
The owner says "this is no good yet": we still lose every game to full, and we win the tournament-like
games only narrowly.

Read first, in order:
1. handover.md: §1 hard rules, §2 state, §5 commands, §6 gotchas.
2. dev/RESULTS.md: every measured number. The newest sections are "Attack investigation",
   "Plan-2 combo round" and "Box-defence / own-third / tactical-foul round".
3. plan2.md §2.5-§2.7 (the prototype rounds and what transferred), and the P dict at the top of
   src/student/agent.py. Every tunable lives there, and dev/variant.py can override any of them.

Non-negotiable rules:
- Only src/student/agent.py (class Agent1; keep Agent2) and report.txt are submitted.
- API: Action.*, Tools.*, agent.wm, agent.budget, agent.server_params, agent.memory, note().
  Imports: stdlib, pyrusgeom, src.student.interface only. No numpy, scipy, threads, files or print.
  Never raise; never catch BaseException.
- Budget: 75 s CPU per player per match; 1 s wall per decision.
- Do not copy code from anywhere (other teams' bases, papers, other students): the submission is
  checked for plagiarism. Reading papers and coaching material for ideas is fine; write every line
  yourself.
- Use .venv/bin/python (3.11). Run matches through dev/batch.py: it uses the ~/col333a3 link,
  alternates sides, staggers launches 4 s, and retries INVALID matches.
- Commit every adopted change on `parth` without asking, under the owner's name, with no co-author
  line. Do not push unless the owner says so.

How to decide (this is where most sessions go wrong):
- Matches are not repeatable. Per-match GD has sd ~1.3, so a 24-match arm has SE ~0.27.
- The winner's curse is real. This session, 6 of 7 candidates that showed +0.3 at N=24 were ~0 at
  N=60. Screen at N=24 only to kill bad ideas. Anything that looks good goes to N=60 and then N=100,
  with the live agent re-run alongside as a control.
- Adopt only if Δ >= 2·SE vs the live agent at comparable N, and not worse (Δ > -2·SE) vs starter
  and :Agent2 at N=20. One exception, used twice (v5, v16): a measured mechanical defect fixed at no
  GD cost.
- Before any batch, `dev/bench.py <file> -n 1500` must print "0 failures".
- Before promoting:
  1. one `a3.py match ... --policy raise` vs full and one vs :Agent2 (no violations, no traceback);
  2. dev/make_submission.py (all ok);
  3. update report.txt (<= ~110 lines), dev/RESULTS.md and handover.md;
  4. commit.
- Machine: 20 cores. dev/batch.py -j 12 is safe. 12 or more parallel matches without the stagger make
  servers miss a3.py's 30 s kick-off window (NO_SHOW_DATA).
- Foreground tool calls time out at 10 min, so run batches in the background and wait with:
    until [ "$(ps -eo args | grep -c '[b]atch.py run --tag TAG')" -eq 0 ]; do sleep 5; done
- Add --keep to keep the rcg for replay analysis (traces need the default --trace). Delete big logs
  once parsed.

What is already known (do not repeat without a new reason; the numbers are in dev/RESULTS.md):
- Neutral or worse once confirmed:
  * defence: cut-back guard and screen, presser lead, zonal defence, tight box marking, outward
    tackles, second chaser, double team, lane marks, role hysteresis;
  * ball security: our own wide clearance, no inward passes in our third, contested-ball defend mode;
  * attack: knock-and-run (PUSH_RUN), tackle-aware dribble (DRIB_TACKLE_SAFE: GF 0.67 but GA 3.33
    at N=24), two strikers, self-pass, wider through-ball search, finer candidate sampling;
  * the plan-2 prototype as a whole.
- The one recent win is the tactical foul (TAC_FOUL plus the TF_* knobs), HELIOS's own defensive tool.
- Diagnosis of v16/v18 vs full:
  * 46% of goals against start right after our own touch in our third (clearance, tackle, keeper
    or pass).
  * At the final pass, 75% of their receivers have no defender within 3 m. That is deep goal-side
    marking by design (MAN_D 3.5), and many finishes are first-time.
  * We lose the ball ~9.7 times a match in their half, 6.6 of them to tackles, mostly on dribbles.
  * Balls in behind: of 26 played, 18 were won by our runner and 16 of those were lost without a
    shot (2 goals).
  * We get ~0.5 shots on target per match.

Work plan (in this order; report after each step):
1. Tune v18's parameters (the owner asked for this explicitly). Use dev/variant.py with one knob at
   a time and 3 levels, screen at N=24, then confirm the best 2-3 at N=100 against a concurrent v18
   control. Start with the knobs most tied to the diagnosis:
   - tactical foul: TF_NEED 0.45/0.65, TF_GOAL_D 30/50, TF_MAX_Y 12/24, TF_X_MAX -10/+10;
   - pressing and marking: PRESS_D 2.5/4.0 (2.5 looked good on v10: -2.58), CHASE_THEIR_BALL True
     (-2.50 on v10), MAN_D 2.5/4.5 with MAN_FRAC 0.25/0.35, SWEEP_DEPTH 6/14, TACKLE_NEED 0.6/0.85;
   - attack and risk: AV_MIN/AV_MAX, V_HAVE_CAP 0.55/0.75, ONE_TOUCH_ZONE 20/28, SHOT_FAR 16/20,
     BEHIND_SPEEDS (2.2, 2.8), BEHIND_AHEADS (10, 14), COMMIT_FWD 0.06/0.18, P_DRIB_ZONE;
   - stamina (the owner accepts a little burn-out if it helps): RESERVE 2500/2900,
     FULL_ABOVE 3500/4500, HARD_FLOOR 2450, STAMINA_HARD False.
   Then try the best 2-3 confirmed knobs together. They may not add up: a bundle of three "+0.3"
   fixes scored -0.57 this session.
2. Attack: the biggest gap, against both the TA bots and the tournament.
   - Use traced matches (dev/batch.py --keep, traces on) to follow every ball in behind and every
     final-third possession. Find out why the runner loses it, and fix the decision rather than the
     symptom.
   - Ideas with some evidence behind them:
     * a breakaway policy for the runner after a ball in behind: go for the golden zone and shoot
       from <= 16 m (the drill map is in plan2.md §2.3);
     * a second runner arriving in support;
     * a milder, or final-third-only, DRIB_TACKLE_SAFE (it raised GF);
     * final-third support positions chosen by where a pass can actually reach them. v9's
       open-space support hurt vs the starter, so restrict this to the final third and check it vs
       the starter.
3. Tournament robustness: every candidate that passes step 1 or 2 also plays the zoo, 12-20 matches
   each vs dev/snapshots/v0a_atul_head, v1, v8, v10 and p3d:Plan3D. Prefer changes that do not lose
   games to v10-like defensive teams. Watch Y and fouls/m (tie-breakers 3 and 4).

Stop and report to the owner when a step is done, or by Wed 28 Oct evening at the latest. Then:
1. run dev/final_eval.sh fin_live src/student/agent.py 60 30;
2. run dev/make_submission.py;
3. update handover.md (§2, §4, session log) and the memory status;
4. commit.
The owner uploads submission/ to Gradescope.

Working style:
- Verify against the code before assuming anything; measure instead of guessing.
- Put note() labels at new decision points.
- Keep every change behind a P switch, so it can be A/B tested and explained in report.txt.
- Keep the code general: no cycle-specific or opponent-specific hacks.
```

## 9. How to keep this file useful

At the end of every session:
- update §2 (state) and §4 (next actions);
- tick off finished items in `plan.md` §12;
- append a dated line to the session log below.

## Session log

- **2026-10-22 (Parth + Claude, planning only)**
  - Read the assignment PDF and the whole starter framework.
  - Researched published RoboCup 2D approaches and wrote `plan.md`.
  - Pulled Atul's 4 commits.
  - Compared approaches: his code and evidence, against our architecture and evaluation process.
  - Merged the comparison into `plan.md` (§0b, plus the §5.5, §5.6 and §12 additions) and wrote this handover.
  - **No agent code changed. No matches run on this machine.**
- **2026-10-22 (Parth + Claude, Phases A–C)**
  - A1: environment set up with uv; space-in-path workaround via `~/col333a3`.
  - A2: FULL 6–0 MINE, 45 s of play.
  - A3: probes recorded in RESULTS.md (params, `wm.cycle`, helper audit, no seed, rule counts, `foul=True` mechanics); plan.md §2.1/§2.1b/§1/§5.5 corrected.
  - B1: `batch.py`, with safe parallelism j=12 + stagger.
  - B2: snapshots.
  - B3: ≈210 baseline matches; v0 = v0a (−5.57 ± 0.18 vs full).
  - C1–C4: clean v1 + `bench.py` (0 failures in 9000 decisions).
  - C5: v1 −4.30 ± 0.19 vs full (+1.27 ± 0.26), +4.50 vs Agent2, +2.50 vs starter; 0 stacks/invalid/cuts. **M1 passed, v1 promoted.**
  - Stopped before Phase D as instructed.
- **2026-10-22/23 (Parth + Claude, core-logic rework)**
  - Confirmed the TA bots = initial commit (`full`, starter Agent1, static Agent2).
  - Built `dev/analyze.py`, `calibrate.py`, `goalseq.py`, `variant.py`, `final_eval.sh`; diagnosed with kept logs.
  - v2→v10 (≈1000 matches): value from measured turnover costs, calibrated + online P, soft search, goal-side man-marking (deep), stamina governor, offside marks, no hold in our box.
  - **v10 promoted**: −2.88 vs full (v1 −4.30), +3.95 starter, +8.70 Agent2.
- **2026-10-24 (Parth + Claude, attack rework)**
  - Pushed `main`. Built attack diagnostics (`attack.py`, `shotprobe.py`, `shotcal.py`, `attseq.py`).
  - Found: offside clamp on our own carry; value above 1 near goal; one-touch-only shots; shot model too pessimistic (fitted on 220 real shots); their high press leaves ~30 m behind.
  - **v12 promoted** (balls in behind, power shots, xG value): vs full GF 0.28 → 0.37, GD equal; Agent2 +0.85 (significant).
  - `report.txt` updated (entry numbers filled in by Parth); `make_submission.py` passes.
- **2026-10-25 (Parth + Claude, plan 2 and combo round)**
  - Wrote `plan2.md` from the initial commit only: a football-first strategy, with scouting, drills, and a throwaway prototype in four rounds.
  - Measured the prototype on the harness: −3.25 vs full, worse than v12.
  - Tested its ideas inside v12 as v15 switches: cut-back guard, press lead, zonal defence, hard stamina. All neutral on GD.
  - The hard stamina rules removed burn-out (12/96 → 0/240); blocking tired dribbles cost −0.50 vs Agent2, so that part is off.
  - **v16 promoted** to the working tree; report updated; `make_submission.py` ok. Not committed.
  - Then a box-defence / own-third round (v17 switches). Everything that looked +0.3 at N = 24 vanished at N = 60 except the tactical foul.
  - **v18 promoted** (+0.38 ± 0.19 at N = 100 per arm). `make_submission.py` now reports foul=True instead of failing it.
  - Committed as 26329f9 (owner: commit without asking from now on). Wrote the next-session prompt (§8).
- **2026-10-25/26 (Parth + Claude, tuning + attack round)**
  - One-knob screen on v18 (15 knobs × N=36 vs a pooled N=236 control): nothing beats the tuned values; CHASE_THEIR_BALL and TF_X_MAX −10 are worse. `V_HAVE_CAP` is dead code.
  - Breakaway diagnosis (`dev/behind.py`): Action.dribble moves 0.74 m/cycle vs a 1.0 chaser; 6 shots from 58 won balls in behind; flat dribble P ignored the chaser.
  - v20 switches: KNOCK + DTS = +0.46 vs full at N=100 but −0.57 vs the starter (fixed penalty) → DTS_LEARN (online posterior for exposed dribbles) fixes the starter (−0.40, n.s.) and keeps +0.49 vs full. **v21 promoted.** RUN_ONSIDE rejected (−0.47).
  - Laptop on battery 19:00–21:50: batches paused and throttled arms re-run.
