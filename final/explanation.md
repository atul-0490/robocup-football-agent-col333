# How this project works

> **About this folder (`final/`).** It holds only the TA starter code (exactly as shipped, commit `508c1a1`), our agent (`src/student/agent.py` = v21), `report.txt`, and the plan and docs (`explanation.md`, `AGENT.md`, `game-api.md`, `docs/REFERENCES.md`). The development and testing tools mentioned below (`dev/`, snapshots, results, `handover.md`) live only in the full repository one level up. Setup and running: `README.md`.

A plain-language guide to the COL333 Assignment 3 repo: what the assignment asks, how the simulator and framework run our code, how our agent decides, what we tried, what worked, and where everything lives.

Companion files:
- `handover.md`: short current state and commands, for the next work session.
- `dev/RESULTS.md`: every measured number behind the claims here.
- `report.txt`: the 2-page report that gets submitted.
- `AGENT.md`: the long historical strategy brief (old plans), for coding agents.

Last updated 2026-10-28.

---

## Contents

1. [The assignment](#1-the-assignment)
2. [How a match runs](#2-how-a-match-runs)
3. [Repository layout](#3-repository-layout)
4. [History: from v0 to v21](#4-history-from-v0-to-v21)
5. [The strategy in detail (v21)](#5-the-strategy-in-detail-v21)
6. [How we decide what is better](#6-how-we-decide-what-is-better)
7. [Everything we tried](#7-everything-we-tried)
8. [Where we are and what is next](#8-where-we-are-and-what-is-next)
9. [Glossary](#9-glossary)

---

## 1. The assignment

**Task.** Write the decision-making for a 5-a-side football team in the RoboCup 2D simulator (a fork of PY2D). Each team has 5 players. The goalkeeper is controlled by the framework; **we control the 4 field players**, each as a separate process with **no communication** between them. The intended method is a formal model plus search (course material), not a hard-coded playbook, not learning, not imported team code.

**What we submit (Gradescope):**
- `src/student/agent.py`. Class `Agent1` is evaluated. `Agent2` also lives there; keep it.
- `report.txt`: at most 2 pages; first line = names and entry numbers.

**Grading.**

| phase | weight | what | when |
|---|---|---|---|
| Phase 1 | ~70 % | matches against several fixed TA agents (one is HELIOS, `full` in our repo) | **Thu 29 Oct 2026, 17:00**; late window 2 days at 10 %/day |
| Phase 2 | ~30 % | class tournament: round-robin group stage (3/1/0 points), then a 32-team knockout, best of 3, no extra time | early November; no late days |

Tie-breaks: goal difference, goals scored, fewest yellow cards (a red = 2.5 yellows), fewest fouls, random.

**Hard rules.**
- Only `agent.py` is ours to change for the submission. Framework files, `interface.py`, formations and server config are off limits.
- Imports: `from src.student.interface import StarterAgent, Action, Tools, note`, the Python standard library, and `pyrusgeom`. No scipy, no other libraries. (The sandbox lets numpy through; we avoid it anyway.)
- No files, network, printing, sleeping or threads. Use `note(agent, label, **fields)` for logging.
- **Never raise an exception.** A traceback voids the match. Never catch `BaseException`: the budget's `BudgetExceeded` is one, and catching it is penalised.
- **Time budget:** 75 s of CPU per player for the whole match (import counts), 1 s wall per decision. Five cut-offs bench the player; a call still running at 1.5 s disconnects him.
- Our code runs only in **open play (PlayOn)**. Kick-offs, free kicks, corners, throw-ins, goal kicks and the goalkeeper are automatic.

The full assignment text is `notion-page.pdf`; Part A of `AGENT.md` is a detailed brief written from it.

---

## 2. How a match runs

```
rcssserver (the simulator, 10 cycles/s, synchronous)
   │  UDP
sample_player × 5 per team  (C++ proxy from helios-base: world model, low-level skills)
   │  gRPC
server.py  →  src/sample_player_agent.py  →  src/decision_makers/decision_maker.py
                                                │
                     goalie ──► goalie_decision_maker.py      (framework)
                     set play ─► set_play_decision_maker.py   (framework)
                     PlayOn ──► play_on_decision_maker.py
                                   │  kickable?  yes → Agent1.on_ball(agent)
                                   │              no → Agent1.off_ball(agent)
                                   ▼
                     src/student/agent.py  (OUR CODE)
```

- **Every cycle** (1500 per match, two halves of 750) each of our four field players gets one call: `on_ball` if the ball is within his kickable distance, otherwise `off_ball`. The call queues actions through `Action.*`, such as `Action.kick(agent, target, arrive_in)`, `Action.dribble`, `Action.go_to_point`, `Action.intercept` and `Action.tackle`.
- **Full state:** `agent.wm` (the world model) has the exact position, velocity and body angle of all 10 players and the ball. Only kicks are noisy (`kick_rand = 0.1`). There is no hidden information, so every player computes the same view of the game.
- **The budget wrapper** (`src/student/framework/runtime.py`) times every call. `agent.budget.remaining_ms` (CPU left this match) and `agent.budget.decision_remaining_ms` (wall left this cycle) let our search stop in time. `src/student/framework/policy.py` filters which actions we may send. For example, `say` (communication) and most `bhv_*` behaviours are banned.
- **`a3.py`** is the TA's harness. It starts the server and two teams, checks the run (invalid matches, cut-offs, rule violations), writes the replay (`logs/<stamp>.rcg`) and our decision trace (`runlogs/trace/<stamp>/`). `a3.py watch` opens replays in the browser (the `gibbs/` viewer).
- **Opponents we can run locally.** All three are the TA bots from the initial commit:
  - `full`: the HELIOS reference, the strongest. The framework's own chain planner and positioning.
  - `dev/opponents/starter.py`: the starter agent.
  - `:Agent2`: the static `Agent2` class.

---

## 3. Repository layout

What each part is for, after the 2026-10-28 cleanup. **(TA)** marks the framework as shipped; we do not change it for the submission.

```
COL333-A3/
├── src/
│   ├── student/
│   │   ├── agent.py          ★ THE SUBMISSION (class Agent1; keep Agent2)
│   │   ├── interface.py      (TA) the student API: StarterAgent, Action, Tools, note
│   │   └── framework/        (TA) budget, action policy, trace, world view
│   ├── decision_makers/      (TA) dispatch: goalie / set play / PlayOn → our agent
│   │                         note: goalie_decision_maker.py was edited locally by Atul (b0f888b);
│   │                         it affects BOTH keepers in local matches and is not submitted
│   ├── behaviors/, strategy/, formations/, interfaces/, utils/   (TA) framework internals
│   └── sample_*_agent.py     (TA) process entry points
├── report.txt                ★ THE SUBMITTED REPORT (≤ 2 pages; describes v21)
│
├── dev/                      our development toolkit (not submitted)
│   ├── snapshots/            frozen agent versions (each one is a complete agent.py)
│   │   ├── v21/              ★ the agent to submit
│   │   ├── head/             Atul's 2026-10-27 version (tested: not better than v21)
│   │   ├── v22/              Parth's experiment file (switches from the v22 rounds, all off)
│   │   ├── v23/              the 2026-10-28 strategy switches (all off = v21)
│   │   └── v0a_atul_head/, v1/, v8/, v10/, p3d/   "zoo" opponents of different styles,
│   │                         used to check tournament robustness (p3d: class Plan3D)
│   ├── opponents/starter.py  the starter agent as an opponent
│   ├── results/              one JSONL per batch: every match we measured (tags in RESULTS.md)
│   ├── RESULTS.md            ★ the lab notebook: every experiment and its numbers
│   │
│   ├── batch.py              run N matches in parallel; `summary`, `compare` (Δ ± SE + verdict)
│   ├── rank.py               rank many arms against pooled controls
│   ├── variant.py            write a copy of an agent with P-dict overrides
│   ├── tune.sh               one-knob screen: variants + batches in one command
│   ├── qrun.sh               file-driven batch queue (edit the queue file while it runs)
│   ├── final_eval.sh         pre-submission run: full + starter + Agent2
│   ├── bench.py              fuzz + timing on random synthetic worlds (no server); must print "0 failures"
│   ├── make_submission.py    rule checks (imports, banned calls, classes, report length, Python 3.11),
│   │                         then copies agent.py + report.txt into submission/
│   ├── server_params.json    server constants for bench.py
│   │
│   ├── summarize.py          rcg replay parser (used by analyze.py)
│   ├── analyze.py            replay diagnostics: possession spells, how goals happen, decision outcomes
│   ├── rcgstats.py           rule/event counts per team from one replay (fouls, cards, tackles)
│   ├── goalseq.py            how each conceded goal developed
│   ├── attack.py             attack diagnostics (final-third possessions, shots)
│   ├── calibrate.py          fits P(pass/dribble/hold kept) tables from replays
│   └── shotprobe.py, shotcal.py   fit the shot model on real shots
│
├── final/                    clean copy to share: TA starter code as shipped + our agent (v21)
│                             + report + plan/docs; no dev or test files
├── docs/REFERENCES.md        papers / repos consulted (for the plagiarism check)
├── explanation.md            this file
├── handover.md               short current state + commands
├── AGENT.md                  long historical strategy brief (old plans merged)
├── game-api.md               verified game mechanics and API reference (Atul)
├── notion-page.pdf           the assignment statement
│
├── a3.py, base.conf          (TA) match harness and match settings
├── server.py, start.py, start.sh, utils/, idl/, generate.sh, check_requirements.py,
│   requirements.txt, README.md, .github/   (TA) gRPC plumbing and setup
├── gibbs/                    (TA) browser replay viewer
├── my-formations/            (TA) editable copy of the proxy's formation files
├── scripts/                  (TA) download scripts; the binaries are downloaded here (gitignored)
│
└── gitignored: .venv/, logs/ (replays), runlogs/ (team logs + traces), submission/,
    dev/variants/ (generated variants), service_pb2*.py (generated gRPC stubs)
```

**Removed in the cleanup** (still in git: `git show a0a1497:<path>`): `analysis/` (Atul's 188-round loop: 742 per-match summaries, loop logs, notes on the v0 agent; its parser moved to `dev/summarize.py`), intermediate snapshots v0b, v2–v7, v9, v11–v20 and v21xg, one-off scripts (`runq.sh` duplicated `qrun.sh`; `acwait.sh`, `run_baselines.sh`, `attseq.py`, `behind.py`, `churn.py`, `formation.py`, `imitate.py`, `probe_agent.py`, `vtable.py`), and three dangling `scripts/sample_*` symlinks. `plan.md`, `plan2.md` and `llm.md` were merged into `AGENT.md` earlier (`abc1ffe`), and its duplicate copy of `handover.md` was replaced by a pointer.

---

## 4. History: from v0 to v21

Goal difference (GD) per match against `full` (HELIOS), mean ± standard error, N matches. Higher is better. HELIOS beats every version; the point is losing by less and scoring more. Against the starter and `Agent2` we have won every match since v1.

| version | date | what changed | vs full | vs starter | vs Agent2 |
|---|---|---|---|---|---|
| v0a | 16 Oct | Atul's first agent (after a 188-round single-match loop with no measured gain) | −5.57 ± 0.18 | +1.20 | +1.80 |
| v1 | 22 Oct | clean rewrite of v0a: one shared reach estimator, so exactly one player chases (v0a had ~66 cycles/match with 2+ players chasing the same ball) | −4.30 ± 0.19 | +2.50 | +4.50 |
| v2–v10 | 22–23 Oct | the core logic: values measured from replays, P calibrated from replays and updated online, "soft" search (score everything, filter nothing), goal-side man marking, stamina governor, offside marks | −2.88 ± 0.23 | +3.95 | +8.70 |
| v12 | 24 Oct | attack rework: balls in behind the defence, power shots, xG-based value, the ball carrier no longer clamped to the offside line | −2.88 ± 0.19 (GF 0.28 → 0.37) | +3.80 | +9.55 |
| v16 | 25 Oct | hard stamina rules (0 of 240 player-matches lost recovery, against 12 of 96 before) | −2.85 ± 0.13 | +3.95 | +9.45 |
| v18 | 25 Oct | tactical fouls (HELIOS's own defensive trick) | −2.47 ± 0.14 | +4.35 | +8.85 |
| **v21** | 26 Oct | knock-ons (one touch into space, then sprint) + chaser-aware dribbles with their own online probability | **−2.16 ± 0.14** (GF 0.41 → 0.68) | **+4.03** | **+9.20** |

Since then about 80 more experiments (v22 rounds, Atul's head, XG_SIM, the v23 switches): none beat v21. See §7.

---

## 5. The strategy in detail (v21)

All numbers below are the live values in the `P` dict at the top of `dev/snapshots/v21/agent.py`. Every tunable lives there, and `dev/variant.py` can override any of them.

### 5.1 The model

- **State:** the full-state world: ball and all 10 players (position, velocity, body angle), our stamina, the score, the cycle.
- **Actions:** the `Action` API (kick to a point with an arrival time, dribble, hold, tackle, go to point, intercept…).
- **Transitions:** the server's physics, re-implemented from `server_params` (class `Phys`): ball decay 0.94, player acceleration 0.6, speed cap 1.05, turn limit 180/(1+5v). The opponent is adversarial and modelled by **races**: for any ball path we compute when each opponent can first reach it.
- **Reward:** goals. Decisions use a **value of field states** (how likely a goal is, for or against, from here), estimated from match logs.

**The joint-action problem.** Four players each choosing from many actions gives |A|^4 joint actions per cycle, too many to search. We factorise:
- Only the **player on the ball searches** over ball actions (§5.3).
- The other three solve **one shared assignment** of roles (§5.4). Every process computes the same assignment from the same world with deterministic tie-breaks, so the team coordinates **without communicating**.

### 5.2 One cycle, step by step

Both entry points start with `_prepare`:
1. `Phys`: read physics constants once.
2. `_estimate`: the **shared reach estimator**. Simulate the free ball's path for 45 cycles; for every field player (ours and theirs) compute the first cycle he can reach it (`intercept_time`, same function for everyone; their keeper uses his catch radius in his box).
3. `_update_marks`: offside marks (§5.5).
4. `_resolve_cal`: score this player's earlier decisions as kept or lost, for online calibration (§5.3.3).

Then `on_ball` → `_on_ball` (§5.3) or `off_ball` → `_off_ball` (§5.4). Both are wrapped in `try/except Exception` with a safe fallback action.

### 5.3 On the ball: expected-value search

#### 5.3.1 Order of checks in `_on_ball`

1. Two of us on the ball: the lower uniform number plays it, the other turns away (`leave`).
2. A shot is coming at our goal and the ball is in our box: clear first time.
3. A power shot already started: finish it (`_continue_shot`).
4. In their box, a one-touch that already beats the keeper: shoot (`_one_touch_goal`).
5. Otherwise **search** (`_search`): generate every candidate, score each, take the best. A pass already in progress is kept if it is still valid (`_commit_value`, with a small bonus so the player does not flip-flop).
6. Nothing at all: `_fallback` (one-touch shot near goal → pass to the furthest runner → short carry → clearance).

#### 5.3.2 The score of a candidate

```
Q(a) = P(a) · V_ok(a) + (1 − P(a)) · aversion · V_lose(a)
```

- **P(a)**: probability the action works (we keep the ball / it goes in).
- **V_ok**: the value of the state if it works.
- **V_lose**: the value if it fails, usually negative (they may score).
- **aversion** (`_aversion`): risk attitude. 1.0 normally. It grows when we lead, more so late in the match (`AV_LEAD` 0.12 per goal, `AV_LATE` 0.40), and is clamped to 0.55–1.8, so a team that is ahead plays safer.

Nothing is hard-filtered except hopeless passes (race margin ≤ −3). Filtering everything risky and then clearing when nothing survived was our main source of turnovers before v6.

`_with_next` adds a small, discounted value for **what the receiver can do next** (a shot from there, or an open team-mate further up) to the top 5 candidates. This is how the search sees one pass ahead.

#### 5.3.3 Where P comes from

- **Passes: a race.** For a kick that reaches the target in `arrive` cycles, simulate the ball each cycle and ask how many cycles late the fastest opponent is (`_race_margin`). Margin → P through a table fitted on logged passes (`dev/calibrate.py`): margin 0, 1, 2, 3, 4, 5+ → **0.25, 0.33, 0.62, 0.78, 0.86, 0.91**. A lost race still gets a small P (down to 0.06).
- **Balls in behind and knock-ons: a full-path race.** Simulate the whole ball path; compare the first cycle our runner can reach it with the first cycle any opponent can (their keeper with his catch radius).
- **Dribbles and holds: by zone** (our third / midfield / their third): dribble 0.95 / 0.74 / 0.42, hold 0.97 / 0.87 / 0.62, scaled down when an opponent is close.
  - In their half, a dribble whose path a defender can reach within tackle range first is **exposed** and has its own probability, prior 0.55 × the zone value (v21). `Action.dribble` moves only ~0.74 m/cycle while a chasing defender moves 1.0, which is why runners were caught.
- **Shots: simulate the shot** (`_goal_p`). Is a field player on the path? How many cycles is the keeper late anywhere along it inside the box, or at the goal line? Keeper margin → P from a table fitted on **220 real on-target shots**: margin < 0 → 3 %, 0 → 10 %, 1 → 85 %, 2+ → 93 %. × 0.45 if a field player can block the path; reduced further beyond 18 m.
- **Online calibration (Bayesian).** Each player keeps a Beta posterior of P(kept) per action type and zone. The prior is the fitted table, worth 15 observations (`CAL_K`), updated from his own outcomes in this match. So the same code plays carefully against HELIOS and more boldly against a weak or static defence. A separate rule (`ADAPT`) raises the pass margin needed if recent passes keep failing.

#### 5.3.4 Where V comes from

- **V(have the ball at p)** = max( territory, 0.9 × xG(p) ).
  - territory = 0.04 + 0.62 × (how far up the pitch), capped at 0.45;
  - xG(p) = our own shot physics from p against the keeper (`_xg`).

  So no state is worth more than the goal it leads to. Near goal the value is driven by the real chance of scoring, and the search moves the ball toward better chances.
- **V(lose the ball at p)** = −0.05 anywhere in their half, ramping to about −0.97 at our own goal line (`V_LOSE_BASE` −0.05, `V_LOSE_OWN` −0.92). Measured from replays: after HELIOS wins the ball, they score 71 % of the time if it was in our third, 21 % in midfield, 30 % in their third.
- Passes add a little for space around the receiver (`W_SPACE`) and ground gained (`W_GAIN`).

#### 5.3.5 The candidates

| kind | what | where in the code |
|---|---|---|
| shot | 9 aim points across the goal; one touch now, or a 2–3 touch power shot (2.7 m/s) when nobody can challenge first | `_shots2`, `_goal_p` |
| direct / lead pass | to a team-mate, or into space ahead of him (4–14 m, a few angles) | `_direct_passes`, `_lead_passes` |
| through / ball in behind | into the space behind their last outfield line for a runner near the line | `_through_balls` |
| job pass | to the point the runner or link player is already running to | `_job_passes` |
| outlet | into the path of the team-mate furthest up | `_outlet` |
| cut-back, cross | from the byline back toward the penalty spot; from the wing into the box | `_cutback`, `_cross` |
| ring pass | to points 3 m around each team-mate (only if nothing else scores well) | `_ring_passes` |
| knock-on | one touch into space toward goal, then sprint onto it | `_knock_ons` |
| dribble | 5–8 m toward goal, longer drives with a clear lane, escapes away from the presser | `_dribbles` |
| hold | shield the ball one cycle (never in our own box: back-pass risk) | `_basics` |
| clearance | upfield and wide, when deep in our half | `_basics`, `_do_clear` |

Every candidate loop checks `decision_remaining_ms` and returns the best so far. Over 100 matches: CPU p99 30–35 ms per decision, under 20 % of the 75 s budget, 0 cut-offs.

### 5.4 Off the ball: one team plan

`_roles` builds the plan. Every process computes the same one.

1. **Chaser.** The fastest unmarked player by the shared estimator, with hysteresis (keep last cycle's chaser unless someone is 2+ cycles faster). Only one player chases, ever.
2. **Mode: attack or defend.** Attack if we have the ball, or we win the race to it, or the ball is moving forward for us. Defend if a shot is coming, or the loose ball is deep and theirs.
3. **Intercept?** Yes for a shot on our goal, a loose ball in our box, or a contested ball we can win. In our half, never chase a ball they already have (the holder's marker jockeys instead).
4. **Outlet.** While defending with the ball above x = 8, one player stays up as a target for the clearance.

**Attack roles** (`_attack_jobs`): the carrier plus three others.
- **safety** (rest defender): behind the ball, no higher than halfway, always goal-side of their deepest forward. This protects against counters.
- **run** (the player furthest up): just onside, in the lane furthest from defenders (`_run_point`).
- **link**: a short option ~12 m ahead and to the side with more room. When the ball is wide in their final third: the cut-back spot near the penalty spot (`_link_point`).

**Defence roles** (`_defense_man`): **goal-side man marking**, v8 onward.
- Every one of their field players near enough to matter is a task: a point between him (where he will be in 3 cycles) and the centre of our goal, `min(3.5 m, 30 % of his distance to goal)` from him.
- The holder's marker **jockeys** 1.2 m goal-side of the ball instead of diving in.
- A man too far away to matter becomes a **sweeper** task on the ball–goal line.
- When a shot is coming: one player on the shot line where he beats the ball (`_shot_meet`), one screening the cut-back, then press and near post.

**Assignment** (`_assign`): try all permutations (≤ 4! = 24, exact) of players to tasks and minimise the sum of weight × cycles to reach. Tie-breaks by uniform number keep every process identical. `_stick` keeps last cycle's roles unless the new plan is clearly cheaper, so players do not swap jobs every cycle.

**Moving** (`_follow` → `_go`): dash power depends on urgency (pressing, marking near our goal, the runner) and the stamina governor (§5.6).

### 5.5 Rules that shape the tactics

- **Offside marks** (`_update_marks`), the way the referee does it: when one of us touches the ball, every team-mate beyond the offside line max(0, ball x, their second-last player) is marked. A marked player is offside only if he then touches the ball. So a marked player never chases or receives a pass, and walks back onside. The ball carrier himself can never be offside, so his own dribbles are not clamped (a v12 fix).
- **Tackles** (`_tackle`): only in the forward arc (`tackle_back_dist = 0`). Only when the success probability ≥ 0.72 (0.85 in our box) and the expected gain is positive. Never in the referee's "dangerous tackle" geometry (holder nearer than the ball, in front, facing it), which would be a foul. Never within 9 m of our goal line (keeper back-pass risk). The tackle direction pushes the ball upfield.
- **Tactical foul** (v18, HELIOS's own tool): `foul=True` on a holder in our half, within 40 m of our goal, |y| < 18, outside our box, by a player with no card, when the foul probability ≥ 0.55. It stops a dangerous central attack; the referee calls about half (a free kick). Measured: GD +0.38 vs full at ~0.36 fouls and ~0.18 yellows per match, no reds.
- **Back-pass:** never hold or tackle in a way that lets our keeper catch a ball we kicked last in our box (indirect free kick in our box).

### 5.6 Stamina

- The server lowers a player's recovery **permanently for the half** once his stamina drops below 2400.
- The **governor** (`_power`): full dash above 4000; ramping down between 2700 and 4000; only "sustainable" power (≈ 45 × recovery) below 2700.
- **Hard rules** (v16): `Action.intercept` always sprints, so below 2600 the chaser *walks* to the meeting point instead, and critical runs stop.
- Result: 0 of 240 player-matches vs full ended with lost recovery, against 12 of 96 before.

### 5.7 Coordination without talking: why it works

Every process has the same full-state world and runs the same deterministic code (same estimator, same tie-breaks, same hysteresis on the previous plan). So all four reach the same chaser, the same roles and the same offside marks without exchanging a word.

The one thing to never do: mix the proxy's own `intercept_table.self_reach_steps` (a detailed model) with team-mates' `ball_reach_steps` (a simpler one). Two players would then both think they are the chaser. That was the cause of v0a's double-chasing.

---

## 6. How we decide what is better

**The problem.** Matches cannot be repeated (no simulator seed), and per-match GD has a standard deviation of about 1.4 goals. One match says almost nothing. Atul's 188 single-match rounds produced no measurable gain for exactly this reason.

**The method (A/B test).**
1. Play N matches of the candidate (B) and of the current agent (A) against the same opponent, alternating sides (`dev/batch.py run`).
2. Mean GD and its standard error SE = sd / √N for each. With sd 1.4: N=36 → SE ≈ 0.23, N=100 → SE ≈ 0.14.
3. Δ = mean_B − mean_A, SE_Δ = √(SE_A² + SE_B²). Adopt B only if **Δ ≥ 2·SE_Δ** (≈ 95 % confidence) vs full at N ≈ 100, and B is **not worse** (Δ > −2·SE) vs starter and Agent2. `dev/batch.py compare` prints this verdict.

**Lessons learned the hard way.**
- **Winner's curse:** screening many ideas at N = 36, a few always look like +0.5 to +0.8 by chance. Every one of them shrank to |Δ| ≤ 0.2 when re-run. Screen at N = 36 only to kill bad ideas; confirm at N ≈ 100.
- **Interleave the control:** separate v21 control batches on different days ranged from −1.86 to −2.53. Run the current agent in alternating blocks within the same queue as the candidate.
- **Fix measured defects even at no GD gain:** v16 (stamina) was kept because it removed a measured mechanical problem at no cost.

**Diagnosis** comes from replays: possession spells, how each goal developed, shot calibration, breakaway replays (`dev/analyze.py`, `goalseq.py`, `attack.py`, `rcgstats.py`).

---

## 7. Everything we tried

**Adopted** (in v21): shared estimator; measured values; calibrated + online P; soft search; goal-side man marking; offside marks; stamina governor + hard rules; balls in behind; power shots; xG value; no carrier offside clamp; tactical fouls; knock-ons; exposed-dribble posterior.

**Rejected** (neutral or worse against full, N = 24–100; details and numbers in `dev/RESULTS.md`):

| area | ideas tried |
|---|---|
| defence shape | zonal defence, fixed sweeper, lane marking (`LANE_W`, worse), tight box marking (`BOX_TIGHT`), cut-back guard / screen, double team, second chaser, role hysteresis, defensive formation learned from HELIOS replays (much worse), pass-target prediction marking (`PRED_MARK`), shot-line markers (`SHOTLINE`), offside trap (`OTRAP`), ball-trap point (`TRAP`), shot-line blocking near goal (`DEF_BLOCK`, v23) |
| pressing | presser lead, counter-press, loose-ball press margin (`CONTEST_M`: +0.70 at N=36 → +0.17 at N=100), lower tackle thresholds, chasing their ball |
| ball security | own wide clearance (`SAFE_CLEAR`), no inward passes in our third, contested-ball defend mode, outward tackles |
| attack shape | open-space support (v9), CYRUS-style unmarking (`UNMARK`), learned attacking shape, two strikers, second rest defender, all-in attack, onside breakaway run, pass-reachable support (`SUPPORT`, v23), rest defender pushed up (`SUP_REST`, v23, worse) |
| on the ball | self-passes, knock-and-run, finer candidate sampling, 12-direction knock-ons, short dribbles, 2-ply action chains (`CHAIN2`), imitation ranker trained on HELIOS's choices (much worse), pass-execution variants (`PASS_LATE`, `STOP_SPEED`) |
| shooting | open-angle long shots (worse), corner-away-from-keeper one-touch (`SHOT_CORNER`, v23, worse), last-resort shot (`LAST_SHOT`, v23, neutral), consistent xG (`XG_SIM`, fewer goals) |
| value model | possession / hybrid value (worse), values learned from 364 replays |
| tuning | 15+ one-knob screens on fouls, pressing, marking, stamina and risk: none better than the tuned values |
| Atul's 27 Oct version (`head`) | −0.23 ± 0.26: half the goals scored |

**The pattern:** after ~80 arms, single changes to v21 move GD by at most ~0.2 goals a match, below what 100-match tests can resolve. Off-ball repositioning in particular does not pay against HELIOS, which wins the ball back too fast for better positions to matter.

---

## 8. Where we are and what is next

**Submit v21.** `src/student/agent.py` is v21. Final checks:

```bash
.venv/bin/python dev/bench.py src/student/agent.py -n 1500   # "0 failures"
.venv/bin/python dev/make_submission.py                       # needs Python 3.11; writes submission/
```

Then upload `submission/agent.py` and `submission/report.txt` to Gradescope and check what was uploaded.

**Known weaknesses.**
- Against HELIOS we still lose every match: ~0.7 goals for, ~2.8 against.
- About half the goals against follow our own touch in our third: clearances and passes out of defence that HELIOS wins back.
- The value of having the ball near goal (`_xg`) is more optimistic than the real shot model (`_goal_p`). Byline spots beside the post look like near-certain goals, so a carrier sometimes dribbles toward the corner and never shoots. Making them agree (`XG_SIM`) scored fewer goals, which suggests the shot model itself is too pessimistic.

**Ideas for Phase 2 (tournament).**
- Measure candidates against the zoo (`dev/snapshots/v0a_atul_head`, `v1`, `v8`, `v10`, `p3d:Plan3D`) as well as full: student teams play more like these than like HELIOS. The neutral v23 switches (`LAST_SHOT`, `SUPPORT`, `DEF_BLOCK`) are untested there.
- Recalibrate the shot model on more shots, then retry `XG_SIM`.
- Own-third ball security: decisions after winning the ball in our third.

**Running things yourself.** See `handover.md` §4 for all commands. The essentials:

```bash
.venv/bin/python a3.py match V21 FULL --left dev/snapshots/v21/agent.py --right full -p 6000   # one match
.venv/bin/python a3.py watch                                                                  # replay
.venv/bin/python dev/batch.py run --tag t_full --cand <agent.py> --opp full -n 36 -j 4 --no-trace
.venv/bin/python dev/batch.py compare t_full s23_ctl_full
```

---

## 9. Glossary

| term | meaning |
|---|---|
| GD, GF, GA | goal difference, goals for, goals against (per match) |
| SE | standard error of a mean: sd / √N |
| arm | one version being tested in an A/B batch |
| full / HELIOS | the strong TA reference team (`--right full`) |
| starter, Agent2 | the weaker TA bots |
| zoo | our own older versions with different styles, used as tournament-like opponents |
| snapshot | a frozen, complete `agent.py` in `dev/snapshots/<name>/` |
| variant | a snapshot with some `P` values overridden (`dev/variant.py`) |
| switch | a `P` entry that turns a feature on or off, so it can be A/B-tested |
| P dict | the table of every tunable at the top of `agent.py` |
| race margin | how many cycles the fastest opponent is late to the ball's path; larger = safer |
| xG | expected goals: probability that a shot from a spot scores |
| V_ok, V_lose, Q | value if an action works, value if it fails, expected value of the action |
| aversion | risk multiplier on losses; higher when leading late |
| chaser | the one player sent to the ball |
| offside mark | a team-mate beyond the line at our touch; offside only if he then touches the ball |
| rcg / trace | the server's replay file (`logs/`) / our per-decision log (`runlogs/trace/`) |
| cut-off, benched | a decision over 1 s wall; 5 cut-offs bench the player for the match |
