# COL333 A3: Session Handover

- **Updated:** 2026-10-25 (Sun). **v18 is live in the working tree** (v12 + hard stamina protection + tactical fouls). Not committed yet; `main` still has v12.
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
| `src/student/agent.py` | **v18** (promoted 2026-10-25) = v16 + tactical fouls: foul=True only on a central holder (\|y\| < 18) in our half within 40 m of goal, outside our box, by an uncarded player. Same file as `dev/snapshots/v18/agent.py`; v17 switches (own-third/box options) all off. v16 = v12 + hard stamina protection. Below 2600 stamina the chaser walks to the meeting point instead of `Action.intercept` (which always sprints), and critical runs stop there too. Same file as `dev/snapshots/v16/agent.py`. It also carries the plan-2 switches that tested neutral (`CUTBACK_GUARD`, `PRESS_LEAD`, `DEF_P3D`), all off. Still holds `Agent2`, so **keep `Agent2`**. |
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
| **v18 (live)** | **−2.47 ± 0.14** (N=100, 2/6/92; GF 0.41, GA 2.88) | **+8.85 ± 0.26** (20/0/0) | **+4.35 ± 0.30** (20/0/0) |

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

**v18 is live** (working tree, uncommitted): −2.47 ± 0.14 vs full (Δ +0.38 ± 0.19 vs v16), +4.35 starter, +8.85 Agent2.
- Costs: 0.36 fouls and 0.18 yellows per match vs full, 0 reds, none vs the starter or Agent2.
- `report.txt` was updated for v16: the stamina sentence, a results-table row, and the rejected ideas.
- `dev/make_submission.py` passed on 2026-10-25 and copied both files to `submission/`.

