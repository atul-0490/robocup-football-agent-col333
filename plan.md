# COL333 A3: Football Agent Strategy Plan

> **Status:** agreed strategy, approved 2026-10-22. Same day it was merged with Atul's pushed work (commits `93e12eb`…`e86e629`); see **§0b**. Implementation follows the **§12 execution checklist**. Current state and next actions are in `handover.md`.

**TL;DR: decisions in force**

1. **Start from Atul's code.** v0a is `src/student/agent.py`; v0b is `analysis/agent.round188.py`.
   - First measure both properly: ≥30 matches against `full`.
   - Then build a clean v1: his primitives, without the cycle-specific patches (§0b).
2. **Target architecture (§4):**
   - one shared deterministic reach estimator, feeding a single chaser and the role assignment;
   - a full-tail ball race that includes tackle reach;
   - an expectiminimax chain search, depth 2–3, anytime;
   - counter-attacks behind `full`'s lone CB;
   - evidence-backed defence: cutback screen, shot-meet, press/jockey, lane marks;
   - rule-aware play: mark-then-touch offside, foul-free tackles, no back-passes.
3. **Process (§5.4–§5.6):**
   - every change passes a batch A/B gate: ≥30 matches, adopt only if Δ ≥ 2·SE;
   - **never decide on one match**;
   - log every result in `dev/RESULTS.md`.
4. **Safety (§1, §10):**
   - never raise, and never catch `BaseException`;
   - stay well inside the budget;
   - use only the exposed API;
   - Python 3.11.
