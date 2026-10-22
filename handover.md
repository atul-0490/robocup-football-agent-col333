# COL333 A3: Session Handover

- **Updated:** 2026-10-22 (Thu)
- **Phase-1 deadline:** Thu 29 Oct 2026, 17:00. Silent period from Wed 28 Oct. Phase 2 (tournament) is in early November.
- **Repo:** `/home/parth/Desktop/PARTH-RATHI/CS5/SEM 5/COL333/COL333-A3`
- **Git:** `main` @ `e86e629` (equal to `origin/main`). `plan.md` and `handover.md` are untracked. There is no `parth` branch yet.
- **This file is not part of the submission.** Gradescope gets only `src/student/agent.py` and `report.txt`.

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
| `src/student/agent.py` | Atul's one-step-search agent, **"v0a"**, 2059 lines. Q = P·V_ok + (1−P)·aversion·V_bad; permutation role assignment; crash-safe. It carries 24 cycle-specific patches. Also holds `Agent2` (static), which the `:Agent2` opponent spec needs, so **keep `Agent2`**. |
| `analysis/agent.round188.py` | Atul's last loop build, **"v0b"**, 2820 lines, 108 cycle-specific patches. Not wired in. Test it as a path spec, or copy it to a snapshot first. |
| `dev/` | **Does not exist yet.** The layout is in `plan.md` §5.6. |

### Docs

| Path | Use |
|---|---|
| `plan.md` | **The agreed strategy.** Read the TL;DR, §0b (Atul's work and the combined plan), and §12 (execution checklist) first. |
| `game-api.md` | Atul's verified mechanics reference. Read it before coding. |
| `llm.md` | Atul's brief for coding agents. Where it conflicts with `plan.md` or `game-api.md`, those win (for example, it calls `agent.memory` a dict). |
| `analysis/notes/*.md` | Replay diagnoses (defence, passes, shots, positioning, physics, search, API audit). Useful evidence; read-only. |
| `analysis/summarize.py` | Builds a per-match summary from the rcg and traces. Reuse it in `dev/analyze.py`. |
| `analysis/MILESTONES.md`, `analysis/summaries/` | Atul's loop log and 742 summary files. Read-only. |

### Evidence so far

These are Atul's single-match logs. **They have not been re-measured with batches yet.**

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

- **This machine: not set up.** No `.venv`, no binaries, no protobuf stubs.
  - Prerequisites are fine: gcc, make, wget, curl, glibc 2.39, x86_64, 138 GB free, 20 cores, 31 GB RAM.
  - System Python 3.12 has **no `ensurepip`**, so use `uv` (§5 below).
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
7. **Proposed split** (not yet agreed with Atul): Atul takes eval infra and defence; Parth takes the on-ball engine and attack support.

---

## 4. Next actions (`plan.md` §12, in order)

**Before starting:** run `git fetch` and check whether Atul has pushed tooling or baselines; reuse them instead of duplicating. Then create branch `parth` from `main`.

**Phase A: environment and probes**
1. **A1** Set up the Python 3.11 `.venv`, binaries and stubs; `doctor` must be all ok.
2. **A2** Play one valid `MINE vs full` match and record its wall time.
3. **A3** Run the Day-0 probes (`plan.md` §5.2) and write the results to `dev/RESULTS.md`.

**Phase B: batch runner and baselines**
1. **B1** Write `dev/batch.py` and find the safe parallelism.
2. **B2** Freeze the snapshots v0a and v0b, and create `dev/opponents/starter.py`.
3. **B3** Run the baselines (≥ 30 vs `full`, ≥ 20 vs `:Agent2`, ≥ 20 vs STARTER, for each of v0a and v0b) and name **v0**.

**Phase C: clean v1**
1. **C1–C4** Build the clean v1 (shared estimator, tackle fixes), plus fuzzing and timing with `dev/bench.py`.
2. **C5** A/B v1 against v0. **Gate M1:**
   - not worse than v0 (Δ > −2·SE);
   - intercept stacks < 5 per match;
   - 0 invalid and 0 cut-offs.
3. If M1 passes, promote v1 into `src/student/agent.py`.

**Then stop and report.** Phase D is in `plan.md` §12.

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

- **Team sides:** `full` can end up on the **left** even when you ask for the right. Map scores by team name from the `result :` line.
- **Parallel matches** need a distinct `-p` (a3 uses UDP p…p+2; use a stride of 10) and a unique `--stamp`.
- **Oversubscription** inflates wall time and causes fake 1 s cut-offs. Cap the number of parallel jobs at the measured safe value.
- **Traces** are on by default. `--no-trace` is faster, but intercept-stack metrics need traces.
- **Disk:** delete `logs/<stamp>.rcg` and `runlogs/<stamp>_*` after parsing (team DEBUG logs can be large).
- **Candidate files** must not live in `src/student/`: everything there except `agent.py` and `interface.py` is gitignored. Use `dev/snapshots/<v>/agent.py`.
- **World-model details:**
  - `Vector2D.x()` is a method, not an attribute.
  - `wm.teammates` includes our goalie, so filter `is_goalie`.
  - Filter players with `uniform_number > 0`.
- **Coordination:** never mix `wm.intercept_table.self_reach_steps` (the proxy's detailed self model) with teammates' `ball_reach_steps` (a simpler model). Compute reach for everyone with the same function.
- **Player motion:** the dash acceleration is 0.6 for this player type; Atul's `_cycles` hard-codes 0.62. Read constants from `server_params`.
- **Our code runs only in PlayOn**, and only for field players 2–5. The goalie and set plays are automatic (Helios).
- **Atul's repo-level `scripts/sample_*` symlinks** dangle on this machine. They are harmless.

---

## 7. Open questions and things we are waiting on

- The Piazza questions in `plan.md` §8 have **not been posted yet**. Do it before Wed 28 Oct, the start of the silent period.
- Atul has not yet agreed the work split, the branch policy, or whether to commit `plan.md` and `handover.md` to `main`.
- Which of v0a and v0b is stronger is unknown until task B3.

---

## 8. Prompt for the next agent (paste-ready)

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