**Before Thu 29 Oct 17:00:**
1. Commit v18 on `parth` (the owner's call; not done yet). To roll back: `cp dev/snapshots/v16/agent.py src/student/agent.py` (or `v12`), plus `git checkout report.txt dev/make_submission.py`.
2. Re-run `dev/make_submission.py`, then upload `submission/agent.py` and `submission/report.txt` to Gradescope and check the uploaded contents.

**If there is time, from the measured gaps (`dev/RESULTS.md`, attack section):**
- vs full we still concede ~3.2: about half of their goals come with none of our players goal-side of the shooter.
- 4 back-passes in 60 matches (a clearance in our box, tackles near x = −38): v13's safe clearance did not remove them; find the touch.
- Runner timing for balls in behind (the runner could compute the carrier's through-ball options and start running); the balls in behind produced 6 of 11 goals vs full.

**Tried and rejected on 2026-10-24** (details in RESULTS.md): wider through-ball search (3× CPU, no gain), rest defender following their deepest man, self-pass, two strikers, plus the earlier defensive rounds.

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

## 8. Prompt used for the Phases A–C session (done; adapt it for Phase D)

```text
You are continuing COL333 Assignment 3: a RoboCup 2D 5-a-side football agent, in the repo at
/home/parth/Desktop/PARTH-RATHI/CS5/SEM 5/COL333/COL333-A3. The goal is the highest possible relative
grade: about 70% from matches against TA bots (one of them is the HELIOS reference `full`) and about 30%
from a class tournament. The Phase-1 deadline is Thu 29 Oct 2026, 17:00.

Read these first, in this order:
1. handover.md: current state, hard rules, evidence, commands, gotchas.
2. plan.md: the TL;DR, §0b (the partner's work and the combined strategy), §1, §2.1b, §4,
   §5 (especially 5.1 and 5.4–5.6), §9, §10, and §12 (the execution checklist).
3. game-api.md (verified mechanics) and src/student/interface.py (the API). Then skim
   src/student/agent.py (Atul's agent, "v0a").

Non-negotiable rules:
- Only src/student/agent.py (class Agent1 is the final agent) and report.txt are submitted. Do not modify
  framework files, interface.py, a3.py, base.conf, formations, or Atul's files under analysis/. Keep the
  Agent2 class in agent.py, because the :Agent2 opponent spec uses it.
- agent.py may use only the exposed API, the stdlib (math, time, heapq, itertools, collections,
  functools), pyrusgeom, and src.student.interface. No numpy, scipy, threads, files, network or print.
  Never use agent.player_types, agent.strategy or agent.add_action. agent.memory is not a dict.
- agent.py must never raise, because a traceback invalidates the match. Use a top-level `except Exception`
  with fallback actions, and never catch BaseException.
- Stay inside the budget (75 s CPU per player per match; 1 s wall per decision). Use anytime loops that
  check agent.budget.
- Use .venv/bin/python (Python 3.11) for everything, and avoid 3.12-only syntax.
- Never adopt or reject a change because of one match. Use the batch A/B gate in plan.md §5.5: at least
  30 matches per arm against `full`, sides alternating, adopt only if Δ ≥ 2·SE. Log every measured number
  in dev/RESULTS.md.
- Run `git fetch` first; if Atul has pushed tooling or baselines, reuse them. Then work on branch `parth`
  (create it from main). Commit after each completed task with a clear message. Do not push.

This session covers plan.md §12 Phases A, B and C, in order:
A1  Python 3.11 .venv via uv, the simulator binaries and the protobuf stubs, until
    `.venv/bin/python a3.py doctor` is all ok. Network downloads are expected; no sudo should be needed.
A2  One valid `MINE vs full` match; record its wall time.
A3  Day-0 probes through dev/probe_agent.py:
    - the real server_params and what wm.cycle means;
    - which Tools.* helpers raise;
    - whether `-o server::random_seed=N` makes matches repeatable;
    - rule counts from the rcg (offside, foul, back-pass, cards);
    - how a foul=True tackle behaves.
    Write the findings to dev/RESULTS.md, and correct plan.md §2.1/§2.1b wherever reality differs.
B1  dev/batch.py, per plan.md §5.3 and §5.5:
    - scores mapped by team name;
    - sides alternating;
    - a unique port and stamp per match;
    - log cleanup and JSONL output;
    - a summary with GD ± SE, W/D/L, invalid matches, cut-offs and maximum budget %.
    Measure the largest number of parallel jobs that gives 0 "cut short".
B2  Snapshots:
    - dev/snapshots/v0a_atul_head/agent.py (from src/student/agent.py);
    - dev/snapshots/v0b_atul_r188/agent.py (from analysis/agent.round188.py);
    - dev/opponents/starter.py (Agent1 = StarterAgent).
B3  Baselines: v0a and v0b each play ≥30 vs full, ≥20 vs :Agent2 and ≥20 vs starter. Log the results
    and name v0, the stronger one against full.
C1–C5  A clean v1 in dev/snapshots/v1/agent.py:
    - Atul's primitives, following the plan.md §0b reuse map, without the cycle-specific patches;
    - constants read from server_params;
    - one shared reach estimator for the chaser and the roles;
    - tackles in the forward arc only, with the foul-free geometry from §2.1b;
    - dev/bench.py fuzzing (0 exceptions) and timing.
    Then A/B v1 against v0.
    Gate M1: not worse than v0 (Δ > −2·SE), fewer than 5 intercept stacks per match, 0 invalid matches,
    and 0 cut-offs.
    If M1 passes, promote v1 into src/student/agent.py and keep Agent2 in the file.

Stop and report when C5 is done (do not start Phase D), or earlier if:
- a setup step needs sudo or fails twice;
- doctor cannot be made green;
- the baselines look surprising;
- a decision needs the user or Atul.

Report:
- what was done, with the commands used;
- per opponent: mean GD ± SE, N and W/D/L; also budget %, invalid matches and cut-offs;
- what changed in the code;
- open issues;
- the next three tasks.
Before ending, update handover.md (state, next actions, session log) and make sure dev/RESULTS.md is
current.

Working style:
- verify against the source before assuming anything, and measure instead of guessing;
- put note() labels at decision points;
- run matches in parallel, in the background;
- keep the code general and easy to explain in report.txt, with no cycle-specific special cases.
```

---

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
  - **v18 promoted** (+0.38 ± 0.19 at N = 100 per arm). `make_submission.py` now reports foul=True instead of failing it. Not committed.