5. **Mechanics reference:** `game-api.md` (Atul's, checked against the server source) plus §2.1b.
> Workflow, as in A2: work on a personal branch. Dev-only files go in `dev/` and are never submitted. Keep a running results log in `dev/RESULTS.md`, which feeds the report and handovers.

---

## 0. Context

- **Task.** Write `src/student/agent.py` with class `Agent1`. It controls 4 outfield players in RoboCup 2D, 5-a-side, using rcssserver 19 and the CLS proxy 1.1.3 (py2d fork). The goalie, set plays, kick-offs and penalties run automatically. Submit `agent.py` and `report.txt` to Gradescope.
- **Grading is relative.**
  - **Fixed (~70%):** `num_agents × k` matches against TA bots. One of them is given to us: `full`, the HELIOS reference.
  - **Tournament (~30%):** group round-robin (3/1/0 points), then a 32-team knockout, each tie best-of-3.
  - **Tie-break order:** goal difference (GD) > goals for > fewer yellows (a red counts as 2.5) > fewer fouls > coin toss.
- **Deadlines.**
  - Phase 1 (fixed evaluation): **Thu 29 Oct 2026, 17:00**. Silent period from Wed 28 Oct. Late submission costs 10% per day, maximum 2 days.
  - Phase 2 (tournament): early November, no late days. Results from Phase 1 are shown to us before it.
- **Current state** (after pulling Atul's work on 2026-10-22):
  - `src/student/agent.py` holds **Atul's one-step-search agent** (2059 lines). The latest loop build is archived as `analysis/agent.round188.py` (2820 lines).
  - His replay-analysis loop, notes and `analysis/summarize.py` are in `analysis/`.
  - **His results against `full` are a loss in every logged round** (§0b).
  - His machine has a working environment (`.venv`).
  - **This machine is still not set up:**
    - System Python is 3.12, with no grpc and no pyrusgeom.
    - No binaries and no protobuf stubs.
  - Machine: 20 cores, 31 GB RAM.
- **Goal, in priority order:**
  1. **Never self-destruct:** no timeouts, exceptions, cards or bench-outs.
  2. **Beat `full` by a clear margin.**
  3. **Be robust against the variety of student bots.**

---

## 0b. Atul's work, the comparison, and the combined strategy

### What he built (commits `93e12eb` → `e86e629`)

- **A complete one-step-search agent.** `Q(a) = P·V_ok + (1−P)·aversion·V_bad`, scored over:
  - shots;
  - passes: direct, lead, ring, outlet, "job" passes, cutback, cross, push;
  - dribbles, hold and clear.

  Its supporting machinery:

  | Part | Method |
  |---|---|
  | P from a race margin | player-motion simulator `_cycles` |
  | "Stoppable" pass timing (the ball arrives at ≤1.1 m/cycle) | `_arrive` |
  | Keeper-aware shot simulation using the real one-step speed | `_shot_late` via `calc_max_velocity` |
  | Role assignment by permutation, with hysteresis | `_assign`, `_stick` |
  | Defence tasks: shot-meet, cutback screen, press, post | `_defense_tasks` and helpers |
  | Tackle EV | `_tackle` |
  | Stamina-aware dash power | `_power` |
  | Score- and time-aware risk | `_aversion` |
  | Online risk adaptation from pass failures | `_observe`, `_adj` |
  | Commitment to multi-step kicks | — |
  | Top-level try/except | — |
- **An automated LLM replay-analysis loop:** 188 rounds, **one match and one patch per round**. It produced notes, an API audit, and `analysis/summarize.py` (rcg + traces → per-match summary).

### What the evidence says

Tallied from his `analysis/MILESTONES.md`, 183 logged rounds:

| Opponent | W / D / L | Mean GD | Trend over the rounds (mean GD by quarter) |
|---|---|---|---|
| `full` | **0 / 0 / 183** | **−5.7** (sd 1.0; best −2) | −5.6, −5.5, −5.9, −5.7, −6.3: **no improvement** |
| `Agent2` | 154 / 29 / 0 | +2.2 | +3.9 in the first quarter, then about +1.7: **got worse** |

- **The round-0 baseline was already 1–6 against `full` and 5–0 against `Agent2`.** After 188 patches, neither result is better.
- **Latest match (MINE 0–7 FULL):**
  - possession 239 vs 789 cycles;
  - our 31 touches gave 8 turnovers and 0 shots;
  - **70 cycles with 2+ of our players intercepting the same ball**;
  - CPU peaked at 124 ms, and **73.8 of 75 s were left unused**.

### Why the loop plateaued

1. **It decided on one match at a time.** GD per match has sd ≈ 1.0 against `full` (≈1.8 against Agent2), so each "improvement" was mostly noise.
2. **The patches are hyper-specific**, for example "between x 20 and 24, |y| 4–6, opponent 1.5–2 m away → dribble 4 m":
   - there are 24 cycle-cited rules in `agent.py` and 108 in `round188`;
   - this is the hard-coding the PDF warns against, and it is hard to justify in `report.txt`.
3. **Structural problems were never touched:**
   - `_squad` mixes the proxy's detailed `self_reach_steps` with teammates' simpler `ball_reach_steps`, so players disagree about who chases (the 70 double-chases);
   - the search is 1-ply;
   - the race model stops at `arrive`, with no ball tail and no tackle reach;
   - motion constants are hard-coded (accel 0.62; the server's is 0.6);
   - 98% of the budget goes unused.

### Whose approach is better, by dimension

| Dimension | Atul (implemented) | Ours (plan) | What we take |
|---|---|---|---|
| Working code and environment | ✅ runs, crash-safe, cheap | ❌ none yet | **His:** start from it |
| Replay-based diagnosis | ✅ cutback goals, shooting pocket, shape, stamina | ❌ none | **His** |
| Search | 1-ply plus a heuristic next-step value | depth 2–3 chain search, anytime | **Ours**, built by extending his `_search` |
| Physics and race model | good motion sim and stoppable passes; race only up to `arrive` | full ball tail plus tackle reach; pitch control | **Combine:** his `_cycles`/`_arrive` with our full tail; constants from `server_params` |
| Coordination | permutation assignment plus hysteresis, but an inconsistent chaser estimate | the same idea with one shared estimator | **Ours**, applied as a fix to his `_assign`/`_stick` |
| Defence | shot-meet, cutback screen, press, posts | press/cover/mark/shot-block, CF marking, jockey, counter-press | **Combine:** his cutback screen is backed by evidence (5 of 6 Helios goals were cutbacks); add our lane marks, jockey and counter-press |
| Attack | run/link/safety jobs; almost never reaches the 35–45 m shooting pocket | counter mode X1 behind the lone CB; pitch-control support; through balls | **Ours:** it targets his biggest measured failure |
| Shots | keeper-aware one-step simulation, 7 targets | ~19-target scan plus kick-type choice | **Combine** |
| Rules | back-pass guard; offside via the line only | mark-then-touch offside tracking; foul-free tackle geometry | **Ours**, plus his audit facts (below) |
| Adaptivity | score/time aversion; online `_adj` | Phase 2 | **His:** keep it, but tune it and switch it off in A/B baselines |
| Budget | ~1.6% used | pacing plus deeper search | **Ours:** use the headroom |
| Process | one match per patch, LLM analysts | ≥30-match A/B with SE, paired seeds, local-search tuning, league | **Ours** |
| Tooling | `summarize.py`, notes | batch runner, `validate_model`, `tune`, `league` | **Combine:** `dev/analyze.py` calls his `summarize.py` |

### Verdict

Neither approach wins on its own. **His code and findings are the best starting material; our architecture and evaluation process are the better strategy.** The combined plan:

1. **Freeze his work as baselines:**
   - `dev/snapshots/v0a_atul_head/agent.py`, the current `src/student/agent.py`;
   - `dev/snapshots/v0b_atul_r188/agent.py`, from `analysis/agent.round188.py`.

   Measure both with the batch runner (≥30 matches vs `full`, ≥20 vs Agent2). These are the first statistically meaningful numbers for his agent.
2. **Build v1:** his engine with the cycle-specific patches stripped and the primitives kept. A/B it against v0a/v0b.
   - Parity is expected, because the patches are mostly noise.
   - Any patch family that proves itself in A/B comes back as a *general* rule.
3. **Apply our S/A items on top of v1**, each through the A/B gate, starting with the fixes for his measured failures:
   1. One shared reach estimator for the chaser and the roles (aimed at the 70 double-chases).
   2. Counter mode X1, plus runs behind the lone CB (to get the ball into the shooting pocket).
   3. Full-tail race with tackle reach, and P calibrated from logs (aimed at 8 turnovers in 31 touches).
   4. Defence: keep the cutback screen and shot-meet; add jockey, lane marks and counter-press.
   5. Depth-2/3 chain search, using the unused budget.
4. **Retire the LLM loop as a decision-maker.** Replay analysis stays as a diagnostic tool, but every change must pass the batch A/B gate (§5.4).

### Code reuse map (from `src/student/agent.py`)

| Action | Functions |
|---|---|
| **Keep** (after a quick read) | `_lane_taken`, `_segment_dist`, `_clamp`, `_in_pitch`, `_launch`, `_min_ball_cycles`, `_keeper_pass`, `_incoming`, `_rel`, `_wrap`, `_field`, the try/except wrappers, the `_commit` mechanism, the "lower unum keeps a doubly-kickable ball" rule |
| **Port with fixes** | see the list below |
| **Drop unless an A/B test proves it** | every branch whose comment cites a single cycle: `_carry12`, `_release_36`, `_step_aside`, the x/y-banded pass/dribble special cases, and the hard-coded bonuses in `_score_pass`, `_dribbles` and `_shots` |
| **Reuse tooling** | `analysis/summarize.py`, called from `dev/analyze.py`; the facts in `analysis/notes/api-audit.md` (merged below) |

Port with fixes:
- `_cycles`: take constants from `server_params` (accel = `max_dash_power·dash_power_rate·effort`, vmax = `player_speed_max`); add a tackle-reach option.
- `_arrive`: keep the stoppable rule and make its 1.1 threshold tunable.
- `_race_margin`: follow the whole tail until the ball stops or leaves the pitch, and use opponents' tackle reach.
- `_shot_late` and `_shots`: more targets, plus the kick-type choice.
- `_assign` and `_stick`: one shared estimator instead of `_squad`.
- `_defense_tasks`, `_shot_meet`, `_cutback_mark`: add lane marks and jockey.
- `_tackle`: forward arc only, plus foul-free geometry.
- `_power`: tie it to roles.
- `_aversion` and `_observe`: make them tunable.

### Facts from his API audit that update this plan

Verified against rcssserver 19 source; confirm on Day 0.

- **Tackle geometry:** `tackle_back_dist = 0` and `max_back_tackle_power = 0`.
  - A ball behind the body cannot be tackled.
  - Tackle power falls linearly to 0 toward ±180°.
  - So tackle within about ±60° of the body, and turn first if needed. This contradicts the `interface.py` docstring and replaces §2.1's "2× ahead vs back".
- **`foul=True`:**
  - It is a foul only if an opponent can already kick.
  - Contact is still a roll under `foul_exponent` 10; it does not always connect.
  - A seen foul is an **indirect** free kick only inside the fouling side's own penalty area, and **direct** elsewhere.
  - A second yellow sends the player off.
- **`home_position`** uses the starter rectangles (unums 3/4/5 read slots 7/8/11), clamped to `offside_line_x − 1`.
- **The own-half offside floor is confirmed:** the second defender is seeded at 0.
- **`neck_direction` does not exist**; `face_direction` does.
- **Housekeeping:**
  - `scripts/sample_{coach,player,trainer}` were committed as dangling symlinks.
  - 742 summary files are in git. Keep new outputs in a gitignored `dev/` path.

### Proposed split for the pair

- **Atul**, who has a working environment and replay tooling:
  - eval infrastructure: batch runner, v0a/v0b baselines, `summarize.py` integration, calibration logs;
  - then defence.
- **Parth:** the on-ball engine (shared estimator, full-tail race, counter mode, chain search), then attack support.
- **Both:** A/B gate reviews and `report.txt`.

---

## 1. Hard constraints (failure means exclusion or a lost match)

| Rule | Source | What we do |
|---|---|---|
| Submit only `agent.py` (final logic in `Agent1`) and `report.txt` (≤2 pages, 11-pt Arial, first line = names + entry numbers). | PDF | Everything lives in one file. Harnesses go in `dev/`. |
| Use only the exposed API: `Action.*`, `Tools.*`, `agent.wm`, `agent.budget`, `agent.server_params`, `agent.memory`, `note()`. | `interface.py` | `AgentView.__getattr__` silently passes through `agent.player_types`, `agent.strategy`, `agent.add_action`, … **Do not use them**, because manual review rejects anything outside the API. `player_types=1`, so `server_params` covers all physics. |
| Standard Python only. scipy is banned. The sandbox blocks threading, multiprocessing, ctypes, pickle, inspect, gc, importlib, file writes and network. | PDF, `runtime.py` | Import only `math`, `time`, `heapq`, `itertools`, `collections`, `functools`. No numpy (the PDF says standard Python, and it is slow on tiny arrays). |
| CPU budget of 75 s per player per match, including import and `__init__`. 1 s wall-clock cap per decision. 5 cut-offs bench the player. Over 1.5 s disconnects. An exhausted budget means the player idles. | PDF, `runtime.py` | Anytime search, pacing and hard margins (§4.8). Module import must stay lightweight. |
| `BudgetExceeded` is a `BaseException`. Catching it is "heavily penalized". | `runtime.py` | Catch only `except Exception`. |
| **Any traceback in a team's stdout marks the match INVALID** (`a3.py::_result`). Student exceptions are logged with `exc_info=True` to a console handler at INFO level. | `a3.py`, `play_on_decision_maker.py`, `server.py` | Our code must never raise. Wrap `on_ball` and `off_ball` in a top-level `try/except Exception` with fallbacks. |
| If every emitted action fails, no command is sent. The first successful body action counts. `kick()` never fails: it shields the ball instead. | `interface.py` | Always end with a fallback: `hold`/`clear` on the ball, `go_to_point(home)` off it. |
| The grader runs Python **3.11**. This machine has 3.12. | README, `doctor` | Develop and test in a 3.11 env. Avoid 3.12-only syntax. |
| Use "algorithms covered in class" (syllabus: search, adversarial search, CSP, probabilistic reasoning, MDP, RL). Fundamentally different methods may not be graded. Hard-coding is discouraged. | PDF, L01 | Formal model, search and evaluation. Tuning uses local search. No neural nets, no deep RL. |
| No communication. Full state, so the world is exact. The only noise is `kick_rand=0.1`. | `interface.py`, `base.conf` | Coordination works by every player computing **the same deterministic team plan**. |

**Helper audit** (from reading the source; confirm with a probe on Day 0). Any exception voids the match, so:

- `agent.memory` is a **`Memory` object, not a dict**, so `agent.memory["k"]` raises. Keep persistent state on `self`.
- `Tools.predict_opponent_reach_step`: the real signature is `(agent, opp, ball_pos, ball_vel, move_angle, receive_point, max_cycle, description)`. The 5-argument form in the docstring raises `TypeError`.
- `Tools.get_opponent_nearest_to(agent, Vector2D)` builds `Vector2D(point.x, point.y)` from **methods**, so it breaks. Use `Tools.nearest_to(players, point)`.
- `Tools.get_dash_power_to_keep_speed` indexes `player_types[wm.self.id]` (the proxy object id, not the type id). **Day 0:** it did not raise, because `wm.self.id` is 0, which is also the only type id. It is still fragile; don't use it.
- **Day 0, new:** `Tools.get_opponents_from_ball` drops the opponent whose uniform number equals *ours* (it filters on `wm.self.uniform_number`), so it returns 4 of 5. `opp.card` raises `AttributeError`.
- `inertia_final_point` and `predict_player_turn_cycle` need a `PlayerType`, which we cannot legally obtain. Reimplement them from `server_params`.
- `get_*_from_*` helpers deepcopy protobufs, which is slow inside loops.

**Conclusion: use our own physics.** Any helper we do call is wrapped.

---

## 2. The game we are playing

### 2.1 Simulator facts

**Verified on Day 0** (2026-10-22, `server_params` dumped via `note()`; full table in `dev/RESULTS.md` A3.1).

- **Pitch:** 105 × 68. Goal width 14.02, so posts at y = ±7.01. Their box is x > 36 and |y| < 20.16. We always attack +x.
- **Ball:** maximum 3.0 m/cycle, decay 0.94, so at most 50 m of travel. A full-speed 20 m pass takes about 9 cycles. Kickable radius is 1.085 m (margin 0.7 + player 0.3 + ball 0.085). `ball_accel_max` 2.7.
- **Player:** dash acceleration **0.6** per cycle at power 100 (`dash_power_rate` 0.006 × effort 1.0; Atul's 0.62 is wrong), `player_speed_max` 1.05 (`real_speed_max` 1.0), decay 0.4. `min_dash_power` = 0, so moving backwards means a dash at an angle (`back_dash_rate` 0.7, `side_dash_rate` 0.4). The maximum turn is 180°/(1+5·speed), roughly 30°/cycle at full speed.
- **Stamina:** maximum 8000, +45 per cycle, a full dash costs 100 per cycle. Below 30%, `recovery` decays for the rest of the half, and `effort` drops (min 0.6) until stamina is above 60%. **`stamina_capacity` = 130 600** in total: once it is spent, stamina no longer recovers (track `wm.self.stamina_capacity`).
- **Tackle:**
  - Reach is about 2 m ahead and 1.25 m wide, and **0 behind** (`tackle_back_dist = 0`). The player freezes for about 10 cycles.
  - Power falls to **0 at ±180°** (`max_back_tackle_power = 0`), so only forward-arc tackles move the ball (§0b).
  - With `foul=True`, contact is a roll under `foul_exponent`. A seen foul gives a free kick (direct, or indirect in the fouling side's box), plus a yellow only under the §2.1b geometry.
  - **Measured (FoulProbe vs `full`, `dev/RESULTS.md` A3.6):** in range, 6/6 foul tackles charged the holder (frozen 5 cycles); 4/6 were called (direct free kick); 1 yellow, the only one where the holder was nearer than the ball and we faced it. Attempts at `tackle_probability` = 0 (dist > 2 m) are always TACKLE_FAULT, which freezes us 10 cycles.
- **Match:** 1500 cycles (2 × 750). We are called only in PlayOn, about 1110 decisions per player per match.
- **`wm.cycle`** equals the rcg `show` cycle of the same state (no lag) and never repeats between our decisions; the clock stops during restarts.
- **Timing:** `synch_mode` is on, so **thinking costs no game time**.
- **Not repeatable:** there is no `server::random_seed` in rcssserver 19 (rejected as unknown), and the simulator seed is time-based. The same config gave 0–7 and 6–0. **The server, not the command line, picks which team is left.**

### 2.1b Rule mechanics that matter

Read from rcssserver `referee.cpp`. Confirm each with the Day-0 probes.

- **Offside is a mark-then-touch rule.**
  - **Marking:** at every kick, tackle or touch, the kicker's teammates with `x > max(0, 2nd-last opponent x, ball x)` are marked. The 0 floor is the own-half exception the PDF states; verify it.
  - **Call:** offside is called **only if a marked player later kicks or tackles the ball**, or fails a kick or tackle within 2.5 m of it. The distance-only check is disabled in the code.
  - **Clearing:** marks clear on the next kick or touch by an unmarked player, or on any mode other than PlayOn. Goal kicks, kick-ins and corners never mark.
  - **What follows:**
    1. Track marks ourselves. **A marked teammate must never chase or touch the ball** until the marks clear, so leave it to an unmarked mate.
    2. Pass only to receivers unmarked at kick time.
    3. Standing offside without touching the ball is free, so decoy runs are possible.
    4. An opponent marked at their kick can be ignored for that ball: if he touches it, we get a free kick.
- **Fouls.**
  - **Normal tackle (`foul=False`)** is called a foul with p = `foul_detect_probability` (0.5) only if **all** of these hold for the ball-holding opponent:
    - he is kickable;
    - he dashed;
    - he is **nearer to us than the ball** is;
    - he is in front of us, within body widths;
    - he faces the ball.
  - That foul gives a free kick (indirect if in their box), and no card because `red_card_probability = 0`. **Foul-free rule: tackle when the ball is nearer to us than the holder, or the geometry fails.**
  - **Professional foul (`foul=True`):**
    - The opponent is always charged (frozen briefly).
    - It is detected with p = 0.5, which gives a free kick, plus a **yellow only if the same geometry holds**.
    - Inside our box it gives an indirect free kick in the box.
    - Two yellows send the player off.
- **Back-pass:** if our keeper catches a ball whose last kicker was our teammate, the opponent gets an **indirect free kick in our box**. Never play, clear or tackle toward our own keeper or goal area.
- **Catch fault:** a catch outside the box gives a direct free kick (the keeper's own logic).
- **Free kicks after fouls:** direct, or indirect if inside the box.
- **Fouls and cards are tie-breaks 3 and 4.**
- **Day-0 confirmations** (`dev/RESULTS.md` A3.5–A3.6):
  - Normal tackles *are* called as fouls in this server: `full` commits about 1–3 per match, sometimes with a yellow. That gives us free kicks, and the same will happen to our tackles unless the geometry is foul-free.
  - The `foul=True` card geometry matches the rule above: the only card in 6 connected foul tackles came when the holder was nearer than the ball.
  - **Back-pass happens to v0a:** 1 conceded in 2 batch smoke-test matches, so the guard in `_keeper_pass` is not enough on its own (tackles and clearances count too).
  - Offside calls against starter-style passing: about 1 per match.
  - The offside 0-floor (own-half exception) has not been tested directly yet; it needs a scripted pass.

### 2.2 What 5v5 on a full-size pitch implies

- There is huge space. Dribbles, self-passes and through balls behind a lone defender lead to 1v1s against the keeper, and these decide matches. Counter-attacks are lethal.
- Most of the GD comes from shot quality against `helios_goalie` and from **where we lose the ball**.
- Winning the ball back is a **race**, so prediction and assignment quality matter.
- Both keepers run the same code. The keeper is not a differentiator; shot selection is.

### 2.3 `full` (HELIOS reference): behaviour, measured shape and exploit plan

**Behaviour** (`src/decision_makers`, `src/behaviors`):

- **On the ball:** the C++ `HeliosOffensivePlanner` chain search (passes, dribbles, shots, crosses) plus an automatic shoot. **Strong attack.**
- **Off the ball:**
  - Tackles when p ≥ 0.8.
  - Intercepts only if its reach steps ≤ 3, or if it is fastest and reach steps < the opponent's + 3.
  - One `Bhv_Block` player runs onto the dribble path toward its own goal.
  - The rest go to Delaunay formation slots.
  - Nobody marks passing lanes, and at most 2 players engage the ball.

**Formation samples** from `src/formations/4-3-3-5aside/*.conf`, converted to our frame (we attack +x):

| Ball | Their #2 (CB) | Their #3/#4 | Their #5 (CF) |
|---|---|---|---|
| Centre (0,0) | (+15.5, +5.4) | (−2.8, ±10.8) | (−9.4, +3.1) |
| Their attack, ball ≈ (−43, 0) | **(−1, +6)**: at halfway | (−36, ±6) | (−41, +2) |
| Their defence, ball ≈ (+38, 0) | (+42, +1) | (+40, ±6.6) | (+23.5, 0) |

**Exploits against `full`.** All are parametrised and tuned against a mix of opponents, to avoid overfitting.

- **X1, counter-attack mode.** When they attack, only their CB stays back, and he sits at halfway.
  - When we win the ball in our half, play immediately into the space behind him: a long pass or self-pass to a runner.
  - **Offside:** a runner at x ≤ max(0, CB.x, ball.x) at the moment of the kick is onside, so with their CB in our half, a runner at halfway is legal.
  - The result is a 1v1 against the keeper.
- **X2, outlet forward.** Optionally keep one forward near halfway (onside) while defending deep. That defends their 3 attackers with 3 + keeper. This is a tunable on/off.
- **X3, mark their CF.** Their CF lingers at about x = −9 even while we attack, so our rest defender must mark him, not just hold a zone.
- **X4, beat the blocker.** Their blocker runs to our path toward goal, so dribble diagonally, go wide, or play quick one-twos.
- **X5, safe dribbling distance.** They only tackle at p ≥ 0.8, so keep about 1.5–2 m clear of a defender's front when dribbling.
- **X6, defend the box against 3 attackers.** In the box their 3 attackers face our defenders. We need pressure on the holder, lane marking and shot-blocks; chasing the ball alone will lose.

**Other bots.**
- StarterAgent: several players chase one ball; the pass target is max x; it shoots from 25 m and ignores the keeper; it never creates.
- `Agent2` is static, which makes it a free shooting drill against an active keeper.

### 2.4 Where relative grading is won (meta)

- **What classmates will likely do.**
  - Most: fix the duplicate chasing, improve pass scoring, add keeper-aware shots and simple marking.
  - Some: attempt minimax or MCTS and hit timeouts.
  - Many: lose matches to exceptions, bench-outs or offsides.
- **Our edges:**
  1. Zero-failure robustness.
  2. Decisions **measured and tuned over hundreds of matches**, not eyeballed.
  3. Exploits against `full` (§2.3).
  4. Counter-attacks.
  5. Tie-break hygiene.
- **Tournament.**
  - Groups rank by points and then GD, so **keep attacking against weak teams** for GD.
  - The knockout is best-of-3, so lower variance when ahead (§4.7).

---

## 3. Approach catalogue and ranking

### 3.1 What exists (published RoboCup 2D methods) and whether we can use it

| Approach (origin) | Core idea | Course link | Use here? |
|---|---|---|---|
| **Action-chain search + field evaluator** (HELIOS / agent2d) | Best-first search over pass/dribble/shoot sequences. Value is ball x + max(0, 40 − distance to goal). | Game-tree / best-first search | **Yes, the core of our on-ball engine** |
| **MAXQ-OP online MDP planning** (WrightEagle, 6× champion) | Hierarchical MDP decomposition, with forward search per subtask under a time limit | MDP + search | **Partly:** hierarchical subtask values |
| **Gliders2d ladder / HBEC** (2016 champion) | Over agent2d: pressing 3→13 by zone (+1.3 GD), evaluator tweak (+0.3), Voronoi attacking positions (+0.8), deeper formations (+0.8), riskier passes (+1.0). **Total +4.2 GD.** v2 added blocking, offside trap and tackling. | Local search / GA tuning | **Yes:** cheap tweaks plus a tuning loop |
| **SBSP / DPRE** (FC Portugal 2000) | Situation-based formations and dynamic role exchange | Assignment | **Yes** |
| **SPAR** (CMUnited '98–'99) | Positioning by attraction and repulsion | Utility maximisation | **Yes**, in the support utility |
| **Ball-block, lane marking, intersection marking, shot-block, unmarking** (Cyrus, Austras2D, Damavand) | Defensive roles and attack support | Utility / 1-ply adversarial | **Yes** |
| **Hungarian assignment** (RobôCIn 2023) | Optimal player-to-role matching | CSP / assignment | **Yes** (4! = 24, brute force is exact) |
| **Goal-mouth shot scan** (Austras 24 points; Damavand largest safe region) | Score goal targets against keeper and defender reach | Probabilistic evaluation | **Yes, core** |
| **Pitch control / dominant region** (football analytics, Voronoi-in-time) | Earliest arrival time per grid cell for each team, giving a control probability | Utility / probabilistic | **Yes**, a shared per-cycle primitive |
| Delaunay formations (HELIOS) | Ball → slot interpolation | n/a | Light version (our own parametric form; scipy is banned) |
| MCTS / UCT | Rollouts over a forward model | Adversarial search | Stretch goal only |
| Neural nets, RL skills (Brainstormers), ML prediction (Cyrus) | Learned skills and predictions | Learning | **No** |

### 3.2 The core difficulty the PDF names: a 4-player joint action space

- **Naive:** |A|⁴ joint actions, times their |A|⁴ replies per ply. **Infeasible (X).**
- **Ours (S): factorise.** This is the main idea for the report.
  1. At most one player is on the ball. **Only the holder searches**, over ball actions: an expectiminimax chain search. Other players' movement is folded into reach and race predictions.
  2. The off-ball joint action is an **assignment of roles to players**. This is a small CSP or optimisation over 24 permutations, **solved identically by every player**: centralised plan, decentralised execution, no communication.
  3. Opponents are MIN, through their best interceptor and their most threatening receiver.
- **Alternatives:**
  - Greedy sequential priority assignment (chaser first, then markers): B, as a cheap fallback.
  - Coordination graphs with max-plus: C.
  - MCTS over joint macro-actions: C.

### 3.3 Ranked options per sub-problem

Impact is 1–5, against `full` plus the tournament. Cost is in dev-days. Verdict: **S** = must-have, **A** = core, **B** = next, **C** = stretch, **X** = rejected.

**On-ball decision engine**

| Option | Impact | Cost | Risk | Verdict |
|---|---|---|---|---|
| Rule priority list (starter style) | 1 | 0 | low | X |
| **1-ply expectimax over generated candidates:** P(success) from race margins, value from the evaluator | 5 | 1.5 | low | **S** |
| **Chain search, depth 2–3, beam + iterative deepening** (expectiminimax) | 4 | 1.5 | med | **A** |
| **Adaptive action refinement:** coarse candidates, then local search (±1–2 m / ±5°) around the top 3. This feeds the PDF's granularity-vs-branching analysis. | 2–3 | 0.3 | low | **A** |
| **Counter mode X1:** a turnover in our half while their line is up triggers a long ball or self-pass behind | 4 vs `full` | 0.5 | med | **A** |
| Hierarchical subtask values (MAXQ-OP flavour) | 2 | 0.5 | low | B |
| MCTS | 2? | 3 | high | C |
| Joint minimax; Q-learning, neural nets, imitation | — | — | — | X |

**Shooting**

| Option | Impact | Cost | Verdict |
|---|---|---|---|
| **Goal-mouth scan:** about 19 targets; keeper and defender reach along the ball path; noise margin; max P(goal) | 5 | 0.5 | **S** |
| **Kick-type choice:** `kick_one_step` (speed limited by `calc_max_velocity`) vs 2–3-step `kick` (3.0 m/cycle, delayed) vs `stop_ball` then kick | 3 | 0.5 | **A** |
| Shot-creation term in the evaluator | 3 | 0.2 | **A** |
| **Cutback and first-time finish:** a square pass in the box, then a 1-touch shot, while the keeper must reposition. Depth-2 search finds it if the keeper's lateral reach is modelled. | 3 | 0.3 | **B** |
| Aim away from the keeper's velocity; shoot while he is moving | 2 | 0.2 | B |

**Ball progression**

| Option | Impact | Cost | Verdict |
|---|---|---|---|
| **Passes:** direct, lead (`points_around` rings), through (into space; the receiver onside at kick time). `arrive_in` matched to the receiver's reach; `accept_late` set per type. | 5 | 1 | **S** |
| **Pass risk β** (Gliders style) | 3 | 0.1 | **A** (tune) |
| **Dribble:** 8–12 directions × 2 lengths; the race counts opponents' **tackle reach (~1.6–2 m)**, not just kickable reach | 4 | 0.5 | **S** |
| **Zone safety:** never pass back to the keeper (back-pass leads to an indirect free kick in our box); no passes across our box; `clear` toward the touchline under pressure in our third; `advance_ball` when nothing is on and nobody is close; `hold` while support arrives | 4 | 0.3 | **S** |
| **Offside-mark tracking** (§2.1b): pass only to receivers unmarked at kick time; a marked teammate never chases or touches until the marks clear | 3 | 0.3 | **A** |
| Self-pass / kick-and-run | 3–4 | 0.5 | **B** |
| Crosses | 2 | 0.3 | B |

**Off-ball defence**

| Option | Impact | Cost | Verdict |
|---|---|---|---|
| **Single chaser** with a deterministic tie-break, using our own estimator for all players | 4 | 0.2 | **S** |
| **Zone pressing threshold** p ∈ {3…13} | 4 | 0.1 | **S** (tune) |
| **Role assignment** {PRESS, COVER, MARK1, MARK2} by permutation search with hysteresis | 4 | 1 | **A** |
| Ball-block on the predicted dribble path | 3 | 0.3 | **A** |
| **Mark their CF and lanes** (X3, X6): goal-side on the most threatening lanes | 3–4 | 0.5 | **A** |
| **Jockeying:** if tackle p < τ and there is no cover, delay 2 m goal-side instead of diving in | 2–3 | 0.2 | **B** |
| Shot-block on the ball→best-target line within about 30 m | 3 | 0.3 | **B** |
| **Counter-press:** 2 players press for about 10 cycles after we lose the ball in their half | 2–3 | 0.2 | **B** |
| **Goalie-out cover:** when our keeper is more than 6 m off his line, COVER drops onto the goal line | 2 | 0.2 | **B** |
| Deeper defensive shape (Gliders v1.5) | 3 | 0.1 | **A** (tune) |
| Offside trap | ? | 0.5 | C (Phase 2) |

**Tackles and fouls** (details in §4.6)

| Option | Impact | Cost | Verdict |
|---|---|---|---|
| **Tackle when p ≥ τ(zone)**, choosing direction like a kick (toward goal or a teammate, never toward our goal), and **only with foul-free geometry** (§2.1b) | 3 | 0.3 | **S** |
| Tackle as a kick on loose balls within reach (deflections, tackle-shots) | 2 | 0.2 | B |
| **Professional foul only on a clear breakaway** (EV analysis in §4.6) | 1–2 | 0.2 | B (A/B test it) |

**Off-ball attack**

| Option | Impact | Cost | Verdict |
|---|---|---|---|
| **Own formation function** (parametric, separate attack/defence shapes, offside-capped) | 3–4 | 0.5 | **A** |
| **Rest defence:** 1 player goal-side, marking their CF (X3) | 3 | 0.2 | **S** |
| **Support positioning:** pitch-control space + P(pass reaches) × threat − drift − offside − overlap | 4 | 1 | **A** |
| Gap runs on the offside line (Voronoi-lite) | 3 | 0.5 | **B** |
| **Body orientation when idle:** defenders face the ball, attackers face goal, receivers face the incoming ball (faster first action, stronger one-step kicks) | 2 | 0.2 | **B** |
| **Timed runs:** sprint along the offside line on a deterministic trigger the holder also computes, so the lead pass uses the runner's velocity | 2–3 | 1 | C |
| Decoy runs: an offside player who never touches the ball pulls defenders away (legal under §2.1b) | 1–2 | 0.3 | C |
| Ignore opponents marked offside at their kick: let them take it, and we get a free kick | 1–2 | 0.2 | B |
| Receivers anticipate the holder's choice by running the same scorer | 2 | 1 | C |

**System, modelling and learning**

| Option | Impact | Cost | Verdict |
|---|---|---|---|
| **Budget manager, anytime search, degradation ladder** | survival | 0.5 | **S** |
| **Plan commitment** (multi-step kicks and dribbles must not dither) | 3 | 0.3 | **S** |
| **Stamina policy** (Gliders v1.1) | 2–3 | 0.2 | **A** |
| **Pitch-control map** per cycle (measured at about 1.3 ms on a 4 m grid) | 3 | 0.5 | **A** |
| **Model-validation loop:** score our race model on every kick in rcg logs (including `full`'s passes); calibrate α and β with reliability curves and Brier score | 3 (quality) | 0.5 | **A** |
| **Offline parameter tuning by local search** (hill climbing / (1+λ)-ES / small GA) | 4 (multiplier) | 1 | **A** |
| Score- and time-aware risk (knockout) | 2 | 0.3 | B (Phase 2) |
| Online opponent modelling (pressing count, line height, markers) feeding preset profiles | 2 | 1 | C/B (Phase 2) |
| xT grid by value iteration on a Markov chain fitted to logs, or TD(0) on linear features, used as the evaluator | 3 | 1 | B/C (Phase 2) |
| `full`-specific opponent simulator (their Delaunay slots, intercept and block rules) | 2 | 1.5 | C (overfits) |
| Trainer drills (`DoMoveBall`/`DoMovePlayer` through `sample_trainer`) | 2 | 1 | C (the cheap route is shooting drills vs `Agent2`) |

### 3.4 Overall build order (best GD per dev-day first)

0. **Baseline and clean port (§0b):**
   - freeze v0a (`src/student/agent.py`) and v0b (`analysis/agent.round188.py`) and measure both with ≥30 matches;
   - build v1 by stripping the cycle-specific patches from v0a;
   - A/B v1 against v0a and v0b.
1. Environment, Day-0 probes, batch runner and metrics. Reuse Atul's `summarize.py`.
2. Safety shell: no-raise wrapper, budget manager, wrappers around helpers. v0a already has the no-raise wrapper.
3. Single chaser (offside-mark aware), zone pressing, tackle policy with foul-free geometry, stamina policy.
4. Shot scan and kick-type choice.
5. 1-ply on-ball engine with commitment, zone safety and offside-mark tracking.
6. Formation function plus rest defence (CF marking).
7. **Counter mode X1** (high return against `full`).
8. Defensive roles: press/jockey/cover/mark, ball-block, shot-block.
9. Pitch-control map, then support positioning and gap runs.
10. Depth-2/3 search, self-pass, refinement, cutback.
11. Model-validation loop and calibrated α and β.
12. Tuning loop (continuous from Day 4).
13. Situational features: professional-foul policy, counter-press, goalie-out cover, body orientation.
14. Phase 2: opponent modelling, score- and time-aware risk, xT/TD evaluator, offside trap, timed runs. MCTS only if everything else has stopped improving.

---

## 4. Target architecture (what goes into `agent.py`)

### 4.1 File layout (single file)

1. `P = {...}`: **every tunable in one dict.** `dev/tune.py` rewrites this block.
2. **Physics** on plain floats; precompute small tables lazily on the first decision.
3. **`Snap`**: built once per decision. Holds ball, me, mates (goalie excluded), opponents (keeper flagged), `offside_x`, cycle, mode and score as tuples.
4. **Per-cycle shared maps:** pitch control, `danger(x,y)`, `threat(x,y)`.
5. **`Clock`**: budget pacing.
6. **Evaluators.**
7. **On-ball planner.**
8. **Off-ball:** team plan and roles.
9. **Tackle and foul policy.**
10. **`Agent1(StarterAgent)`:** `on_ball` and `off_ball`, each `try: … except Exception: fallback()`. Reset commitments when the mode changes or a cycle gap appears.

### 4.2 Physics and race model

- **Ball position:** `pos(t) = p0 + v0·(1−dᵗ)/(1−d)`.
- **Steps to cover distance D at speed s:** `n = ⌈ln(1 − D(1−d)/s) / ln d⌉`.
- **Speed to cover D in n steps:** `s = D(1−d)/(1−dⁿ)`, capped at 3.0.
- **Player reach:** `reach(p, X) = turns + ⌈max(0, |X − p_inertia| − r_ctrl) / v_max⌉`.
  - `r_ctrl` is the kickable radius. Use **opponents' tackle reach (~1.6–2 m, if they face the ball)** for dribbles. For their keeper in the box, use the catch radius plus a dash.
- **Interception time:** `T_p = min{t : reach(p, ball(t)) ≤ t}`.
- **Race margin:** `m = min_o T_o − t*`, and `P = σ(α(m − β)) ×` a noise term. α and β are calibrated per action type from logs (§5.3).
- **Measured on this machine (Python 3.12):**
  - naive race (30-step path × 4 opponents): **28 µs per candidate**;
  - pitch-control grid (4 m cells, 9 players): **1.3 ms**.
  - So depth-1 over about 300 candidates takes ~10 ms, depth-2 (top 10 × 80) ~25 ms, and a depth-3 beam fits as well.
  - **The budget is not the bottleneck; model quality is.** We can afford turn and inertia fidelity at 2–3× the cost.
- **Coordination uses our own estimator for all players**, not `wm.intercept_table`. Self steps and teammate steps come from different proxy models, so the table could produce two chasers or none.

### 4.3 Shared per-cycle maps

These are computed identically by every player.

- **Pitch control:** earliest arrival per cell for each team, giving `σ(k·(t_them − t_us))`.
- **`danger(x,y)`:** the opponents' scoring threat if they have the ball there. Used for turnover cost and marking priority.
- **`threat(x,y)`:** our scoring potential at a point. Used for support and evaluation.

### 4.4 On-ball engine: expectiminimax action chain

- **Candidates**, a few hundred at depth 1, pruned with the pitch-control map and cheap lanes:
  - shots: about 19;
  - passes: direct, lead rings, through-points;
  - dribbles: about 24;
  - self-passes: about 8;
  - plus `hold`, `clear` and `advance`.
  - Then refine around the top 3.
- **Filters:**
  - The receiver must be onside at kick time.
  - No keeper back-passes.
  - No lateral passes across our box.
  - Pass length at most 40 m.
- **Evaluator** (start here; tuned):
  - `V = x + max(0, 40 − dist(goal)) + W_shot·Pshot + W_ctrl·pitchcontrol(receiver area) − W_press·pressure − W_ahead·#opps in the goal cone`
  - Losing the ball is worth `V_lose = −W_danger·danger(failure point)`.
  - A goal is worth `+G`.
- **Search:**
  - `Q(a) = P(a)·[r + γ·max Q(next)] + (1−P(a))·V_lose`.
  - Iterative deepening: depth 1 on all; depth 2 on the top K (opponents shifted toward the reception point by `v_max·t*`); a depth-3 beam if time remains. Always return the best action so far.
  - **MIN** is the opponents' best interceptor and pressure; **chance** is the noise and the race.
- **Counter mode:** if we regain the ball in our half while their last field defender is at or above halfway, add long and through targets behind him, plus a bonus for speed of the attack.
- **Commitment and execution:**
  - Re-issue an in-progress smart kick or dribble while its P stays high.
  - `kick(target, arrive_in, accept_late)` with `accept_late` set per type. Strict for through balls.
  - `kick_one_step` for shots that need speed now.
  - Always append a fallback.

### 4.5 Off-ball: shared team plan, then roles

1. **Phase.**
   - A teammate on the ball means ATTACK; an opponent on the ball means DEFEND.
   - Otherwise compare `t_us` and `t_them` with margins. If the gap is decisive, the side that arrives first decides ATTACK or DEFEND; otherwise the ball is CONTESTED.
2. **Chaser.** The player with the lowest `T` **among teammates not marked offside** intercepts, which also continues our own dribbles and self-passes. Marked players move back onside and away from the ball. A second presser joins in DEFEND inside the press zone, and right after we lose the ball in their half (counter-press).
3. **DEFEND roles.** Brute force over the permutations of {PRESS, COVER, MARK1, MARK2}, dropping roles when a player has been sent off. Cost = role weight × reach time.
   - **PRESS:** ball-block, or jockey 2 m goal-side if p_tackle < τ and there is no cover.
   - **COVER:** depth `d_cov(ball.x)` on the ball→goal line. Shot-block within about 30 m. Goal-line cover when our keeper is out.
   - **MARK k:** goal-side on the k-th most threatening lane (their CF has priority).
4. **ATTACK roles.**
   - **Rest defender:** marks their CF and stays goal-side.
   - **Supporters:** maximise U = a·P(pass reaches) + b·threat + c·pitch-control space + d·progress − e·drift − f·offside − g·overlap.
   - **Optional outlet forward (X2):** held near halfway while we defend deep.
5. **Idle:** turn the body (§3.3 body orientation).
6. **Dash power:**
   - 100 when chasing, pressing, on emergency cover, or when stamina ≥ 55%.
   - Scaled between 35% and 55%.
   - Below 35%, recovery power unless the ball is within 20 m of our goal.

### 4.6 Tackle and foul policy

- **Normal tackle:** when an opponent is kickable and `tackle_probability ≥ τ(zone)` (about 0.55 in our box, 0.7 in our half, 0.85 in theirs).
  - Choose the direction like a kick: toward goal, a teammate or the touchline; never toward our own goal or keeper (back-pass).
  - **Only with foul-free geometry** (§2.1b): the ball is nearer to us than the holder, or the holder is not in front of us, not dashing, or not facing the ball. Otherwise reposition for one cycle.
  - In our box, a foul gives an indirect free kick right in front of goal, so be stricter there.
- **Professional foul (`foul=True`):** only if **all** of these hold:
  - no card (`wm.self.card == NO_CARD`);
  - outside our box (inside it, a foul gives an indirect free kick);
  - the opponent has a clear chance (holder within about 35 m of goal, nobody of ours goal-side able to reach first);
  - normal p < τ and `foul_probability` is high.
- **Why the foul can pay:**
  - About 50% of the time the foul goes unseen: the opponent is charged and we likely win the ball.
  - About 50% of the time it is a free kick far out, plus a yellow only if the §2.1b geometry holds. Approaching from the side or with the ball nearer to us avoids the card.
  - The alternative is a breakaway that often scores.
  - **GD comes before cards** in the tie-breaks.
- **Caps:** at most 1 per player, never with a yellow. Must win an A/B test (E17). Verify the mechanics on Day 0.

### 4.7 Score- and time-aware risk

Atul's `_aversion` and `_observe` already implement this. Port them as tunables; whether they default on is decided by A/B.

- Fixed evaluation and groups reward GD, so be risk-neutral in expected GD.
- The knockout rewards win probability, so make β, pressing and attacker count depend on (score difference, time left): more aggressive when behind late, safer when ahead late.
- Depends on the answer to the Piazza question about the scoring formula (§8).

### 4.8 Budget manager

- **Average allowance:** `avg = (remaining_ms − 5000 reserve) / est_decisions_left`, where est_decisions_left ≈ (1500 − cycle) × fraction of time in PlayOn (measure that fraction).
- **Caps:** off-ball min(25 ms, 0.6·avg); on-ball min(250 ms, max(20, 8·avg)).
- **Wall guard:** stop when `decision_remaining_ms < 600`.
- **Degradation ladder:**
  - If avg < 10 ms: depth 1 only.
  - If avg < 3 ms: minimal rules.
- **Targets on the dev machine:**
  - off-ball median ≤ 8 ms; on-ball median ≤ 120 ms; p99 < 300 ms;
  - worst player ≤ 70% of budget;
  - with the CPU 2× oversubscribed, still 0 cut-offs.

### 4.9 Safety and compliance

- Top-level `except Exception` falls back to the `StarterAgent` method, then to `hold`/`go_to_point(home)`.
- Handle teams of 3 after a red card, and empty lists.
- Coordination must be deterministic: no `random`, or seed it by cycle.
- No print, no files, no env reads, no passthrough attributes. Keep state on `self`.

---

## 5. Dev infrastructure and evaluation protocol (`dev/`, never submitted)

### 5.1 Setup (Day 0)

**This machine (checked 2026-10-22):**
- Has: gcc, make, wget, curl, glibc 2.39, x86_64, 138 GB free.
- Lacks: conda. System Python is 3.12 **without `ensurepip`**, so it cannot create a venv.

Steps:

1. **Python 3.11 venv at the repo root**, matching the `.venv/bin/python a3.py …` commands Atul's notes use. `.venv/` is gitignored. Using `uv` (no sudo):

   ```bash
   curl -LsSf https://astral.sh/uv/install.sh | sh          # installs ~/.local/bin/uv
   ~/.local/bin/uv python install 3.11
   ~/.local/bin/uv venv -p 3.11 .venv
   ~/.local/bin/uv pip install --python .venv/bin/python -r requirements.txt
   ```

   - If the pinned `psutil==5.8.0` fails to build, install an unpinned `psutil` locally. Only `start.py` uses it; our agent never imports it.
   - Miniconda (README) is the fallback.
   - **Always run the harness as `.venv/bin/python a3.py …`**, because `a3.py` starts the teams with `sys.executable`.
2. **Binaries:** follow the README Linux block inside `scripts/`: `./download-rcssserver.sh`, `./download-proxy.sh`, extract `rcssserver`, then `sample_player`/`sample_coach`/`sample_trainer` into `extract_*` with the `AppRun` symlinks, all inside `scripts/proxy/`. The repo-level `scripts/sample_*` symlinks Atul committed dangle here; they are harmless, because `a3.py` uses `scripts/proxy/*`.
3. **Stubs** (the same command as `generate.sh`, but with the venv's Python):

   ```bash
   .venv/bin/python -m grpc_tools.protoc -I./idl --python_out=./ --pyi_out=./ --grpc_python_out=./ ./idl/*.proto
   ```
4. **Check:** `.venv/bin/python a3.py doctor` must be all ok, including the Python 3.11 check. Then run one `MINE FULL --right full` match.

### 5.2 Day-0 probes (record everything in `dev/RESULTS.md`)

1. First match `STARTER vs FULL`: wall time; check the output and replay pipeline (`a3.py watch`).
2. **Dump the real parameters:** a `dev/probe_agent.py` class calls `note(agent, "sp", …)` with every relevant server param plus `wm.cycle` semantics. Read it back with `a3.py why -g sp`.
3. **Helper audit:** the probe class calls each `Tools.*` inside try and notes which ones raise.
4. **Determinism:** run the same match twice with `-o server::random_seed=7` and compare.
5. **Parallel throughput:** 4, 8 and 12 concurrent matches; find the highest count with 0 "cut short".
6. **Baselines:** STARTER vs FULL ×20 (both sides), FULL vs FULL ×10 (variance and HELIOS habits), Agent2 vs FULL ×5.
7. **Rules check (§2.1b):** count the play modes `foul_charge_*`, `back_pass_*`, `offside_*` and `indirect_free_kick_*`, and the yellow/red player-state bits, in rcg logs of STARTER vs FULL and FULL vs FULL. Confirm the 0 floor on the offside line and the geometry for normal-tackle fouls. Does `helios_goalie` ever concede a back-pass?
8. **Tackle and foul mechanics:** one scripted dev class that tackles with `foul=True` at every chance, against Agent2, to observe outcomes.

### 5.3 Tools

| Tool | Purpose |
|---|---|
| `dev/batch.py` | N matches, j in parallel, run as `.venv/bin/python a3.py match …`. Each match gets its own `-p` (stride 10) and an explicit `--stamp` (same-second stamps collide otherwise). Optional `--no-trace`, optional seeds, sides alternating. Parses `result :` (**scores mapped by team name**, because the server can put `full` on the left), `planning :`, and `FORFEIT`/`BENCHED`/`INVALID`, into JSONL. Deletes `logs/<stamp>.rcg` and `runlogs/<stamp>_*` unless `--keep`. Prints W/D/L, GF, GA, **GD ± SE**, invalid matches, max budget % and cut-offs. |
| `dev/analyze.py` (built on Atul's `analysis/summarize.py`) | rcg parsing (full positions every cycle, play modes, card bits). Reports shots/on target/goals, pass completion, dribble success, turnovers by zone, intercept stacks and shape, and a post-mortem of each conceded goal (the previous 50 cycles plus our `note()` labels). **Aggregates over a batch of matches**, never a single match. |
| `dev/validate_model.py` | **Model-validation loop:** for every kick in the logs (ours and `full`'s), predicted P against the actual next controller. Outputs reliability curves and Brier score, and fits α and β per action type. Shot calibration comes from matches against `Agent2` (a free shooting drill against the real keeper). |
| `dev/bench.py` | Times the planner on synthetic `Snap`s and fuzzes it on random states (0 exceptions required). |
| `dev/tune.py` | Local search over `P`: a (1+1)-ES / hill climb, 1–3 mutations, evaluated on 24–40 matches vs FULL plus 8 vs the incumbent. Accepts if ΔGD > 1.5·SE and re-races the incumbent. Runs overnight. |
| `dev/league.py` + `dev/opponents/*.py` | Round-robin of {current, snapshots, FULL, STARTER, Agent2, **style bots**: all-chase swarm, park-the-bus, long-ball, high-line press}, summarised as Elo. Approximates the variety of tournament opponents. |
| `dev/make_submission.py` | Checks: import allowlist; no `print`, `open`, `os`, `sys`, threading or `memory[`; `Agent1` exists; `python3.11 -m py_compile` passes. Then copies `agent.py` and `report.txt` into `submission/`. |
| `dev/snapshots/vNN/agent.py` | Frozen versions for A/B tests and rollback. |

### 5.4 Protocol

- **Metrics:** primary is mean GD vs `full`. Secondary: W/D/L, GF, GA, cards, fouls, budget %, cut-offs.
- **A/B rule:** at least 30 matches per arm (unpaired: no simulator seed exists, see §2.1); adopt only if ΔGD ≥ 2·SE; smaller effects need ≥100 matches. Every candidate also plays STARTER and Agent2; keep attacking for GD.
- **Model changes** are judged first by calibration (Brier score) and only then by matches, which is cheaper.
- **Parallelism:** in sync mode about 10 Python processes per match run at once. **Oversubscription inflates wall time** and can cause fake 1 s cut-offs, so cap concurrency at the probe result (about 8) and monitor "cut short".

### 5.5 Statistics recipe

How every A/B decision is made.

- **Per match:** GD = our goals − their goals. **Map scores by team name** from the `result :` line; the server can put `full` on the left even when we asked for the right.
- **Per arm:**
  - mean GD;
  - SE = sd/√N;
  - W/D/L (draw = equal goals);
  - GF, GA, invalid, cut-offs, maximum budget %.
- **Δ between candidate C and baseline B, against the same opponent:**
  - Δ = mean_C − mean_B.
  - SE_Δ = √(SE_C² + SE_B²), or the SE of the per-seed differences when seeds are paired.
  - **Adopt only if Δ ≥ 2·SE_Δ.** A change counts as not worse if Δ > −2·SE_Δ.
- **Sizing from Atul's data:**
  - Against `full`, the per-match GD sd is ≈1.0, so N=30 gives SE ≈ 0.18 per arm and SE_Δ ≈ 0.26. Effects of ≈0.5 goals per match are detectable.
  - Against Agent2 the sd is ≈1.8, so use N ≥ 30 when that matchup matters.
- **Sides:** alternate the request, half the matches each way. The server decides the real side, so `batch.py` records it (`cand_left`).
- **No paired seeds:** `server::random_seed` does not exist in rcssserver 19 (Day 0), so always use the unpaired SE_Δ = √(SE_C² + SE_B²).
- **Never** adopt or reject a change because of one match, a replay anecdote, or a single cycle.

### 5.6 Repository conventions

```
dev/                         # local tooling; never submitted
  RESULTS.md                 # append-only log: date | version | opponent | N | W/D/L | GF/GA | GD±SE | budget% | invalid/cuts | note
  batch.py  analyze.py  bench.py  validate_model.py  tune.py  league.py  make_submission.py  probe_agent.py
  opponents/starter.py       # class Agent1(StarterAgent): pass   (STARTER baseline)
  opponents/*.py             # style bots for the league
  snapshots/<version>/agent.py   # frozen versions: v0a_atul_head, v0b_atul_r188, v1, v2, ...
  results/<tag>.jsonl        # one line per match (small; commit if useful)
```

- **Candidates never live under `src/student/`.** Everything there except `agent.py` and `interface.py` is gitignored. Test candidates with `--left dev/snapshots/<v>/agent.py`.
- **`src/student/agent.py` is the live submission.** Promote a candidate into it only after it passes its gate, and snapshot it at the same moment.
- **Batch runs clean up after themselves:** delete `logs/<stamp>.rcg` and `runlogs/<stamp>_*` (team DEBUG logs can be large) unless `--keep`.
- **Git:** Parth's work goes on branch `parth`. Atul's `analysis/` files are his: read them, don't edit them. Merge to `main` by agreement. Never push without the user's say-so.

---

## 6. Schedule

The split is in §0b: Atul owns eval infra and defence; Parth owns the on-ball engine and attack support. Reviews and the report are shared.

**Gates are anchored to the measured baseline.** v0a/v0b are at about −5.7 GD vs `full` (to be re-measured with SE). Each milestone must beat the previous one by ≥ 2 SE. The stretch target by Wednesday is GD ≥ 0 vs `full`.

| Day | Work | Gate |
|---|---|---|
| **Thu 22 Oct** | Atul (env ready): `dev/batch.py`, then **v0a/v0b baselines** (≥30 vs FULL, ≥20 vs Agent2). Parth: env on this machine, `doctor`, Day-0 probes (§5.2). **Post the Piazza questions (§8) today.** | Pipeline green on both machines; v0a/v0b GD ± SE recorded |
| **Fri 23 Oct** | **v1 clean port:** strip the cycle-specific patches; constants from `server_params`; **one shared reach estimator** for chaser and roles. Physics checked against logs. A/B v1 vs v0a. | **M1:** v1 not worse than v0a; intercept stacks ≈ 0; 0 invalid or cut-offs |
| **Sat 24 Oct** | Counter mode X1 plus runs behind the lone CB; full-tail race with tackle reach; defence additions (jockey, lane marks, counter-press) on top of his cutback screen; `dev/analyze.py`. A/B every change. | **M2:** GD vs FULL ≥ v0a + 2; shots per match ≥ 2 |
| **Sun 25 Oct** | Shot scan and kick-type choice; pitch-control support positioning; depth-2/3 chain search using the unused budget; `validate_model.py`. | **M3:** GD vs FULL ≥ −2; budget ≤ 70%; p99 < 300 ms |
| **Mon 26 Oct** | Start the tuning loop overnight; post-mortems on conceded goals, then fixes; league with style bots; situational features (§3.4 item 13). | Tuned candidate beats the incumbent |
| **Tue 27 Oct** | Robustness: 2× oversubscription, fewer players, fuzzing, `--policy raise`. Draft `report.txt` (include the E12 analysis). Freeze RC1. | 0 invalid, cut-off or policy violations |
| **Wed 28 Oct** (silent) | Bug fixes only; bake in parameters; final validation (100 vs FULL, 30 vs STARTER, 20 vs Agent2); run `make_submission`. | §10 all green |
| **Thu 29 Oct** | Submit by about 12:00 (hard deadline 17:00); check the uploaded contents. | Submitted |
| **Phase 2** (early Nov) | Read the per-TA results and fix the worst matchup; Phase-2 items (§3.4 item 14); league for variety; tie-break hygiene; re-tune; resubmit on time. | Better league Elo; no regression vs FULL |

---

## 7. Experiment backlog (in order)

1. **E1** Baselines and variance.
2. **E2** Shot scan vs starter shooting.
3. **E3** Chaser plus pressing p by zone.
4. **E4** Tackle τ.
5. **E5** Pass risk β and slope α.
6. **E6** Balance between dribbling and passing.
7. **E7** Formation depth and width.
8. **E8** Rest-defender depth plus CF marking.
9. **E9** Lane marking vs zonal.
10. **E10** Cover distance and shot-block switch.
11. **E11** Depth 1 vs 2 vs 3 at equal CPU.
12. **E12** Candidate granularity (ring points 6/12/24, radii, refinement on/off) vs CPU vs GD. The PDF asks for this; it goes in the report.
13. **E13** Self-pass on or off.
14. **E14** Stamina thresholds.
15. **E15** Counter mode on/off and its trigger.
16. **E16** Outlet forward on/off.
17. **E17** Professional-foul policy on/off.
18. **E18** Jockey vs engage.
19. **E19** Counter-press duration.
20. **E20** Pitch-control support vs ring sampling.
21. **E21** Body orientation on/off.
22. **E22** Race-model fidelity (turn, inertia, tackle reach), judged by Brier score.
23. **E23** Offside trap (Phase 2).
24. **E24** xT/TD evaluator (Phase 2).
25. **E25** Score- and time-aware risk (Phase 2).
26. **E26** Offside-mark tracking on/off; count the offside calls against us.
27. **E27** Foul-free tackle geometry vs plain p ≥ τ; count fouls and the GD effect.

---

## 8. Piazza questions (post on Day 0, before the 28 Oct silent period)

1. **Fixed-component scoring:** is it W/D/L points, goal difference, or a threshold per TA agent? This decides whether we are risk-neutral (§4.7).
2. Is numpy allowed? The sandbox permits it; the PDF says standard Python.
3. Is `foul=True` tackling acceptable beyond the in-game penalties?
4. May we read world-model fields not listed in `interface.py`, such as `self.card`, `self.foul_probability`, `ball_reach_steps` and `our_players_dict`?
5. Grader hardware and concurrency: is wall time measured under contention?
6. Are the other TA agents HELIOS variants or different styles?
7. Report the helper bugs (§1). If the starter code is updated, re-pull it and re-test (watch Piazza).

---

## 9. Risks and mitigations

| Risk | Mitigation |
|---|---|
| Timeouts, bench-outs or an exhausted budget | Anytime search, caps, reserve, degradation ladder, oversubscription stress test |
| An exception invalidates the match (including **buggy helpers**) | Top-level `except Exception`; own physics; fuzzing; 50-match runs with 0 invalid |
| Sandbox or API violation | Import allowlist; static scan; no passthrough attributes or `memory[...]` |
| Overfitting to `full` | League with style bots; tune on a mix; exploits stay parametrised and can be switched off |
| Inconsistent team plan | Same estimator everywhere, deterministic tie-breaks, hysteresis; check with `a3.py why --chase` and `--stack` |
| Cards and fouls | `foul=True` only under §4.6 with A/B evidence; track `wm.self.card` |
| Noisy A/B tests | SE rule, paired seeds, re-racing; calibration metrics for model changes |
| **Single-match patching**: Atul's loop ran 188 rounds with no gain (§0b) | No change is adopted without the batch A/B gate. Replay notes are diagnostics only. Cycle-specific rules are banned unless they generalise and win A/B. |
| Two agent versions drift apart (`src/student/agent.py` vs `analysis/agent.round188.py`) | Freeze both as `dev/snapshots/v0a`/`v0b`. From then on `src/student/agent.py` is the only live file. |
| Repo bloat and stray files (742 summaries, dangling `scripts/sample_*` symlinks) | New outputs go in gitignored `dev/` paths; clean up with Atul's agreement. |
| Starter or framework updated mid-way | Watch Piazza; re-pull; re-run `doctor` and the regression batch |
| Plagiarism detection | All original code; don't copy `src/behaviors/*` verbatim; don't look at other students' or online A3 solutions |
| Learning examined elsewhere | Both partners understand every module; `report.txt` in our own words |

---

## 10. Pre-submission checklist (verification)

- [ ] `.venv/bin/python -m py_compile src/student/agent.py` (Python 3.11), and `.venv/bin/python a3.py doctor` is all ok.
- [ ] 50 matches: **0 INVALID, 0 BENCHED, 0 FORFEIT, 0 BUDGET SPENT**.
  - The worst player uses ≤ 75% of budget, and ≤ 90% under 2× contention.
- [ ] A `--policy raise` match runs clean; the sandbox is on; the fuzzer reports 0 exceptions.
- [ ] Imports scan passes; `Agent1` is final; no dev toggles; no buggy helper outside try.
- [ ] Final numbers recorded: vs FULL ×100, vs STARTER, vs Agent2.
- [ ] `report.txt`: names and entry numbers on the first line, ≤ 2 pages.

---

## 11. `report.txt` outline

1. Names and entry numbers.
2. **Formal model:**
   - state: ball, 10 players, stamina, mode;
   - macro-actions: the Action API;
   - transitions: physics plus kick noise plus an adversarial opponent model;
   - reward: goals, shaped by the evaluator.
3. **Factorising the joint action space** (§3.2).
4. **On-ball:** expectiminimax chain search, race-margin probabilities, beam search, iterative deepening, anytime behaviour.
5. **Off-ball:** a shared deterministic plan through optimal role assignment; defence; attack support.
6. **Budget-aware design.**
7. **Local-search tuning and calibration,** with a results table.
8. **E12 analysis:** sampling granularity vs branching factor.

---

## 12. Execution checklist (for implementing agents)

Work top to bottom. Each task has a deliverable and a done-when test. Record every measured number in `dev/RESULTS.md`, and update `handover.md` at the end of each session.

### Phase A: environment and probes (this machine)

- [x] **A1 Env.** §5.1 steps 1–3.
  - *Done when* `.venv/bin/python --version` reports 3.11.x and `doctor` is all ok.
- [x] **A2 First match.** `.venv/bin/python a3.py match MINE FULL --right full -p 6000`.
  - *Done when* the result is valid; wall time recorded.
- [x] **A3 Probes** (§5.2) via `dev/probe_agent.py`:
  - real `server_params`;
  - `wm.cycle` semantics;
  - which `Tools.*` raise;
  - whether `-o server::random_seed=N` makes matches repeatable;
  - rule counts (offside, foul, back-pass, cards);
  - foul-tackle behaviour.
  - *Done when* each answer is in `RESULTS.md`, and §2.1/§2.1b are corrected wherever reality differs.

### Phase B: batch runner and baselines

- [x] **B1 `dev/batch.py`** to the §5.3 spec.
  - It must map scores by team name and alternate sides.
  - It must report GD ± SE, invalid matches, cut-offs and maximum budget %, and clean up logs.
  - **Throughput:** run 4/8/12 jobs and pick the highest count with 0 "cut short".
  - *Done when* a 10-match run is correct and the summary matches the individual `result :` lines.
- [x] **B2 Snapshots.**
  - `dev/snapshots/v0a_atul_head/agent.py` = `src/student/agent.py` at `e86e629`.
  - `dev/snapshots/v0b_atul_r188/agent.py` = `analysis/agent.round188.py`.
  - `dev/opponents/starter.py`.
  - *Done when* each one loads (one short match each).
- [x] **B3 Baselines.** v0a and v0b each play ≥30 vs `full`, ≥20 vs `:Agent2` and ≥20 vs STARTER.
  - *Done when* the numbers are logged and "v0" is named (the better against `full`).

### Phase C: clean v1 (Gate M1)

- [x] **C1 Clean port** in `dev/snapshots/v1/agent.py`, following §0b's reuse map.
  - Drop the cycle-cited branches.
  - Take constants from `server_params`.
  - Keep `note()` labels.
  - Wrap any `Tools.*` call that §1 lists as unsafe.
- [x] **C2 Shared reach estimator** (§4.2), used by the chaser, phase and role code in every process. Replaces `_squad`'s mix of intercept-table sources.
- [x] **C3 Tackle fixes:** forward arc only, foul-free geometry (§2.1b, §4.6), never `foul=True` (yet).
- [x] **C4 `dev/bench.py`:** fuzz on random snapshots (0 exceptions) and time each decision.
- [x] **C5 A/B v1 vs v0** (≥30 vs `full` each, plus Agent2). **Done 2026-10-22: M1 passed** (v1 −4.30 ± 0.19 vs v0a −5.57 ± 0.18; stacks 0; promoted). Safe parallelism is `-j 12`.
  - **M1 =** not worse than v0 (Δ > −2·SE_Δ), and intercept stacks < 5 per match (v0 had 70).
  - 0 invalid, 0 cut-offs.
  - Then promote v1 into `src/student/agent.py`.

### Phase D: structural improvements (each one through the gate; order from §3.4)

- [ ] **D1** Counter mode X1 plus runs behind the lone CB (E15, E16).
- [ ] **D2** Full-tail race with tackle reach. Calibrate P with `dev/validate_model.py` (E5, E22).
- [ ] **D3** Defence: keep the cutback screen and shot-meet; add jockey, lane marks and counter-press (E9, E10, E18, E19).
- [ ] **D4** Shot scan (~19 targets) and kick-type choice (E2).
- [ ] **D5** Offside-mark tracking (E26) and stamina policy (E14).
- [ ] **D6** Pitch-control support positioning (E20).
- [ ] **D7** Depth-2/3 chain search with iterative deepening, using the unused budget (E11, E12).
- **Gates:**
  - **M2** (Sat): GD vs `full` ≥ v0 + 2.
  - **M3** (Sun): GD ≥ −2, budget ≤ 70%, p99 < 300 ms.

### Phase E: tuning, robustness, submission

- [ ] **E-T1** `dev/tune.py` overnight on the `P` dict (vs FULL plus the incumbent).
- [ ] **E-T2** `dev/league.py` with style bots; check Elo.
- [ ] **E-T3** Stress tests:
  - 2× oversubscription;
  - a player down;
  - `--policy raise`;
  - fuzzing.
- [ ] **E-T4** `report.txt` (§11, including the E12 analysis).
- [ ] **E-T5** `dev/make_submission.py` plus the §10 checklist. Submit by about 12:00 on Thu 29 Oct.

## Sources

- Gliders2d, the agent2d improvement ladder with per-step GD figures: https://arxiv.org/abs/1812.10202
- Survey: "Disruptive innovations in RoboCup 2D" (SPAR, SBSP/DPRE, Brainstormers, WrightEagle, HELIOS, Gliders): https://arxiv.org/abs/1612.00947
- WrightEagle MAXQ-OP (AAMAS 2012): https://ifaamas.csc.liv.ac.uk/Proceedings/aamas2012/papers/X3_10.pdf
- HELIOS 2017 team description paper (action-sequence search): https://2017.robocup.org/file/symposium/soccer_sim_2D/TDP_HELIOS2017.pdf
- Austras2D TDP 2021 (ball-block, intersection marking, shot-block, unmarking): https://tdp.robocup.org/wp-content/uploads/tdp/robocup/2021/robocupsoccer-simulation-2d/austras2d-248/robocup-2021-robocupsoccer-simulation-2d-austras2dVF5OUDicbs.pdf
- Damavand TDP 2023 (shot evaluation, marking, blocking): https://tdp.robocup.org/wp-content/uploads/tdp/robocup/2023/robocupsoccer-simulation-2d/damavand-421/robocup-2023-robocupsoccer-simulation-2d-damavandX2KjYhDLWk.pdf
- RobôCIn TDP 2023 (Hungarian positioning): https://tdp.robocup.org/wp-content/uploads/tdp/robocup/2023/robocupsoccer-simulation-2d/robocin-429/robocup-2023-robocupsoccer-simulation-2d-robocinIb0KopVX9H.pdf
- Cyrus 2D TDP 2016: https://arxiv.org/abs/2202.03726
- rcssserver `referee.cpp` (offside marks, foul, back-pass and catch rules): https://github.com/rcsoccersim/rcssserver/blob/master/src/referee.cpp
