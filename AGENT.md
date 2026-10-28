# Agent brief

This is the only strategy brief. It holds the full text of `llm.md`, `plan2.md`, the combo-agent plan, and `plan.md` (those files have been removed), plus `handover.md`.

| Part | Was | Role |
|---|---|---|
| A | `llm.md` | Assignment rules, API, how to run, what to build |
| B | `plan2.md` | Current football plan and the measurements that revised it |
| C | combo-agent plan | Finished experiment: plan-2 defence switches on v12 |
| D | `plan.md` | Earlier strategy, search architecture, and experiment process |
| E | `handover.md` | Session state on 2026-10-26: v21, scores, commands, gotchas, session log |

## What wins when the parts disagree

Read Part A before changing code. Read Part B before changing tactics. Use Part D only for mechanisms Part B does not cover.

1. **Submission rules (Part A), checked against the sandbox.** The only submitted code file is `src/student/agent.py`, class `Agent1`, with `Agent2` kept. Do not edit framework files for the submission. Imports that actually run: the student API (`StarterAgent`, `Action`, `Tools`, `note`), the Python standard library, `pyrusgeom`, and `numpy`. `scipy` is blocked (`src/student/framework/runtime.py`). Part C's "no numpy" is a speed choice for hot loops, not a sandbox rule. Part B measured plain floats as faster than numpy for small rollouts; use plain floats there. Do not import `src.student.framework` or call `helios_*` / `bhv_*`.
2. **Football (Part B) overrides Part D.** Part B was written without reading Part D, then revised by matches. Where they describe different defending, shooting, or fouling, follow the latest revision inside Part B.
3. **Inside Part B, a later revision overrides an earlier sentence.** The important one: §3.4 D4 says never use `foul=True`. §2.7 [R3] reverses that. The live rule from that section is: foul only to stop a dangerous central attack in our half, never in our box, and never in a way that risks a red card. v18 was the agent that carried that rule.
4. **Part C is finished.** Its tasks are done. The plan-2 defence switches were neutral against HELIOS. The stamina fix that still allowed dribbles was promoted as v16. Do not replace the live agent with the plan-2 prototype; on the repo harness that prototype was worse than v12 (−3.25 ± 0.25 vs −2.88 ± 0.19 against HELIOS).
5. **Part A is stale about the code.** It says `Agent1` does not override the starter. That was the starting point. Read `src/student/agent.py` for what it does now.
6. **Part D is still the reference for** the physics formulas (§4.2), the on-ball expectiminimax sketch (§4.4), the single-file layout (`P` dict, `Snap`, `Clock`), the A/B gate, and the `report.txt` outline. Ignore its build order when it conflicts with Part B §7.
7. **Part E is the latest snapshot in this file, dated 2026-10-26.** Its version table overrides "the live agent is v16 or v18" in Parts B and C and in §8 of Part E itself. That snapshot says v21 is live: v18 plus knock-ons and an exposed-dribble posterior, **−2.16 ± 0.14** against FULL over 100 matches. §8 of Part E was written a day earlier and still calls v18 live. Where Part E says to read `plan.md`, `plan2.md`, or `llm.md`, those texts are Parts D, B, and A.
8. **Fouls.** Part E §3 says no `foul=True` unless an A/B test supports it. The same file then records that the test passed: v18 and v21 foul on a central attack in our half, outside the box, by an uncarded player. Follow that adopted rule.
9. **Numpy.** The sandbox allows it. Part E bans it in `agent.py`. Submitted code follows the ban. Use plain floats in hot loops either way.
10. **Part E's machine notes are for the other computer:** 20 cores, a repo path with a space, branch `parth`, and `-j 12`. On this machine use fewer parallel matches. A match that never kicks off is invalid. Part E's "v21 is live" is that day's snapshot; confirm it against `dev/snapshots/v21/agent.py` before assuming today's `agent.py` is still that file. Newer batch numbers are in `dev/RESULTS.md`.

## One-page picture

Five-a-side on a full-size pitch. You control four outfielders. The goalkeeper, set pieces, and both teams' restarts are the framework. Full state is exact. Players cannot talk; every player must compute the same roles from the world. Attack toward `+x`. Own goal is `x = -52.5`.

Phase 1 is due Thursday 29 October 2026, 17:00 (about 70%, fixed TA opponents, one of which is HELIOS via `--right full`). Phase 2 is the class tournament (about 30%). Submit `agent.py` and a two-page `report.txt`. Tie-break is goal difference, then goals scored, then fewer cards, then fewer fouls.

The measured game, from Part B:

- Shoot from the golden zone: inside about 16 m, and from the byline corner at the side the keeper is not covering. Do not shoot from beyond 24 m.
- HELIOS presses high and leaves space behind its last outfielder. A firm pass (about 30 m or less) to an onside runner is the main weapon against that shape. It must be state-conditioned, so it does not fire against a deep block.
- One player presses. The others hold shape and mark the box. The starter's four-player swarm is how HELIOS scores.
- Possession needs its own value, plus a gradient toward goal. Valuing only field position produced gambles; valuing only possession produced sideways passes.
- `intercept` and `dribble` sprint and can burn recovery permanently below stamina 2400. Hard stamina caps were the plan-2 idea that survived contact with the live agent, and dribbles stayed allowed because they beat static teams.
- A tactical foul on a central attack in our half improved goal difference against HELIOS (v18, −2.47 ± 0.14 over 100 matches, versus v16 at −2.85 ± 0.13). Fouls and cards are still tie-breakers, so the foul is narrow.

The decision the assignment wants is a formal model plus anytime search: a small set of football-shaped candidates, a race model for who reaches the ball, an evaluation, and a shared role assignment. Deepen while `agent.budget.remaining_ms` and `decision_remaining_ms` have slack, then return the best action so far. A decision that raises is an invalid match. Always end with a safe fallback.

---


---

# Part A. Assignment brief

Source: `llm.md`

# COL333 Assignment 3 — briefing for coding agents

This file is the working brief for AI agents helping on this repository. The assignment statement is `notion-page.pdf`. The API that actually runs is `src/student/interface.py`. When the PDF and the code disagree, follow the code.

The student owns the submission. Agents should implement course-style search in the allowed file, explain the choices, and leave the student able to describe the algorithm. Do not paste in outside football agents, HELIOS behaviours, or code from other students.

## What the assignment is

Game-playing AI for 5-a-side football in a RoboCup-style simulator (a fork of PY2D). Each team has five players. The goalkeeper is controlled by the framework. The agent controls the other four, one process per player, with no communication between them.

The learning goal is decision making with a large joint action space: choose the next action for the player you are, while reasoning about teammates and opponents. The intended method is a formal model plus search (and efficiency tricks from the course), not a hardcoded playbook and not a method with a different mathematical basis (no learning, no scipy optimisation, no imported team behaviours).

Course groups: COL333, COL7333, AIL7025. Overall weight about 9%. Individual or in pairs; a pair must be inside the same course group.

## Deadlines and grading

- Phase 1 (fixed opponents, about 70%): Thursday 29 October 2026, 17:00. Late window is two days at 10% per day. Silent period for basic questions starts Wednesday 28 October 2026.
- Phase 2 (class tournament, about 30%): date to be announced, likely early November. No late days. Do almost all of the work in phase 1; phase 2 is for small fixes.
- Fixed eval: head-to-head matches against several TA agents. One of those agents ships in the repo as the HELIOS reference (`--right full`). There are `num_agents × k` matches; `k` is the number of matches per TA agent.
- Tournament: group stage (one-off round robin, 3/1/0), then 32 teams in a knockout. Every head-to-head is best of 3. No extra time and no penalties.
- Tie-break, in order: goal difference, goals scored, fewest yellow cards (a direct red counts as 2.5 yellows), fewest fouls, then random.
- Submit on Gradescope: only `agent.py`, plus `report.txt`.

`report.txt`: at most two pages, 11-point Arial. First line is the name and entry number of the student(s). Describe the model and the search, briefly.

## Hard constraints

Violate these and the submission is rejected or excluded.

1. The only code file to edit is `src/student/agent.py`. The evaluated class is `Agent1`. Other classes in that file may exist for experiments, but `Agent1` must be the final agent.
2. Do not modify framework files, `interface.py`, `a3.py`, formations, or server config for the submission. Extra files are not submitted.
3. Import only what the starter imports from the student API:

   `from src.student.interface import StarterAgent, Action, Tools, note`

   plus the Python standard library and `pyrusgeom` (`Vector2D`, `Sector2D`, `Line2D`, `AngleDeg`). Do not import `src.student.framework`. Do not call `helios_*` or `bhv_*` behaviours. Building those behaviours out of `Action` is the assignment.
4. `scipy` is installed in the starter environment and is still forbidden. No other third-party libraries.
5. No filesystem, network, printing, `sleep`, or shared memory. `print` is useless because every player shares the terminal. Use `note(agent, label, **fields)`.
6. Each player is a separate process. `agent.memory` persists across cycles for that player only. It is not a channel to teammates. If players must agree (who chases the ball, who marks whom), each must compute the same allocation from the world state.
7. The agent is called only in open play. Kick-off, corners, free kicks, throw-ins, and goal kicks are automatic. Do not try to handle set pieces.
8. Stay inside the time budget (below). A search that cannot be interrupted is a failing agent.

## Time budget

A match is 1500 simulator steps. Each field player may be asked for up to 1500 decisions.

- Match budget: 75 seconds of CPU per team, for the whole match. Charged as the max across that team's players, not the sum. Module import, top-level code, and `__init__` count.
- Per decision: at most 1 second of wall clock. Five cutoffs and that player is benched for the rest of the match. A blocking call still running at 1.5 seconds disconnects that player (typical cause: `sleep`, or one huge NumPy/C call started near the deadline).
- Read-only fields: `agent.budget.remaining_ms` (CPU milliseconds left for the rest of the match) and `agent.budget.decision_remaining_ms` (wall milliseconds left of this decision's 1 second). A decision stops when either hits 0, and that player does nothing that cycle.

Write anytime search: deepen while both budgets have slack, then return the best action found so far. Do not hardcode a cycle count that only fits one machine. A safe pattern from the API comments:

```python
while candidates and agent.budget.remaining_ms > 400 and agent.budget.decision_remaining_ms > 50:
    deepen(candidates)
return best_so_far
```

Leave margin. Spending the whole 75 seconds early means later decisions are empty.

## Coordinate system and world model

Full state is on. Positions and velocities are exact. The only noise called out is pass success (`server::kick_rand = 0.1` in `base.conf`).

Coordinates are always from this team's point of view, on either side of the pitch.

- Own goal is at `x = -52.5`. Attack toward `+x`. Opponent goal is at about `x = +52.5` (`server_params.pitch_half_length`).
- Facing `+x`, `-y` is left and `+y` is right. Angles increase clockwise: 0 = ahead (`+x`), 90 = right, 180 = behind, -90 = left.
- `Vector2D.x` and `.y` are methods: `p.x()`, `p.y()`. Also `.dist(other)`, `.r()`, `.th()`.

`agent.wm` fields that matter:

| Field | Meaning |
|---|---|
| `wm.self` | This player: `position`, `velocity`, `body_direction`, `neck_direction`, `stamina`, `effort`, `recovery`, `stamina_capacity`, `is_kickable`, `kick_rate`, `uniform_number`, `is_goalie`, `tackle_probability`, `foul_probability` |
| `wm.ball` | `position`, `velocity`, `dist_from_self` |
| `wm.teammates` / `wm.opponents` | Other players. Each has `uniform_number`, `position`, `velocity`, `body_direction`, `dist_from_self`, `angle_from_self`, `dist_from_ball`, `ball_reach_steps`, `inertia_final_point`, `is_goalie`. Skip `uniform_number <= 0`. |
| `wm.intercept_table` | `self_reach_steps`, `first_teammate_reach_steps`, `first_opponent_reach_steps` |
| lines | `offside_line_x`, `our_defense_line_x`, `their_defense_line_x` |
| flags | `kickable_teammate_existance`, `kickable_opponent_existance` (spelling is `existance`) |
| score / time | `our_team_score`, `their_team_score`, `cycle`, `game_mode_type` |
| goalies | `our_goalie_uniform_number`, `their_goalie_uniform_number`, `last_kicker_uniform_number` |

Also: `agent.server_params` (`ball_decay`, `ball_speed_max`, `max_power`, `stamina_max`, `pitch_half_length`, `pitch_half_width`, `goal_width`, ...), `agent.memory` (dict), `agent.add_log_message(...)` (draws on the replay).

The framework calls exactly one method per cycle per player:

- `on_ball(agent)` when `wm.self.is_kickable`
- `off_ball(agent)` otherwise

At most one teammate is on the ball, so `off_ball` is most of the decisions. `self` on the agent instance persists for that player across cycles.

## Action API

The first body action that succeeds is the one that runs. If every emitted action fails, no command is sent and the player coasts to a stop. Always finish with a fallback: `Action.hold` or `Action.clear` on the ball, `Action.go_to_point(home)` off it.

`Action.kick` is the exception: if it cannot arrive in time it shields the ball itself, so a fallback after it never runs.

### On the ball (only from `on_ball`)

| Call | Use |
|---|---|
| `Action.kick(agent, target, arrive_in, accept_late=3)` | Pass, shot, or clearance. Up to 3 touches. `arrive_in` is cycles until the ball reaches `target`. Speed is capped, so a target beyond about 45 m lands short. `accept_late` is extra cycles you will still accept (1 = strict, 3 = default, 10 = almost never refuses). If no touch sequence is fast enough, nothing is kicked and the player shields. `arrive_in=1` beyond about 2.7 m is just maximum power and always succeeds. |
| `Action.kick_one_step(agent, target)` | One touch, max pace, immediately. Never refuses. |
| `Action.dribble(agent, target)` | Carry the ball to `target`. |
| `Action.hold(agent)` | Shield for a cycle. |
| `Action.clear(agent)` | Wide, fast clearance. Never fails. Correct last on-ball fallback. |
| `Action.advance_ball(agent)` | About 30 m up the clearest lane. Slower to choose; use when unpressured and nothing better exists. |
| `Action.stop_ball(agent)` | Kill ball speed relative to you. One kick cannot fully reverse a fast ball; this buys a free next touch. This action can fail without doing anything, so a fallback after it still runs. |

### Off the ball

| Call | Use |
|---|---|
| `Action.go_to_point(agent, target, max_dash_power=100, distance_threshold=None, dodge=False)` | Run. Default threshold is `max(ball_dist * 0.1, 1)`. `dodge=True` steers around bodies and ignores the threshold. |
| `Action.intercept(agent)` | Go to the predicted ball. |
| `Action.tackle(agent, direction=0.0, foul=False)` | Lunge at a ball about 1–2 m ahead. Success chance is `wm.self.tackle_probability`. `direction` is degrees relative to the body: 0 = ahead, ±180 = behind. Ahead is about twice the force of behind, and a ball behind you loses up to half again, so turning first can be worth a cycle. `foul=True` is a professional foul: always hits, yellow if seen (`foul_detect_probability = 0.5`), gives an indirect free kick, never a penalty. Fouls and cards are tie-breakers. Use a foul only when conceding a goal is worse. |

### Body angle (either method)

`Action.turn_to_point(agent, target)`, `Action.turn_to_angle(agent, angle)`, `Action.turn_to_ball(agent)`. Body angle sets kick rate and dash direction. Worth a cycle when nothing else is on.

There is no `say`, `attentionto`, or `point_to`.

## Helpers worth using

Pass `agent` into `Tools` methods that need the world. They unwrap it.

Position generators the assignment wants you to use, because the pitch is continuous but only a few points matter:

- `Tools.home_position(agent) -> Vector2D` — formation slot this cycle. Default off-ball target when tackle and intercept are worse.
- `Tools.points_around(center, radius, n, start_deg=0.0)` — `n` points on a circle. `start_deg` 0 is `+x` (toward their goal), 90 is your right. Use these as pass targets around teammates. More points means a better pass and a larger search. Tune that tradeoff against the budget.

Ball flight: `first_ball_speed`, `ball_move_step`, `calculate_ball_inertia_final_point`, `inertia_point`, `steps_required` (the `arrive_in` whose launch speed is closest to a desired speed; `None` if that speed never covers the distance).

Who arrives first: `predict_opponent_reach_step`, `cycles_to_reach_distance`, `predict_player_turn_cycle`, `inertia_final_point`, `effective_turn`, `estimate_min_reach_cycle`, `estimate_virtual_dash_distance`.

Kicking: `predict_kick_count`, `calc_max_velocity`.

Lookups: `nearest_to(players, point)`, `get_opponent_nearest_to`, `get_opponent_nearest_to_self`, `get_opponent_goalie`, `get_teammate_nearest_to`, `exist_opponent_in(agent, region)` with a `Sector2D`, `get_teammates_from_ball`, `get_opponents_from_ball`, `get_teammates_from_self`, `get_opponents_from_self`.

Stamina: `get_dash_power_to_keep_speed`.

Read `src/utils/tools.py` for signatures. Do not import it from `agent.py`; call the wrappers on `Tools`.

Debug:

```python
note(agent, "pass", to=mate.uniform_number, score=0.82)
```

Then `python3 a3.py why`. Printing does not work.

## Rules that change the reward

Treat these as environment events, not as a football lecture.

- Offside: a pass to a teammate beyond the last defender, unless that teammate is still in your own half. Result is a free kick to them. `wm.offside_line_x` is the line. The starter rejects targets with `target.x() > wm.offside_line_x - 0.5`.
- A back-pass from a defender to your goalkeeper concedes an indirect free kick that is hard to defend.
- Two yellow cards send a player off (4 vs 5). A foul in the box is an indirect free kick, not a penalty, and may be a card.
- No penalties, no extra time, no shootout. Draws are broken by the tie-break list above.
- The goalkeeper is automatic. Study where it stands before shooting. The starter shoots at the far post from anywhere inside 25 m and ignores the keeper.

## What is already in `agent.py`

`Agent1(StarterAgent)` does not override anything, so it is the starter policy in `interface.py`. `Agent2` overrides both methods with `return None`, so its players take no actions and stand in formation. The PDF says: first show that you can move the ball and score against `Agent2`. Only then work on intercepting, defending, and using opponent positions.

Starter policy (`StarterAgent`), and the weaknesses the file itself names:

On ball, in order: shoot, else pass if an opponent is within 10 m, else dribble, else hold if the nearest opponent is farther than 2.5 m, else clear.

- Shoot: inside 25 m of the goal centre, `kick_one_step` at the farther post. No keeper check, no angle check.
- Pass: 12 points on a 2 m ring around each field teammate, drop targets farther than 30 m from the ball, closer than 2 m to yourself, past the offside line, or with an opponent in a ±15° sector. Among survivors, pick the largest `x`. No receiver quality, no arrival-time race, no one-touch vs multi-touch choice. Passes only when someone is within 10 m, so there is no chance creation.
- Dribble: three rays (±30°) of length 5 m toward goal, skip out-of-bounds and occupied ±20° lanes, pick the point closest to goal.
- Off ball: intercept if no teammate can kick and you are within 3 steps, or you beat the nearest teammate and are within 3 steps of the nearest opponent. Otherwise if the opponent reaches the ball first, run to a point a few metres from the ball toward your own goal. Otherwise jog to `home_position`, with dash power 100 / 75 / 50 from stamina ratio 0.7 / mid / 0.5.
- Several teammates can all intercept the same ball. The block point ignores teammates. Marking does not exist.

Keep `Agent2` as the stationary opponent for regression. Put the real policy only in `Agent1`.

## How to run

Environment: Python ≥ 3.11, conda env `ai-a3`, `pip install -r requirements.txt`, binaries via `scripts/download-rcssserver.sh` and `scripts/download-proxy.sh` (extract AppImages; do not rely on FUSE), then `./generate.sh` from the repo root. Setup details are in `README.md`.

`a3.py` team specs: the two positional arguments are team names and must differ. Code is chosen with `--left` and `--right`.

| Spec | Code |
|---|---|
| omitted | `src/student/agent.py`, class `Agent1` |
| `:Agent2` | same file, class `Agent2` |
| `full` | HELIOS reference used in grading |
| `path/to/agent.py` | that file, class `Agent1` |
| `path/to/agent.py:Alpha` | that file, class `Alpha` |

```bash
python3 a3.py doctor
python3 a3.py match MINE SIMPLE --right :Agent2
python3 a3.py match MINE FULL --right full
python3 a3.py why
python3 a3.py why --list
python3 a3.py why -t MINE --stack chase
python3 a3.py watch
```

`base.conf` sets `a3::team_size = 5`, match CPU budget 75 s, ceiling 1000 ms, hard cutoff 1500 ms, max 5 cutoffs, half length 75 (with `simulator_step = 100` this is the 1500-step match), fullstate on both sides, offside on, no extra halves, no penalty shootouts. Formation for 5 players is `4-3-3-5aside`.

If UDP 6000 is busy, pass `-p` with another port. Traces are on unless `--no-trace`. Replays land in `logs/*.rcg`. `why` reads `runlogs/trace`.

A match is slow. Do not start one unless the student asked to run it or a change needs a behaviour check. Prefer reading the trace of the last match over launching a new one.

## What to build

Work in this order. Do not skip to a full-pitch search.

1. Against `Agent2`, progress the ball and score. The starter already shoots, passes, and dribbles; the first real gain is a pass and shot evaluation that uses the keeper, the offside line, and whether a teammate or opponent reaches the ball first.
2. Then defend: one interceptor, not four; block or mark using opponent positions; fall back to `home_position`.
3. Formal model, then search. State is player and ball positions and velocities (use the world model; do not discretise the whole pitch). Actions are the API above, with continuous parameters replaced by a small candidate set: `points_around` for passes, a few dribble rays, a few shot targets, intercept / tackle / home / block for off-ball players.
4. The search should consider opponent replies, not only our own utility. Course tools: depth-limited search, alpha-beta, move ordering, evaluation functions, iterative deepening, and cutting the tree when the budget drops. Quiescence or a one-ply race (`ball_reach_steps`, `predict_opponent_reach_step`) is more useful than a deep tree of dashes.
5. Evaluation ideas that stay inside the model: progress toward their goal, pass completion (receiver reach vs opponent reach), shot angle versus keeper, offside and out-of-bounds penalties, our chance to intercept, stamina, cards and fouls. A weighted sum is an evaluation function for search, not a replacement for search.
6. Off-ball players must compute the same role assignment from shared observations (nearest interceptor, markers, formation). Independent greedy chase is the starter's main defensive bug.
7. After it beats `Agent2`, play `--right full` and fix what the reference punishes: telegraphed through balls, all four players leaving shape, shots straight at the keeper, back-passes, reckless tackles.

Sampling: start near the starter's 12 points at 2 m and three dribble angles. Increase `n` only while `decision_remaining_ms` stays comfortable. Record the choice with `note` so `a3.py why` shows which branch fired.

## Implementation notes for agents

- Subclass `StarterAgent` or `Agent`. Overriding `on_ball` and `off_ball` on `Agent1` replaces the starter for those phases. Calling `super()` is fine while a phase is still unfinished.
- Filter teammates and opponents with `uniform_number > 0`. Skip the goalkeeper as a pass target (`is_goalie`) unless you have a reason; a pass back to the keeper can concede an indirect free kick.
- `kick` targets should be points a teammate can reach before an opponent, inside the pitch, and not beyond `offside_line_x` when the receiver would be offside.
- `exist_opponent_in` takes a region such as `Sector2D(ball, inner_r, outer_r, start_deg, end_deg)`.
- Do not start a NumPy-style vectorised search over thousands of points in one call near the deadline. The cutoff cannot interrupt a single C-level call. Prefer many small Python iterations that check the budget.
- Do not add comments that narrate the code. Do add `note` labels at decision points; they are the debugger.
- After a behaviour change, say which command would show it (`match` vs `:Agent2` or `full`, then `why`). Run a match only when that is in scope.
- When asked to update `report.txt`, keep it under two pages, lead with names and entry numbers, and describe the model, the action abstraction, the search, the evaluation, and the budget cutoff. No code dump.

## Files

| Path | Role |
|---|---|
| `notion-page.pdf` | Assignment statement |
| `src/student/agent.py` | The only implementation file. `Agent1` is submitted |
| `src/student/interface.py` | API, world model, starter policy. Read-only |
| `src/utils/tools.py` | Helper implementations behind `Tools`. Read-only |
| `a3.py` | `doctor`, `match`, `why`, `watch` |
| `base.conf` | 5-a-side, budgets, fullstate, offside |
| `README.md` | Install and first match |
| `requirements.txt` | Environment. `scipy` listed there is still forbidden |


---

# Part B. Plan 2 — play good football first

Source: `plan2.md`

# Plan 2: play good football first, then put it in the agent

A fresh strategy, built only from:

- the repo as it was at the initial commit `508c1a1`. The framework files are byte-identical at HEAD (`git diff 508c1a1 HEAD` on `src/student/interface.py`, `src/student/framework/`, `src/decision_makers/`, `src/behaviors/`, `src/strategy/`, `a3.py`, `base.conf` and `server.py` is empty), so the links below point at the live copies;
- the assignment statement (`notion-page.pdf`);
- new measurements taken on 25 Oct 2026: 23 matches and drills played from a clean copy of the initial commit;
- an **improvisation round** the same day: a throwaway prototype team that plays this plan's football, improved over four rounds. It played 39 valid matches against HELIOS, 3 against Agent2 or the starter, and 3 more drills (§2.5). The prototype found five things the first draft got wrong or missed. Those corrections are folded into §0–§9 and marked **[R]**.

Nothing from `plan.md`, `handover.md`, `analysis/`, `report.txt` or any of our agent versions was read or used.

Contents

0. The plan on one page
1. Pitch report: the rules of *this* football
2. Scouting: HELIOS, the starter, the goalkeeper, the unknown opponents, our own prototype (§2.5), the combination with the live agent (§2.6), and the tactical-foul round (§2.7)
3. Our game model: how a good human team would play this game (§3.10: improvised tactics and where each stands)
4. From a footballer's head to the agent
5. Principle → mechanism → test
6. Everything we considered, ranked
7. Build order with gates (Sun 25 Oct → Thu 29 Oct)
8. Experiments still to run
9. Risks and guardrails
- Appendix A: how the numbers were measured
- Appendix B: football ↔ code glossary

---

## 0. The plan on one page

**The game we are actually playing.** Five-a-side on a full-size pitch (105 × 68 m). Each side has four outfielders plus an automatic goalkeeper, and that keeper is the same for every team. Four players cannot cover 7,000 m², so there is space everywhere. The ball moves three times faster than a player. A sprinting player is empty after about 10 seconds. The keeper catches everything from distance and is beaten almost every time from close in.

**Five measured facts that shape everything**

1. **The keeper decides where we may shoot.** We shot at the far corner (away from the keeper) at full power from fixed spots:
   - 8–16 m from goal centre: 31 of 31 scored.
   - 16–20 m: 73%.
   - 20–24 m: 56%.
   - 24–29 m: the starter went 0 for 18; every shot was caught.

   → We shoot only from the **golden zone** (≤ 16 m, central, plus **[R]** the byline corner, fact 6). The whole attack exists to get the ball there.
2. **HELIOS presses with everyone and leaves the back door open.** When the opponent has the ball in its own half, HELIOS's deepest outfielder stands in that half (median x = +6.8 in HELIOS's frame). That leaves 50–60 m of empty grass behind, and their keeper stays on his line (x ≈ −49.5). → A ball **in behind** to an onside runner is our main weapon.
3. **HELIOS scores from the flanks and from scrambles.** Of the 15 goals in HELIOS-vs-HELIOS matches:
   - 7 came from wide play: a carry down the wing, then a cut-back or square ball to a runner.
   - 4 came from loose balls in the box.
   - 3 came from central carries.

   → We defend the middle and the cut-back zone, not the ball.
4. **The starter loses 0–6 because it swarms.** Its four players defend in a 6 × 5 m blob round the ball, so any pass beats all of them. → One player presses; the rest hold shape.
5. **Tackling is expensive, and fouls are easy to give away.** Any tackle that isn't a foul freezes the tackler for 10 cycles, whether it wins the ball or not. **[R]** An ordinary tackle (`foul=False`) is still called a foul half the time when it goes through a running dribbler from behind. Only `foul=True` can bring a card here. HELIOS commits 1–7 fouls per match and collected 1–3 yellow cards per team in mirror matches. → We win the ball by attacking it and tackling from the front or side, never through a player's back, and never with `foul=True`. Fouls and cards are tournament tiebreakers.

**[R] Four more facts from the improvisation round (§2.5)**

6. **From the byline corner of the box, shoot wherever the keeper isn't.** From (49, ±13): near post 8 of 8, far post 0 of 5. **[R2]** Re-checked through the live agent's shot model: that split came from where the keeper happened to stand. With him central or on the far side, the near post was open (model 0.93, far post 0.03). With him on the near post, every option was dead (≈ 0.03). v12's shot model already predicts both cases, so this is evaluation, not a new behaviour.
7. **Possession must be worth something in itself.** When the evaluation valued only field position, the prototype gambled: 22% possession, and the same through ball after kick-off lost five times out of five. Giving possession its own value and adding a forward gradient took it to 49% possession.
8. **The leak is free runners in the box.** In 25 of the 28 final passes before HELIOS scored against our best prototype, the receiver had no defender within 3 m. In 18 of those 28 the passer was wide near our byline. The prototype's changes, ball-winning pressing above all, cut goals against from 5.8 to 2.75 per match. Marking the box is the next problem (§8, E-12).
9. **Our own actions can burn a player out.** `intercept`, `dribble` and full-power runs ignore the stamina safety floor. Prototype strikers fell as low as stamina 41, and finished matches at effort 0.60 and recovery 0.82, permanently slower. Hard stamina rules (§3.8) cut that to 0 cases in 48 player-matches.

**Our game model (how we play)**

- **Out of possession:** one presser who attacks the ball **[R]**, one cover, one guard on the golden zone and the cut-back lane, and one marker who doubles as the out-ball. Stay goal-side and inside; cover our near post when their winger reaches our byline **[R]**. Let them shoot from distance.
- **In possession:** keep the ball unless a pass is worth the risk **[R]**. The first look is *behind the line*. If that's off, go wide and reach the byline corner: shoot at the near post, else cut back to an arriving runner **[R]**. Shoot only from the golden zone, away from the keeper. Always keep one player behind the ball.
- **Transitions:** on a regain, play forward at once if the runner is on. On a loss, the nearest player presses for a moment and everyone else gets goal-side.

**How it becomes an agent.** Football knowledge supplies the four things a search needs, and the search does the choosing:

1. the **option generator**: what a good player would consider;
2. the **evaluation function**: how a coach judges a situation;
3. the **opponent model**: who reaches the ball first, from exact physics;
4. **shared conventions**: roles that every player computes identically, because nobody can talk.

On the ball we run a one-ply expectimax over a few hundred to a thousand options, going two-ply in the final third when there is time. Off the ball we solve an exact role assignment (4! = 24 permutations) and run a sampled positioning search for each role. This is the "formal model + search" the assignment asks for, not a hard-coded playbook.

**[R] Where a crude version of it stands.** The roughest version of this plan (§2.5, prototype 3D, ~530 lines, 2% of the CPU budget):

| Opponent | Matches | Result |
|---|---|---|
| HELIOS | 12 | 0.42 scored, 2.75 conceded per match (starter: 0 and 5.8) |
| Agent2 | 1 | 6–0 (starter: 0–0) |
| Starter | 1 | 3–0 |

It still loses to HELIOS. The gap is now specific: free runners on cut-backs (fact 8), and an attack that reaches the golden zone too rarely.

**[R2] Measured properly, the prototype is worse than the live agent.** On the repo harness (`dev/batch.py`: sides alternating, 4 s stagger) prototype 3D scored:

| Opponent | Matches | Prototype 3D | v12 (live) |
|---|---|---|---|
| HELIOS | 36 | **−3.25 ± 0.25** (scored 0.08, conceded 3.33) | −2.88 ± 0.19 (60 matches) |
| Starter | 12 | +3.92 | +3.80 |
| Agent2 | 12 | +7.42 | +9.55 |

The 12-match −2.33 was the winner's curse that `dev/RESULTS.md` round 4 warns about. §2.6 has what happened when its ideas were added to v12 instead.

**Build order:** finishing → ball-carrier search → defensive shape → off-ball attack → transitions → time budget and robustness. Each step has a match-based gate (§7).

---

## 1. Pitch report: the rules of *this* football

Every row is checked against the source or measured. "Coach's reading" is what a human coach would say about it.

| Fact | Value | Evidence | Coach's reading |
|---|---|---|---|
| Players | 4 outfielders we control + framework goalkeeper (`helios_goalie`) | [goalie_decision_maker.py](src/decision_makers/goalie_decision_maker.py), [interface.py:1-27](src/student/interface.py#L1-L27) | The keeper is a fixed, known opponent for *every* team, so we can study him once |
| Pitch | 105 × 68 m; goal 14.02 m (posts at y = ±7.01); penalty area 16.5 m deep (x ≥ 36), 40.3 m wide | rcg `server_param` line | ~1,750 m² per outfielder. Space is cheap |
| Match length | 2 × 750 cycles (100 ms each); no extra time; a draw stands | [base.conf](base.conf), PDF | 150 s of football. Every attack counts |
| Dead time | Each kick-off waits 45 cycles before play-on; free kicks ~15 | rcg playmode lines | The team that concedes loses ~4.5 s per goal |
| Player speed | Top ≈ 1.0 m/cycle (measured p99 = 1.00); from rest 0.60, 0.84, 0.94, 0.97 … | `player_type`: dash_power_rate 0.006, decay 0.4, speed_max 1.05; measured over 100k steps | ~10 m/s; full speed after ~3 cycles |
| Ball speed | Max 3.0 m/cycle, decay 0.94 per cycle: 13 m in 5 cycles, 23 m in 10, 35 m in 20, 50 m at most | `server_param` ball_speed_max 3, ball_decay 0.94 | A full-pace pass stays ahead of any sprinter for ~45 m. **Move the ball, not the man** |
| Turning while running | Turn per cycle = 180° / (1 + 5 × speed): 180° standing, 51° at 0.5 m/cycle, 30° at full speed | inertia_moment 5, `effective_turn` in [tools.py](src/utils/tools.py) | A defender sprinting at you can't turn. Play behind him or go past him |
| Kickable radius | 1.085 m (player 0.3 + margin 0.7 + ball 0.085) | `player_type` | A dribbler is exposed between touches |
| One kick | Adds at most 2.7 m/cycle, less if the ball isn't in front and close; 3.0 needs a moving ball or 2–3 touches | ball_accel_max 2.7, kick_power_rate 0.027 | Setting the ball first buys power (see §2.3: set-and-strike 11/11 vs one-touch 7/9 at 16 m) |
| Kick noise | Max noise = 0.1 × (power/100) × (pos_rate + speed_rate), random direction. Typically 0.05–0.10 m/cycle at full power, up to ~0.15 for a fast ball badly placed: about ±1–3° on a shot | rcssserver `Player::kick` | Aim 0.7–1 m inside the post; a settled ball is more accurate than a first-time hit |
| Stamina | Max 8000. Recovery +45/cycle. Full sprint costs 100/cycle (net −55). Full tank to the floor (~2450) in ~100 cycles; floor back to full at rest ~125 cycles | `server_param`; measured floors 2446 | **Legs are the scarce resource.** A team that chases everything is walking by the end |
| Speed when tired | Stamina < 2600: median step 0.45, p90 0.63 m/cycle (fresh: p90 0.95–1.0) | measured, 23 matches | A tired defender is 40% slower. The starter's four were all at the floor by full time |
| Burn-out **[R]** | The ~2450 floor is not guaranteed for our actions. `intercept`, `dribble` (always dash 100) and `go_to_point(…, 100)` took a prototype striker to stamina 41; he finished with effort 0.60 and recovery 0.82. Recovery lost below 2400 never comes back | measured (prototype v2, final-frame `(s …)` values) | A player run into the ground stays slow for the rest of the match. Protect him (§3.8) |
| Pass pace **[R]** | To arrive at speed v_end, kick at v0 = 0.06·d + v_end (exact for decay 0.94). A firm 15 m pass is 2.1 m/cycle, 25 m is 2.7; nothing longer than ~30 m can arrive firm. A 39 m ball at full power takes 27 cycles and arrives at 0.6 m/cycle | algebra on ball_decay; prototype v1's slow passes completed 1 of 8 at 10–20 m | Pass firmly. Long balls are slow balls; anything over ~30 m is a race defenders often win |
| Tackle success | 1 − (x/2.0)⁶ − (\|y\|/1.25)⁶, ball offset in the tackler's body frame. Ball behind = fail (tackle_back_dist 0). 1.0 m ahead → 98%, 1.5 m → 82%, 1.8 m → 47%, (1.0, 1.0) → 72% | rcssserver `Player::tackle`; tackle_dist 2, tackle_width 1.25, exponent 6 | Only tackle when you're right on the ball |
| Tackle cost | Every tackle that isn't a foul freezes the tackler for 10 cycles, **win or lose** | rcssserver: `M_tackle_cycles = tackleCycles()` before the success draw | A missed tackle = 10 m of lost running. **Stay on your feet** |
| Foul **[R]** | `foul=True` on an opponent who can kick the ball: called with probability 0.5 → free kick + **yellow**. Foul tackles use exponent 10 (easier) and no freeze. `foul=False`: still called a foul with probability 0.5 when the victim has the ball, is dashing, stands between the tackler and the ball (within 0.6 m of that line) and faces the ball, i.e. a tackle through his back. No card, because red_card_probability = 0 gates it. The prototype gave away 1.2 fouls per match this way | rcssserver `Referee::checkFoul`; foul_detect_probability 0.5; [interface.py:466-469](src/student/interface.py#L466-L469); measured | Never tackle from behind. Fouls give away free kicks and tiebreakers; two yellows means 4 v 5 |
| Backward tackle power | max_back_tackle_power = 0, so a tackle aimed behind you should carry little or no force | `server_param`; inferred from the rcssserver power formula, not yet measured (§8, E-6). The [interface.py:460-464](src/student/interface.py#L460-L464) docstring assumes a different setting | Tackle forward or sideways |
| Offside | On. Not offside in your own half. Kick-off offside forbidden. With offside_active_area_size 2.5, we believe an offside player is only penalized when he comes within 2.5 m of the ball | [base.conf](base.conf), PDF; to verify (§8, E-10) | A runner must be onside **when the pass is played** |
| No penalties | A foul in the box gives an indirect free kick; back-pass rule on (back_passes 1) | PDF; `server_param` | Never pass back to our keeper |
| Goalkeeper | Catch probability 1 inside a 1.2 m area. Stays near his line (median x −49.5 whatever the ball does). After a catch he kicks to (−10, ±25) in his own frame, on the flank opposite the ball, at 2.7 m/cycle | [goalie_decision_maker.py:59-62](src/decision_makers/goalie_decision_maker.py#L59-L62); measured | Unbeatable from range, beatable close in. His clearance lands where we can stand |
| Keeper clearance in practice | Against Agent2, the starter won all 8 of the keeper clearances we inspected. Six of them came around x = −20 in the keeper's frame (~32 m from his goal), 16–23 cycles after the kick | measured (`s_vs_still_1`) | A regain in their half if we pre-position |
| Set pieces | `helios_set_play` for every team; our code runs only in PlayOn | [set_play_decision_maker.py:21](src/decision_makers/set_play_decision_maker.py#L21), [interface.py:5-10](src/student/interface.py#L5-L10) | Restarts are identical for all; only open play separates teams |
| Information | Full state, exact; no communication; per-player memory only | [interface.py:28-31](src/student/interface.py#L28-L31), [interface.py:209-221](src/student/interface.py#L209-L221) | A perfect shared picture. Coordination = everyone computing the same plan |
| Thinking time | 75 s CPU per player per match (≈ 50 ms per cycle on average); 1 s wall per decision; 5 cut-offs = benched; module loading is charged | [base.conf](base.conf), [runtime.py](src/student/framework/runtime.py) | Plenty for careful search when spent where it matters |
| Search cost (this machine) | One candidate pass rolled out over 40 cycles against 9 players: 25 µs (early exit) to 55 µs (all reach times), plain Python floats. pyrusgeom vectors 48 µs; a single-candidate numpy rollout 580 µs | measured | ~1,000 options in 50 ms. Use plain floats, not numpy, for small arrays |
| Libraries | Standard Python + numpy only (scipy blocked; raw protobuf blocked) | [runtime.py:342-344](src/student/framework/runtime.py#L342-L344), PDF | — |
| Exceptions | A traceback reaches the team's output (logger level INFO), and `a3.py` marks the match **INVALID** | [a3.py:382-393](a3.py#L382-L393), [server.py:21](server.py#L21) | Every decision must catch its own errors and fall back to a safe action |

---

## 2. Scouting

### 2.1 HELIOS (`--right full`): the one TA opponent we can watch

Sample: 6 matches starter vs HELIOS and 6 HELIOS vs HELIOS. Code: [bhv_kick_planner.py](src/behaviors/bhv_kick_planner.py), [move_decision_maker.py](src/decision_makers/move_decision_maker.py), [src/formations/4-3-3-5aside/](src/formations/4-3-3-5aside/).

**Results.** vs the starter: 6–0, 6–0, 4–0, 5–0, 7–0, 7–0 (5.8 goals per match). Mirror matches: 2–0, 3–2, 2–0, 1–0, 1–1, 2–1, about 2.5 goals per match in total. Possession against the starter is ~56–63%.

**How HELIOS attacks**

- **On the ball** it runs the C++ chain planner: lead, through, direct and simple passes, short and long dribbles, crosses, all scored with opponent-distance penalties. It shoots first if `helios_shoot` finds a course.
- **Passing:** 22–25 completed passes per match against the starter, averaging 14 m.
  - Completion vs the starter: 97% at 10–20 m, 100% at 20–30 m, 92% at 30 m+.
  - Completion in mirror matches: 72–76% at 10–20 m.
  - Passes received behind the last outfield defender: 93% complete vs the starter (n = 29), but only 34% and 44% in mirror matches (n = 35, 39).
- **Dribbling:** 59–76 own-touches per match. The ball moves at a median 0.77 m/cycle between touches. Half of all dribble runs (44 of 88) use the wide channels (|y| > 15).
- **Shooting:** almost always from x ≥ 37 (≤ 16 m out). Against our keeper it scored 15 of 16 shots taken from 10–18 m.
- **Goal patterns** (15 mirror goals):

  | Pattern | Goals | Example sequence (team frame) |
  |---|---|---|
  | Wide carry → cut-back / square ball to a runner | 5 | #3 down the left (17, −29) → #5 (39, −18) → #4 shoots from (42, 4) |
  | Wide carry → shot from the side of the box | 2 | #4 (40, 23) → (51, 16) → shot |
  | Central carry from ~25 m to ~13 m | 3 | #5 receives at (24, −3), carries to (39, 0), shoots |
  | Loose ball / scramble in the box | 4 | single touch at (45, 0) |
  | Long shot (23 m) | 1 | — |
- **Speed:** HELIOS scores a median 83 cycles after winning the ball against the starter, and 30–49 cycles in mirror matches. In mirror matches, 10 of 15 goals followed a regain in the attacking third (pressing, second balls, failed clearances).

**How HELIOS defends**

- **Shape:** a ball-following zonal block from the formation files, with nearly identical offense and defense shapes. Their "centre-back" #2 sits at x ≈ −15 when the ball is at midfield and at x ≈ 0 when the ball is at their x = 40.
- **Distance to the ball:** while the opponent has it, the nearest defender is a median 5.9 m away (p25 4.5) and the second 9.5 m. On average 1.67 defenders are within 10 m. They **stand off**; they do not engage tightly.
- **No man-marking.** Off-ball HELIOS players either intercept (if they reach within 3 cycles, or are the fastest and within 3 cycles of the first opponent), block, or go to their formation spot. Source: [move_decision_maker.py:66-73](src/decision_makers/move_decision_maker.py#L66-L73).
- **The block assumes a dribble straight at goal centre at 0.7 m/cycle**, and it treats every player as covering 1 m/cycle. A carrier who moves diagonally or wide breaks that prediction ([bhv_block.py](src/behaviors/bhv_block.py)).
- **Height of their last line**, in HELIOS's own frame, while the opponent has the ball:

  | Ball x (HELIOS frame) | Deepest outfielder | 2nd deepest | Keeper | Space behind the deepest | Outfielders goal-side of ball |
  |---|---|---|---|---|---|
  | −52 to −37 (their box) | −46.7 | −42.6 | −51.1 | 6 m | **0.35** |
  | −37 to −22 | −31.6 | −27.9 | −49.5 | 21 m | 1.61 |
  | −22 to −7 | −16.2 | −13.2 | −49.4 | 36 m | 1.70 |
  | −7 to +7 (midfield) | −11.7 | −4.8 | −49.5 | 41 m | 2.69 |
  | +7 to +22 (our half) | **+6.8** | +10.7 | −49.5 | **59 m** | 2.07 |
  | +22 to +37 | +3.5 | +18.8 | −49.5 | 56 m | 3.29 |
  | +37 to +52 | −1.8 | +33.9 | −49.5 | 51 m | 3.59 |

  Read this as a coach. When we have the ball in our half, all four HELIOS outfielders are in our half as well. A striker standing at the halfway line is onside (his own half) and goal-side of every one of them, with ~50 m of grass and a keeper who won't come out. When we reach their box, on average fewer than one defender is between the ball and the goal.
- **Tackling and fouls.** HELIOS tackles when success ≥ 0.8 (`helios_basic_tackle`). It makes 1–13 tackles per team per match and 1–7 fouls per match. Mirror matches gave 1–3 yellow cards per team. Against the starter, 14 of HELIOS's 25 tackles were called as fouls. With the referee spotting only half of foul tackles, that is consistent with nearly all of them being foul tackles. Only `foul=True` tackles can be fouls, so HELIOS is choosing to foul. That is our reading of the numbers; the proxy source isn't in the repo. Against HELIOS we will win free kicks, and they will pick up cards.

**Weaknesses to exploit, ranked**

1. Space behind the press (§3.3 P2).
2. An under-defended box once we get there (0.35 defenders goal-side).
3. No tracking of runners, because they defend zonally.
4. A keeper who stays home and is beaten inside 16 m.
5. Their fouls, which give us free kicks and cost them cards.
6. The block's wrong model of where the dribbler goes.

### 2.2 The starter: what not to do

Sample: 6 matches vs HELIOS and 1 vs Agent2. Code: [interface.py:535-678](src/student/interface.py#L535-L678).

- **Results:** 0 goals in 7 matches; 35 conceded in the 6 against HELIOS; 0–0 against Agent2, which never moves.
- **Shooting:** `shoot()` fires from anywhere inside 25 m of goal centre at the far post relative to the *ball*, not the keeper ([interface.py:558-572](src/student/interface.py#L558-L572)). Against Agent2: 18 shots from 24–29 m, all caught.
- **Passing:** 74–79 completed passes per match averaging 6–7 m. Only 9–15 go forward more than 5 m. Turnovers happen mostly in midfield (8–12 of each match's 12–17). It's sideways football with no penetration.
- **Defending:** every player not intercepting runs to the *same* block point 8 m goal-side of the ball ([interface.py:653-669](src/student/interface.py#L653-L669)). The measured shape while defending is 5.9 m deep × 5.3 m wide, with 2.8 players within 10 m of the ball. One cut-back or switch beats the whole team; that is how HELIOS scores.
- **Home positions:** `Tools.home_position` for our team is *not* the HELIOS formation. It's a linear box per role ([starter_strategy.py:92-104](src/strategy/starter_strategy.py#L92-L104) via `ROLE_MAP` in [formation_file.py:9](src/strategy/formation_file.py#L9)). With the ball at the centre spot it gives CB (−31, −5), wide players (−7.5, ±15) and CF (25, 0), which is 56 m deep with an isolated striker. It is also asymmetric: the CB sits 5 m to the left.
- **Stamina:** all four players hit the stamina floor (2446) by full time; HELIOS's lowest players sit at 2446–4979.

### 2.3 The goalkeeper: a measured shooting map

The drill (throwaway, scratchpad only): a player carries the ball to a fixed spot against Agent2 and shoots at full power at a point 0.7 m inside the post on the side away from the keeper. That's one match per spot; each attempt restarts after the goal or the keeper's clearance.

| Spot (x, y) | Distance to goal centre | Kick | Attempts | Goals |
|---|---|---|---|---|
| (44.5, 8) | 11 m, 45° | one-touch | 8 | 8 |
| (40.5, 0) | 12 m, central | one-touch | 11 | 11 |
| (40.5, 12) | 17 m, 45° | one-touch | 6 | 4 |
| (36.5, 0) | 16 m, central | one-touch | 9 | 7 |
| (36.5, 0) | 16 m, central | `kick(…, 1)`, up to 3 touches | 11 | **11** |
| (36.5, 10) | 19 m, 32° | one-touch | 13 | 10 |
| (32.5, 0) | 20 m, central | one-touch | 11 | 8 |
| (32.5, 10) | 22 m, 27° | one-touch | 13 | 6 |

Binned by the actual shooting position (82 attempts):

| Distance | Conversion |
|---|---|
| 8–12 m | 8 of 8 |
| 12–16 m | 23 of 23 |
| 16–20 m | 24 of 33 (73%) |
| 20–24 m | 10 of 18 (56%) |

In real matches (73 attempts): 12–16 m 96%, 16–20 m 79%, 20–24 m 38%, 24–28 m 0 of 12.

**Coaching rules that follow**

- Inside 16 m and central: shoot. If nobody is within ~3 m, take the extra touch and hit it at 3.0 m/cycle.
- 16–20 m: shoot only across the keeper with a clear lane, or when no better option exists.
- 20–24 m: a last resort.
- Beyond 24 m: never. It's a turnover with extra steps.
- Tight angles (45° at 17 m) drop to ~2 in 3. Cut inside before shooting.

A simple race model ("can the keeper reach some point of the ball's path before the ball?") already separates most outcomes in match data. It overrates the keeper in the drills, so the real model must be **calibrated on this table** (§8, E-3).

**[R] The byline corner and the cut-back** (improvisation round, one match each against Agent2):

| Drill | Attempts | Goals |
|---|---|---|
| Carry to (49, ±13), full power at the **near** post (y = ±6.3, same side) | 8 | **8** |
| Same spot, full power at the **far** post | 5 | 0 |
| Carry to (47, ±15), firm cut-back to (40, ±1), runner shoots first time | 14 cut-backs → 8 shots | 5 |

From the byline the keeper covers the far post and leaves the near post open, the opposite of the human instinct. So the golden zone has two parts: inside 16 m centrally, and the byline corner of the box with a near-post finish. A cut-back (5 goals from 14) is the second choice from there, not the first. Defensively it means **someone must cover our near post** whenever their winger reaches our byline.

### 2.4 What we can't see: the other TA agents and the class

About 70% of the grade is head-to-head matches against several TA agents, and only HELIOS is visible to us. The tournament (30%) is best-of-3 against students. Tiebreakers: goal difference, then goals scored, then fewer yellow cards (a red counts 2.5), then fewer fouls (PDF).

All opponents share our physics, keeper and set pieces, so they differ only in open play. Expect everything from static and starter-like teams, through HELIOS-like zonal pressers, to "park the bus" teams with no space behind. So every exploit must be **state-conditioned**. For example, "ball in behind" fires only when the computed space and race say it's on, so against a deep team it simply never fires and the wide/cut-back game takes over (§3.9).

### 2.5 [R] Playing the plan: four quick prototype rounds

To test the football instead of arguing about it, we built a throwaway team that plays this plan in crude form (scratchpad only; the repo's agent is untouched):

- **On the ball:** one-ply expectimax over shots, passes to feet, lead passes, carries, holding and clearing.
- **Phase:** a shared reach-time model decides whether the ball is ours, theirs or contested.
- **Off the ball:** an exact 24-permutation role assignment.
- **Out of possession:** presser, cover, guard and marker.
- **In possession:** runner on the last line, support, anchor.

Each round fixed what the previous one exposed. All matches are against HELIOS unless marked.

| Round | What changed | Matches | Scored–conceded per match | Possession | What it taught us |
|---|---|---|---|---|---|
| Starter | — | 6 | 0 – 5.8 | ~40% | Swarming, long shots, sideways passes |
| v1 | The plan as first written: golden-zone shooting, roles, through balls | 1 | 0 – 4 | 22% | Beat Agent2 9–0. With no value for possession, 0.01-rated gambles won: the same through ball after our kick-off lost 5 times out of 5, and slow passes completed 1 of 8 at 10–20 m |
| v2 | Possession base value, firm passes (v0 = 0.06·d + 1.2), near-post pressing | 14 | 0.14 – 3.1 | ~43% | Kept the ball, but went sideways: 291 passes under 10 m and 4 shots in 8 matches. Players burned out (stamina 41; effort 0.6 and recovery 0.82 at full time) |
| v3 (A/B/Z) | Forward gradient in the value, hard stamina rules; box man-marking (A) or near-side guard (B) | 3 / 2 / 1 | 0.33 – 3.2 (all six) | — | Marking variants didn't change goals against. Stamina rules worked |
| v3C | Ball-side marking of every runner near our box | 6 | 0.17 – 3.7 | — | No better. HELIOS's runners arrive late from deep |
| **v3D** | **Attack the ball, not the man**: presser goes to where the ball will be in 2 cycles and tackles at ≥ 0.75; cover blocks the dribble path | **12** | **0.42 – 2.75** | **49%** | Best so far, including the first draw (2–2). 14 regains per match. But 1.2 fouls per match from tackles through the back, and receivers still free on 25 of 28 goals |

How sure we are:

- Per-match goal difference has a standard deviation of 1.0 (v2) to 1.4 (v3D). v3D vs v2 (−2.3 vs −3.0 goal difference per match) is about 1.4 standard errors apart: suggestive, not proven. The E-12 variants need 20+ matches each.
- The starter → v3D gap (−5.8 → −2.3) is far outside the noise.

**What this changes in the plan**

- **§4.4:** the evaluation must give possession its own value and a gradient toward goal.
- **§3.3 P1:** passes must be firm.
- **§3.4 D4:** winning the ball (attacking its next position, tackling from the front or side) beats "jockey and delay".
- **§3.4 D3:** marking the box needs real work; HELIOS's cut-back receivers are free 89% of the time.
- **§3.8:** stamina needs hard rules.
- **§3.3 P3:** from the byline corner, shoot at the near post first.

### 2.6 [R2] Combining with the live agent (v12): what survived

The live agent (v12, `dev/RESULTS.md`) already had several of this plan's ideas:
- a value for possession, measured as the cost of a turnover;
- a shared reach model, so only one player chases;
- firm passes;
- the foul-geometry tackle filter;
- a calibrated shot model.

So each idea it lacked became an off-by-default switch in v12 (`dev/snapshots/v15/`). Each was screened against HELIOS with the repo harness, and the survivor confirmed against all three TA bots:

| v12 + … | Matches vs HELIOS | Δ vs v12 (−2.88 ± 0.19, 60 matches) | Verdict |
|---|---|---|---|
| cut-back guard at (−38, ±6) while their winger is wide in our third | 24 | +0.09 ± 0.37 | neutral |
| presser aims at the ball 2 cycles ahead | 24 | +0.05 ± 0.35 | neutral |
| the prototype's whole zonal defense | 24 | +0.05 ± 0.37 | neutral (so the prototype's deficit was its attack) |
| hard stamina rules, tired players also stop dribbling | 60 | +0.03 ± 0.27; **Agent2 −0.50 ± 0.27** | rejected: dribbling is how we beat static teams |
| **hard stamina rules, dribbles allowed** | **60** | **+0.17 ± 0.26**; starter +0.15; Agent2 −0.10 | **promoted as v16**: burn-out 12/96 → 0/240 player-matches, not worse anywhere |

**Bottom line:**
- None of this plan's tactical ideas measurably beats the live agent's tuned man-marking defense or its attack.
- The one transferable gain was a mechanical defect the plan found: our players burning out because `Action.intercept` always sprints. That fix is now in the real agent (v16).
- The free cut-back runner (fact 8, E-12) is still the main leak, for v12 as well: 48 of its 64 final passes conceded went to a receiver more than 3 m from any defender.

### 2.7 [R3] Box defence, own-third security and the tactical foul (v17 → v18)

**Diagnosis** (12 traced v16 matches, 72 untraced; see `dev/RESULTS.md`):
- In 34 goal sequences, 26 receivers had a marker but only 2 within 2 m. In 5 more, our team had flipped to attack roles on a contested ball in our box.
- 103 of 226 goals against began right after our own touch in our third: the framework clear went inward, tackles went inward, and passes from our corner crossed the box.

**What we tried:** one switch per fix, screened at 24 matches against HELIOS, the good ones confirmed at 60. Box-tight marking, outward tackles, our own wide clearance, no inward passes, a "stay in defence when contested" mode, a cut-back screen and knock-and-run. All were neutral or worse once confirmed, and three of them bundled together were significantly worse (−0.57).

**What worked is the one thing HELIOS does that we never did: the professional foul.**

| v16 + tactical foul | Matches vs HELIOS | GD | Fouls / yellows per match |
|---|---|---|---|
| none (v16) | 100 | −2.85 ± 0.13 | 0.01 / 0 |
| foul in our half, card risk accepted | 100 | −2.47 ± 0.13 (Δ +0.38 ± 0.19, passes the gate) | 1.16 / 0.79 |
| **same, central holders only (\|y\| < 18): v18, live** | **100** | **−2.47 ± 0.14** | **0.36 / 0.18** |

**This reverses the plan's earlier "never foul" rule (D4).** The rule now: foul only when it stops a dangerous central attack in our half; never in our box; never with a card (so never a red). Against the starter v18 is +4.35, with no fouls needed.

---

## 3. Our game model: how a good human team would play this game

### 3.1 Identity

> *Compact and calm without the ball, direct with it. Win it in the middle, hit the space behind fast, and finish only from close range. Never give the ball away near our goal. Never chase in a pack.*

The closest human game is **futsal** (the 1-2-1 diamond, a "fixo" who never leaves, constant rotations) played on a **full-size pitch**, which turns futsal's patient passing into a transition game: long balls, runs in behind, defending space rather than people.

### 3.2 Shape and roles

The base shape is a **1-2-1 diamond**, matching the given roles (#2 CB, #3/#4 wide attacking mids, #5 CF), but roles are re-assigned every cycle by who is best placed (§4.5). That's how futsal teams rotate.

| Role | In possession | Out of possession |
|---|---|---|
| **Anchor** (fixo) | Stays 15–25 m behind the ball, central: rest defense, the safe back pass | Last line. Guards the golden zone and the space behind |
| **Wide L / Wide R** (alas) | Hold width (\|y\| ≈ 20–28) to stretch the zonal block. One offers the short support angle, the far one the switch | Screen the middle. One becomes the presser or cover, depending on which side the ball is |
| **Runner / pivot** (pivô) | On the last defender's shoulder, onside, attacking the space behind; arrives at the penalty spot for cut-backs | First presser on their build-up, the out-ball on a regain (stays onside, near halfway against high lines) |

Against HELIOS the in-possession shape has depth (anchor to runner ≈ 35–45 m) and width (~45 m). Out of possession it shrinks to a ~20 × 25 m block between ball and goal. That's deliberately bigger than the starter's 6 × 5 m blob and more compact than its 56 m-deep home shape.

### 3.3 In possession

**P1. The ball does the running.** A 3.0 m/cycle ball beats any runner for ~45 m. HELIOS completes 97–100% of its 10–30 m passes against a passive defense. So prefer a safe pass over a carry, and prefer the long pass to an onside runner over a string of short ones. The starter's 6 m sideways passes are the anti-pattern.

**[R]** Two refinements:

- **Pass firmly:** v0 = 0.06·d + 1.2 to feet, + 0.8 into a runner's path. A "perfectly weighted" slow pass that arrives with the runner is an interception; v1's slow passes completed 1 of 8 at 10–20 m.
- **Keep passes ≤ ~30 m:** a 39 m ball takes 27 cycles and dies at 0.6 m/cycle.

Keeping the ball has value of its own. A pass that might lose it needs a real gain to be worth playing (§4.4).

**P2. First look: behind the line.** When the opponent's last outfielder is far from his goal (HELIOS: 41–59 m of space whenever we have it in our half or at midfield), the best option is usually a pass into the space behind, to a runner who is onside at the kick and wins the race. Details that matter:

- **Weight:** firm into the runner's path (v0 = 0.06·d + 0.8, **[R]**), with the runner arriving within about a cycle of the ball. The target stays outside the box, because the keeper catches anything that rolls into his area first.
- **Momentum:** play it behind defenders who are running *toward* the ball. At full speed they can turn only 30° per cycle.
- **The finish:** from the reception point, a carry to ≤ 16 m is a ~100% shot.
- **[R] Not straight after our kick-off.** HELIOS's kick-off shape is compact around the centre. The prototype's ball in behind from the centre circle was intercepted 5 times out of 5. Keep it, switch, then look again.
- **[R] What we know so far:** in prototype v2, 67% of the balls received behind HELIOS's last outfielder were completed (n = 42), but few became shots. The runner needs a finishing plan (carry to the golden zone, or the byline near-post shot) and support arriving. E-1 still has to measure goals per ball in behind.

**P3. Width, then the byline.** If the middle is closed, use the flanks, where a 4-man zonal block is thinnest. Half of HELIOS's dribble runs and 7 of 15 mirror goals came this way. Carry to the byline zone (x > 42, |y| 10–20). **[R]** Then, in order of preference:

1. From the byline corner (around (49, ±13)), **shoot at the near post**: 8 of 8 in the drill, 0 of 5 at the far post.
2. If the near post is blocked, cut back along the ground to the penalty-spot area (x 38–44, |y| < 6), where the runner arrives: 5 goals from 14 cut-backs in the drill.

HELIOS's own best pattern is ours too.

**P4. Shoot only from the golden zone, away from the keeper.** See §2.3. The golden zone is ≤ 16 m central **plus [R] the byline corner with a near-post finish**. The aim rule is the same in both: hit the side the keeper isn't covering. That's the far corner from central spots and the near post from the byline. When the shot isn't on, the alternative is a better shot (a square pass, a cut-inside carry), not "something".

**P5. Security in our third.** No pass across the face of our box. Under pressure in our third, clear wide and long, toward the touchline and their half. Never pass back to our keeper (back-pass rule → indirect free kick). Losing the ball near our goal costs far more than the gain from keeping it.

**P6. Always keep one behind the ball.** The anchor doesn't join attacks unless we're chasing the game late (§3.7). HELIOS scores 30–83 cycles after a regain, so a counter with nobody home is a goal.

**P7. Carry into space, release before contact.** With HELIOS standing off at ~6 m, carrying the ball forward is often free. A tackle needs the ball within ~2 m of the defender, though, so release before a defender gets within ~3 m in front. Between touches keep the ball close (short dribble targets) when a defender is near, and push it further when the space is empty.

**P8. Attack the box when a shot or cross goes in.** 4 of 15 mirror goals came from scrambles. On every shot or cross, the runner and the near wide player follow in.

### 3.4 Out of possession

**D1. One presser, not four.** The first defender is whoever reaches the pressure point fastest. **[R]** He goes for the ball's next position to win it, not just to delay (see D4 for the evidence). The second defender covers behind and inside him. The other two protect zones and runners. Target: at most two of our players within 10 m of the ball (HELIOS 1.67; starter 2.8).

**D2. Goal-side and inside.** Every defender stands on the line from his opponent (or the ball) to our goal centre, a little inside it. That shows the carrier to the touchline, away from the golden zone.

**D3. Guard the golden zone and the cut-back lane.** When the ball is in our wide channels inside our half, the guard sits around the penalty spot (x ≈ −41 to −44, |y| < 6). That's where HELIOS's cut-backs and square balls land. When the ball is central, the guard sits on the ball–goal line 14–20 m out to deny the central carry.

**[R] What we know so far about this, our biggest open problem:**

- **Where the receivers really are:** at the final pass, HELIOS's receivers were at x −33 to −46, |y| 0–23 (our frame). That's the whole central and near-side box, not the penalty spot.
- **How free they are:** 25 of 28 had nobody within 3 m, under every marking variant we tried.
- **Why marking failed:** the runners arrive late from midfield, so markers chosen by "closest to our goal" pick the wrong man.
- **Next attempts** (§8, E-12):
  1. track runners from ~30 m out, not from the box;
  2. two bodies in the cut-back zone whenever their winger is past our 18 m line;
  3. **a near-post defender** whenever the ball reaches our byline, since this keeper leaves the near post open (2 of HELIOS's 4 goals against v1).

**D4. Attack the ball, not the man. [R]**

- Win the ball by stepping into the passing or dribbling lane. A dribbler's ball is loose between touches; a pass is a race we can compute.
- The presser's target is **where the ball will be in ~2 cycles**, not a point goal-side of the carrier. The cover blocks the dribble path 5 m behind.
- Tackle at `wm.self.tackle_probability` ≥ ~0.75.
- Measured in the prototype:

  | Defending style | Conceded per match |
  |---|---|
  | "Jockey and delay" (v2, v3A–C) | 3.0–3.7 |
  | Attack the ball (v3D) | 2.75 |

  Against the passive v2 defense, HELIOS lost the ball on a pass a median 3–4 times per match, against 7–65 such turnovers per team in its mirror matches. A team that only delays rarely gets the ball.

  **[R2] This holds only inside the crude prototype.** Inside the live agent's deep goal-side man-marking, both variants were neutral against HELIOS (Δ +0.05 ± 0.35 over 24 matches each, §2.6):
  - aiming the presser at the ball's next position;
  - replacing the whole defense with the prototype's zonal one.

  v12's own tuning had already found that jockeying closer (0.6 m) is worse. So what matters is the defensive structure as a whole, not this one principle.
- **Never tackle through a player's back.** If the carrier is between you and the ball, dashing and facing the ball, the server calls the tackle a foul half the time (v3D: 1.2 fouls per match). Tackle from the front or side; otherwise get goal-side and wait for his next touch.
- **Never** use `foul=True`: free kicks, cards, and lost tiebreakers.

**D5. Let them shoot from distance.** From ≥ 24 m the keeper catches everything, so we don't press shots there. We deny the 14–20 m zone instead. (HELIOS rarely takes long shots, so in practice this means: keep them out of the golden zone and make them recycle the ball, which gives us interception chances.)

**D6. Defend the space behind us too.** Our anchor stays deep enough that a ball over him isn't a free run at our keeper, but no deeper than ~20 m beyond the ball, so the block stays compact. HELIOS completes 92% of its 30 m+ passes against a disorganized team.

**D7. Press on triggers, not all the time.** Press higher with two players only when a trigger fires:

- their keeper's clearance (we know the landing zone);
- a receiver with his back to our goal near the touchline;
- a slow or backward pass;
- a ball heading to a player we can reach in ≤ 3 cycles.

Otherwise hold the shape and save legs (§3.8).

**D8. Offside line as a weapon (later).** All four of us see the same exact state, so we could step up together on their backward passes. It's medium value and risky with an automatic keeper behind, so it comes after everything else works.

### 3.5 Transitions

**T1. Winning the ball: look forward first.** Right after a regain, most opponents are on the wrong side of the ball; HELIOS keeps only its last outfielder near halfway (x ≈ −6 in its own frame) while it attacks. The first options checked are the ball in behind to the runner, and a carry into the space. Only when neither is on do we secure possession.

**T2. Losing the ball: one counter-presses, everyone else recovers.** For a few cycles the nearest player presses the new carrier, but only if he can get there in ≤ 3 cycles and isn't the anchor. Everyone else sprints goal-side immediately. That's one of the few times we spend stamina freely.

**T3. Their keeper has it: set the trap.** His restart goes to (−10, ±25) in his own frame (our x ≈ +10, y ≈ ∓25), on the flank opposite the ball, at 2.7 m/cycle. It gets intercepted roughly 16–23 cycles later. Our nearest wide player and runner pre-position on that line once play resumes. That's a regain 30–40 m from their goal.

**T4. Our keeper has it.** His restart goes to our (−10, ±25), opposite the ball. Our wide player on that side moves to receive it, and the opponent's trap, if any, is visible in the state.

### 3.6 Restarts we don't control

Kick-offs, free kicks, corners and kick-ins are run by the framework for both teams, so we can't change them. We can be ready for the first play-on cycles: the keeper-restart trap (T3/T4), and second balls after their corners (the guard and anchor hold the box and clear wide).

### 3.7 Game management

| Situation | Adjustment |
|---|---|
| Leading, last ~300 cycles | Risk weight ↑: safer passes, clear earlier in our half, two players stay behind the ball, fewer presses |
| Drawing | Default |
| Trailing, last ~300 cycles | Risk weight ↓: anchor allowed into midfield, accept 16–20 m shots, press their build-up with two |
| Trailing by 2+ late | Also accept 20–24 m shots across the keeper (~50%) when nothing better exists |

Tiebreakers reward goal difference first, so we don't sit on a one-goal lead with all four in the box. Scrambles (25% of HELIOS goals) punish that.

### 3.8 Energy management

A full sprint empties a player in ~100 cycles, and a tired player is 40% slower (§1).

- **Sprint (dash 100):** intercepting a ball we can win, the presser's approach, recovery runs after a loss, runs in behind once the pass is on, and the defensive line catching up with the ball.
- **Jog** (power ≈ just enough to arrive in time): everything else, especially the far-side players re-shaping.
- **Keep ~3,500+ stamina** outside decisive moments, so the next burst exists.
- **Measure** stamina at full time and speed in the last 300 cycles.
- **[R] Hard rules, because the framework won't protect us.** `intercept` and `dribble` always sprint, and stamina below 2400 eats recovery permanently. Prototype v2's striker finished matches at effort 0.60 and recovery 0.82. With the rules below, prototype v3D had **0 of 48** player-matches with any recovery loss.
  - Above 3,500: free.
  - 2,600–3,500: dash power capped linearly from 100 down to 30.
  - Below 2,600: cap 30.
  - Below 2,700: no `intercept` (walk to the interception point with capped power) and no `dribble` (pass or hold instead).

### 3.9 Reading the opponent

A human coach watches the first minutes and adjusts. Our agent sees the same thing in the state. The rule stays the same; only the weights shift, all computed from shared state.

| Opponent type | Tell-tale sign in the state | What changes for us |
|---|---|---|
| High press (HELIOS) | Their deepest outfielder > 30 m from their goal while we have the ball | Ball in behind is on often (P2); keeper trap (T3) |
| Deep block / park the bus | Their deepest outfielder < 20 m from goal, 3+ behind the ball | P2 never fires; width and cut-backs (P3), patient carries to the box edge, crash the box (P8) |
| Swarm (starter-like) | 3+ of them within 10 m of the ball | One quick pass out of the swarm, then the far side; their far wing is empty |
| Static (Agent2) | Nobody moves | Carry straight to the golden zone and shoot across the keeper |
| Man-markers | Each of our players has an opponent within ~3 m | Rotations: the runner drags his marker away and the wide player attacks the space left |
| Foulers | Fouls called against them | Carry more in midfield (we win free kicks); keep the ball away from their box edge where they can't foul safely |

### 3.10 [R] Improvised tactics: tricks specific to this game, and where each stands

A human coach's first question about a new league: what is different about it, and how do we exploit that? These ideas come from the mechanics in §1 and the scouting in §2, not from standard coaching.

| # | Idea (coach's words) | Why it should work here | Status |
|---|---|---|---|
| I-1 | **Near post from the byline** | From tight angles this keeper covers the far post | ✅ Tested: 8 of 8 (far post 0 of 5). **[R2]** It depends on where the keeper stands, and the live agent's shot model already handles it |
| I-2 | **Attack the ball, not the man** | HELIOS dribbles with the ball 2–4 m ahead of the carrier; a presser aimed at the ball's next spot nicks it | ✅ Tested: best defense (2.75 conceded per match vs 3.0–3.7) |
| I-3 | **Near-post defender** (I-1 in reverse) | Their wingers reach our byline and score at our near post | 🔶 Seen: 2 of HELIOS's 4 goals against v1; to build |
| I-4 | **Bait the press, then go long** | HELIOS's line follows the ball. Keep it in our half and all four come up; a firm ≤ 30 m ball to a striker parked at halfway (onside in his own half) runs at a keeper who stays home | 🔶 Partly: 67% of balls received behind HELIOS's last outfielder were completed in v2, but they became few shots → E-1 |
| I-5 | **Keeper-clearance trap, both ways** | Each keeper's restart goes to (−10, ±25) in his own frame, opposite the ball | 🔶 Seen: the starter won all 8 of Agent2's clearances we inspected; one prototype goal came from *our* keeper's clearance reaching our striker. **[R2]** We can't pre-position for it: the restart is a set play, so our code isn't called until play resumes |
| I-6 | **Knock-and-run** | Pushing the ball 10–15 m into empty grass and sprinting beats the dribble's 0.77 m/cycle | ⬜ Untested → E-14 |
| I-7 | **Carry off their block's line** | HELIOS's blocker heads for a point on the straight line from the ball to *its* goal centre at 0.7 m/cycle ([bhv_block.py](src/behaviors/bhv_block.py)). A diagonal or wide carry leaves him in the wrong place | ⬜ Untested |
| I-8 | **Overload one flank, then switch** | HELIOS's shape is driven by ball position, so the far wing empties as it shifts | ⬜ Untested |
| I-9 | **Crash the box** | 4 of 15 mirror goals were scrambles | ⬜ Untested in the prototype |
| I-10 | **Make them foul in midfield** | HELIOS foul-tackles when uncarded and outside its own box. Each foul gives us a free kick and costs them a card (tiebreaker) | 🔶 Seen: 1.6–3 HELIOS fouls per match against the prototypes |
| — | ~~Run at their tired legs~~ | Opponents' stamina isn't in the world model (no `stamina` on `Player`, [idl/service.proto](idl/service.proto)) | ❌ Dropped |

---

## 4. From a footballer's head to the agent

### 4.1 How a human decides, and what each step becomes

| Human (every second) | Agent (every cycle) |
|---|---|
| **Scan**: where are the ball, teammates, opponents, the space? | Read the full exact state into plain floats once per cycle: positions, velocities, bodies, stamina, mode, score, time |
| **Know the team plan**: "I'm the left winger; when the ball is on the right I tuck in" | Compute the shared role assignment (§4.5). Every player gets the same answer from the same state |
| **See the options**: pass to feet, into space, through, switch, cut back, dribble, shoot, shield, clear | **Option generator**: football-shaped candidate actions, a few hundred at most (§4.3) |
| **Predict**: "will it get there, who gets there first, where will he be?" | **Opponent model**: exact ball rollout plus a reach-time race for every player (turning and momentum included). This is the opponent's best response for the race to the ball |
| **Value**: "is that a better situation for us?" | **Evaluation function** V(s): the coach's judgment in numbers (§4.4) |
| **Choose** the best risk/reward | **Expectimax**: value = P(success) × V(success) + (1 − P) × V(turnover); pick the max. Look one more move ahead in the final third when time allows |
| **Execute** with the right technique | Map to `Action.*`: weight of pass (`arrive_in`), one touch vs set the ball, dribble target, dash power |
| **Off the ball**: "where should I be to help?" | Role-specific positioning search over sampled points (`Tools.points_around`) scored by the role's value |

### 4.2 The formal model, for the report

- **State s:** ball (position, velocity), 10 outfielders and 2 keepers (position, velocity, body angle, stamina), game mode, cycle, score. It is fully observable and exact.
- **Actions:** for the player on the ball, `kick` (target, arrive_in), `kick_one_step`, `dribble`, `hold`, `clear`, `advance_ball`, `stop_ball`. Off the ball: `go_to_point` (target, power), `intercept`, `tackle`, turns ([interface.py:62-93](src/student/interface.py#L62-L93)). We use them as macro-actions with parameters drawn from the option generator.
- **Transitions:** ball physics are deterministic apart from small kick noise (§1). Players move under known dash, decay and turn physics. Tackles succeed with known probability.
- **Opponents:** policy unknown. For **ball races** we assume a best response: every opponent goes for the earliest point at which he can reach the ball. That is worst-case, i.e. minimax for the race. For **positions after the race** we assume they keep their current shape and drift toward the ball. HELIOS does both, and anything smarter only makes the race assumption more accurate.
- **Reward:** +1 for our goal, −1 for theirs. The evaluation V approximates the expected goal difference of a state over the next few seconds.
- **Search:** depth-limited expectimax over our macro-actions against the opponents' best-response races. It is anytime: iterative deepening on the most promising options while `agent.budget` allows.

This fits the course: adversarial search, evaluation functions, depth limits, move ordering and pruning, anytime search under time limits. It is also what the PDF hints at: "considers the various possible actions for the other team"; "analyse the tradeoff of increasing granularity of the sampling versus increase in branching factor".

### 4.3 On the ball: the option generator and the race

**Options a good player would consider, as generated candidates:**

| Option | Generated as | Typical count |
|---|---|---|
| Shoot | 7–9 aim points across the goal mouth, 0.7 m inside each post; one-touch now vs set-and-strike (`kick(…, 1)`). From the byline corner, the near post is the first candidate (§2.3) | 14–18 |
| Pass to feet | Each teammate's predicted position plus `points_around(r = 1–3 m, n = 4–8)`, at a firm pace: v0 = 0.06·d + 1.2, so `arrive_in` = ⌈log(1 − 0.06·d/v0) / log 0.94⌉ | 30–80 |
| Lead / through ball | Points 5–20 m ahead of each teammate toward goal or space, kept only if he is **onside now** (x < `wm.offside_line_x`, or in his own half) and wins the race | 20–60 |
| Switch | The far-side teammate and the space ahead of him | 5–10 |
| Cut-back | From the byline zone: points in the penalty-spot area (x 38–44, \|y\| < 6) where the runner or support can arrive | 6–12 |
| Carry | 8–16 directions × 2–3 lengths (3, 6, 10 m) | 16–48 |
| Shield | `hold` | 1 |
| Clear | wide and long (`clear`) | 1 |

**The race (success probability)**

1. Roll the ball forward cycle by cycle with decay 0.94.
2. For every player, compute the first cycle he can get the ball within his kickable radius (the keeper's 1.2 m catch area inside his box): the turn cycles from his body angle and speed, then the dash distance.
3. Margin m = (first opponent cycle) − (our receiver's cycle).
4. P(success) = σ(k · (m − m₀)), fitted to observed completions (§8, E-4). Kick noise widens the uncertainty on long passes.

The same race gives the carry's safety (can any opponent reach the dribble path before our next touch?) and the shot's chance (the keeper-and-defender race, calibrated to §2.3).

**Expectimax value of an option**

Q(a) = P(a) · V(state after success) + (1 − P(a)) · V(turnover at the loss point)

The loss point comes from the race: where the first opponent gets it. That makes "losing it near our box" expensive and "losing it at their corner flag" cheap. These are exactly the coach's instincts in P5.

**Search shape (anytime)**

1. Cheap filters first: drop options whose race margin is hopeless. That is move ordering and pruning.
2. Score the rest one-ply.
3. If time remains, deepen the top-k (k ≈ 5–10) two-ply: from the receiver's predicted position, with opponents moved toward the ball at 1 m/cycle, take the receiver's own best option. This finds "pass to the wide man who can cut back" and "pass to the runner who has a shot". It's the agent's version of a third-man run.
4. Stop when `agent.budget.decision_remaining_ms` < ~50, or at a per-decision cap derived from `remaining_ms` (§4.7).

### 4.4 The evaluation function V(s): the coach's judgment in numbers

V(we have the ball at q, with receiver R) =

| Term | Meaning | First version |
|---|---|---|
| **Chance** xG(q) | Probability R scores if he shoots from q now | Keeper-race model calibrated on §2.3, times the defender-block check |
| **Threat** xT(q) | Value of *having the ball* at q, from zones | Hand-made grid first (golden zone high, own third low). Later re-estimated from replays as P(goal within 100 cycles \| controlled in zone), §8 E-9 |
| **Time & space** | How many cycles R has before the first opponent can pressure him | Race margin to R, capped |
| **Bypassed defenders** | Opponent outfielders now between the ball and their goal minus before; "behind the line" bonus | Count from positions |
| **Rest defense** | Do we still have a player goal-side of the ball and central? | Penalty if not (P6) |
| **Danger if lost** | Opponent xT at the loss point | Mirror of xT |

Weights start from football sense and are tuned by match results (§7, B8). The table *is* the coach's playbook, written as numbers, which is why it generalizes better than if-then rules.

**[R] Two lessons the prototype paid for:**

- **Possession needs its own value.** v1 valued only field position (xT). In our half that is ≈ 0 for every option, so a pass with 10% success (q = 0.01) beat keeping the ball (q = 0.004). The result was 22% possession and the same intercepted kick-off pass five times. The fix: V(ours) = 0.08 + gradient + xT, and V(turnover) = −(0.08 + their xT). Every turnover then costs at least ~0.16 goals of swing, about one possession's worth. (HELIOS mirror matches: ~1.25 goals per team from ~15–20 possessions, so ~0.06–0.08 per possession.)
- **Possession needs a pull toward goal.** v2 had the base value but an xT that is flat beyond 35 m. It kept the ball and went nowhere: 291 passes under 10 m and 4 shots in 8 matches. A linear term (+0.12 across the pitch) gives every forward metre a price.

These are the two classic coaching failures, "kick and rush" and "tiki-taka without penetration", reproduced by changing one term at a time. The evaluation has to avoid both.

### 4.5 Off the ball: roles and positions

**Which phase are we in?** This is computed first, from shared state, by every player.

| Phase | Condition |
|---|---|
| **Ours** | A teammate can kick the ball, or our earliest reach time to the ball is at least 2 cycles ahead of theirs |
| **Theirs** | The reverse |
| **Contested** | Otherwise |

When the ball is loose or contested, the teammate with the earliest reach time is the **Interceptor** (the only one who runs `Action.intercept`). The other three take roles for the phase we expect after the race: in-possession roles if we're ahead in the race, defensive roles if not. The 2-cycle margin is my call; tune it in B1.

**Role assignment (exact, every cycle, identical for all four)**

- In possession: Carrier (whoever is on the ball), Support, Runner, Anchor. "Width" folds into Support or Runner depending on ball side.
- Out of possession: Presser, Cover, Guard, Marker / out-ball.
- Each role has a target point computed from the state. Example: the presser's target is where the ball will be in ~2 cycles, nudged goal-side **[R]**; the guard's is the penalty spot when the ball is wide in our third.
- The cost of player i taking role j is his reach time to that target, plus a small stamina term, times the role's priority (the presser's lateness hurts most).
- Try all 4! = 24 permutations and take the minimum total cost; ties go to the lower uniform number. This costs microseconds.
- Natural result: roles rotate as play moves, like futsal rotations, and **never** two chasers or none.

**Positioning within a role (sampled search)**

Each role scores ~8–24 candidate points near its target point (`points_around`, radii 2–8 m) and goes to the best one:

| Role | What its value rewards |
|---|---|
| Support | An open lane from the carrier (race margin along the lane); 8–15 m away at an angle; facing forward; not in front of the carrier's best through-ball line |
| Runner | Onside margin; space ahead (distance to the nearest defender toward goal); through-ball race margin; for cut-backs, arriving at the spot on time |
| Anchor | Goal-side of the ball, central, 15–25 m behind it; covering the most dangerous counter lane |
| Presser | The ball's position ~2 cycles ahead, nudged goal-side **[R]**; arrival time; tackle when ≥ 0.75 and not through his back |
| Cover | 5–8 m behind and inside the presser, cutting the pass to the most dangerous receiver |
| Guard | On the ball–goal line 14–20 m out, or on the cut-back spot when the ball is wide in our third |
| Marker | Goal-side of the most dangerous free opponent at 1.5–3 m, ball-side; becomes the out-ball on a regain. "Most dangerous" = their xT at his spot × how open a pass to him is (race margin) |

### 4.6 Coordinating without talking

People coordinate through calls, eye contact and drills rehearsed in training. Our players coordinate by **running the same deterministic functions on the same exact state**.

1. Team-level decisions (roles, who intercepts, who presses) use only **shared state**, never `agent.memory`.
2. Everyone's reach times come from **one function applied to all players**, self included. Do not mix `wm.intercept_table.self_reach_steps` with `first_teammate_reach_steps`. Each comes from that player's own intercept table, and nothing guarantees two players' tables agree about who is faster. That gives two chasers, or none.
3. Ties break by uniform number.
4. Hysteresis is stateless: swap roles only when the cost improves by a margin (e.g., > 2 cycles). Every player computes that margin from the same state, so everyone switches on the same cycle.
5. **Passes and runs agree by construction.** The runner's run target comes from a shared function, and the carrier's option generator includes "the ball to where the runner is going". Once the ball is kicked, the receiver is simply the fastest teammate to it.
6. Check it in matches: `python3 a3.py why --stack chase` should show 0 cycles with 2+ of our players intercepting.

### 4.7 Spending the thinking time

- **Average budget:** 50 ms per cycle per player (75 s / 1500).
- **Expected cost (estimate, to be measured):** off-ball role assignment plus positioning ≈ 1–3 ms. On-ball search 20–100 ms (400–2,000 options at 25–55 µs each), but only one player is on the ball and only in a small fraction of cycles.
- **Per-decision cap:** min(200 ms, 10 × remaining_ms / remaining_cycles). Stop deepening when `decision_remaining_ms` < 50.
- **Plain Python floats** in the search; numpy only for big batches.
- **Load time is charged:** nothing heavy at import; small tables built lazily.
- **Target:** use ≤ 50% of the budget locally. The grading machine may be slower, and the search is anytime, so it degrades gracefully.

---

## 5. Principle → mechanism → test

| Football principle | Agent mechanism | How we'll know it works |
|---|---|---|
| Only shoot from good positions (P4) | Shot value = calibrated P(goal); shoot when it beats every other option's value or exceeds θ (start 0.6) | Shots from ≤ 16 m vs > 20 m per match; conversion close to §2.3 |
| Aim across the keeper (P4) | Aim-point search over the goal mouth; set-and-strike if nobody is within 3 m | Conversion by distance band |
| Ball does the running (P1) | Passes compete with carries in one search, priced by the race | Completed 10–30 m passes; average pass length |
| Ball in behind (P2) | Through-ball candidates to an onside runner; arrival weight; keeper's box excluded | Goals and shots within 100 cycles of a through ball; completion behind the last defender (HELIOS mirror: 34–44%) |
| Width and the cut-back (P3) | Width targets for the wide roles; cut-back options from the byline zone; runner timing | Goals from cut-backs; share of attacks through the wide channels |
| Keep one back (P6) | Anchor role always filled in possession | Goals conceded within 100 cycles of our turnovers |
| One presser (D1) | 24-permutation role assignment | `why --stack chase` = 0; ≤ 2 of ours within 10 m of the ball when defending |
| Goal-side and inside (D2) | Defensive targets on the opponent→goal line, shifted inside | Shots against from ≤ 16 m |
| Guard the cut-back (D3) | Guard → penalty-spot area when the ball is wide in our third | Cut-back goals against |
| Attack the ball, never from behind (D4) **[R]** | Presser targets the ball's position 2 cycles ahead; tackle at ≥ 0.75 unless the carrier is between us and the ball, dashing and facing it; `foul=False` always | Goals against (prototype: 2.75 per match); fouls per match (prototype: 1.2, target ≈ 0); yellows = 0 |
| Near post (P3, I-1, I-3) **[R]** | Shot candidates include the near post from the byline corner; a defender takes our near post when their winger reaches our byline | Goals for and against from the byline corner |
| Firm passes (P1) **[R]** | v0 = 0.06·d + v_end; no candidate passes over ~30 m unless the race margin is large | Completion at 10–20 m (prototype v1 slow passes: 1 of 8) |
| Press on triggers (D7) | Two-player press only when a trigger is in the state | Regains in their half per match |
| Win it, go forward (T1) | On a regain, first candidates are in behind and carries | Cycles from regain to shot |
| Counter-press, then recover (T2) | After a loss: nearest presses ≤ N cycles if reach ≤ 3; others recover | Goals against after our losses |
| Keeper trap (T3) | Pre-position on the known clearance line after their catch | Regains from their keeper's restarts |
| Manage the game (3.7) | Risk weight by score and time | GD in matches decided by one goal |
| Save your legs (3.8) | Dash power by role urgency and stamina; hard caps below 3,500; no `intercept` or `dribble` below 2,700 **[R]** | Recovery < 1 at full time (prototype v3D: 0 of 48); speed in the last 300 cycles |
| Read the opponent (3.9) | Opponent-type features from shared state shift evaluation weights | No regression against any opponent type in B8 |
| Never crash (§1) | try/except around every decision; always end with a fallback action | 0 INVALID matches; 0 cut-offs |

---

## 6. Everything we considered, ranked

### 6.1 How the agent decides

| Rank | Approach | Verdict |
|---|---|---|
| 1 | **One-ply expectimax over football-shaped options + shared role assignment + role positioning search** | Core. Highest value per effort, fits "formal model + search", cheap enough (§4.7) |
| 2 | Two-ply on the top-k options in the final third (receiver's best follow-up) | Add once rank 1 works. Gives third-man and set-up-the-shot play |
| 3 | Joint pass-and-run planning through shared conventions | Built in from the start (§4.6) |
| 4 | MCTS with rollouts | Too slow per decision in Python and needs a good rollout policy. Offline analysis only |
| 5 | Full minimax over joint actions (4 of ours × 4 of theirs) | Intractable; the role assignment is the tractable version |
| 6 | Hand-coded if-then playbook (the starter) | Only as fallbacks. The PDF warns that hard-coding fails on varied tests |
| 7 | Learning (RL, regression policies) | Not allowed ("fundamentally different mathematical underpinning") |

Offline tuning of a few evaluation weights by self-play grids is calibration, not learning. We keep it, and say so in the report.

### 6.2 How we attack

| Rank | Pattern | Evidence | Notes |
|---|---|---|---|
| 1 | Ball in behind a high line → runner → shot from ≤ 16 m | 41–59 m of space behind HELIOS; keeper stays home; ≤ 16 m shots ~100%; **[R]** 67% of balls behind their line completed in v2, but few shots yet | Fires only when space and race say so; needs a finishing plan for the runner |
| 2 | Wide carry → **[R] near-post shot from the byline corner**, else cut-back to the arriving runner | 7 of 15 HELIOS mirror goals; near post 8/8 vs far post 0/5; cut-back 5 goals from 14 | Works against deep blocks too |
| 3 | Central carry into the golden zone against a passive block | 3 of 15; HELIOS stands off ~6 m | Release before contact |
| 4 | Crash the box on shots and crosses | 4 of 15 were scrambles | Cheap to add |
| 5 | Keeper-restart trap | Clearance target is fixed in the code | Regains 30–40 m from goal |
| 6 | Short-passing possession | The starter: 75 passes, 0 goals | Only as security, not as a plan |
| 7 | Long shots | 0 of 18 from 24–29 m | Never |

### 6.3 How we defend

| Rank | Approach | Notes |
|---|---|---|
| 1 | Zonal pressure–cover–balance with one presser, golden-zone and cut-back guard, goal-side positioning; **[R]** the presser attacks the ball (v3D: 2.75 conceded per match vs 3.0–3.7 for delaying variants) | Core. Box marking is still the open problem (E-12) |
| 2 | Plus goal-side marking of the most dangerous free runner | The marker role; covers HELIOS's #5 cutting in |
| 3 | Triggered two-player press | Only on triggers (D7) |
| 4 | Synchronized offside step-up | Later; risky with the auto keeper |
| 5 | Low block, all four in the box | Late-game only; scrambles punish it and it kills counters |
| 6 | Tackle-first defending, tackles through a player's back, or any `foul=True` | Rejected: 10-cycle freeze, fouls called (1.2 per match in v3D), cards, tiebreakers. A tackle from the front at ≥ 0.75 is part of rank 1 |
| 7 | Everyone to the ball (the starter) | Rejected: 0–6 |

---

## 7. Build order with gates (Sun 25 Oct → Thu 29 Oct)

The Phase-1 deadline is **Thu 29 Oct, 17:00**. The silent period starts Wed 28 Oct.

Gates are averages over the number of matches shown, run 10 at a time on separate ports (each match ≈ 65 s wall). Against HELIOS, use ≥ 20 matches per decision, because mirror games produce only ~2.5 goals.

| Step | What | Why in this order | Gate (done when) |
|---|---|---|---|
| **B0** | Harness: batch runner, replay scouting (goals, shots, passes, shape, stamina), fixed opponent set (Agent2, starter, HELIOS, our previous build) | Every later step is judged by it | One command gives GD, xG, shot map, fouls, CPU for N matches |
| **B1** | State snapshot in plain floats; exact ball rollout; one reach-time function with turning and momentum, checked against `ball_reach_steps`; deterministic role assignment | Everything else uses these | Reach-time error ≤ 1 cycle on 90% of checks; 0 double-chase cycles |
| **B2** | Finishing: shot model calibrated on §2.3 (including the byline near-post map); aim search; set-and-strike rule | Turns the starter's 0 goals into goals immediately | vs Agent2: ≥ 8 goals per match (5 matches; the prototype got 6–9); 0 shots from > 24 m |
| **B3** | On-ball expectimax: passes, through balls, switches, cut-backs, carries, shield, clear; **possession base value + forward gradient + firm passes [R]**; granularity experiment (E-8) | The engine of the attack | vs starter: GD ≥ +3 per match (10 matches; prototype 3–0 in 1); vs Agent2: ≥ 10. Possession vs HELIOS ≥ 45% without falling below 3 shots per match |
| **B4** | Defensive organization: presser **attacking the ball [R]**, cover on the dribble path, guard, marker; near-post defender; tackle ≥ 0.75 except through a player's back; no `foul=True`; then the box-marking work (E-12) | HELIOS scores 5.8 a game against a swarm, and still 2.75 against the prototype | vs HELIOS: goals against ≤ 2.0 per match (20 matches); fouls ≤ 0.3 per match |
| **B5** | Off-ball attack: anchor, runner on the shoulder, width, cut-back runs, box crashing, keeper trap | Gives the carrier options worth searching | vs HELIOS: goals for ≥ 1 per match |
| **B6** | Transitions (T1, T2), game management (3.7), stamina policy (3.8), opponent reading (3.9) | Polishes what B3–B5 built | vs HELIOS: GD ≥ 0 over 20 matches |
| **B7** | Budget and robustness: anytime caps, profiling, try/except plus fallbacks | Can't lose matches to time or crashes | ≤ 50% CPU used; 0 cut-offs; 0 INVALID in 30 matches |
| **B8** | Tuning (small self-play grids over evaluation weights) and robustness vs variants we write: a deep-block team and a high-press team | Unknown TA agents | No regression vs any opponent in the set |
| **B9** | `report.txt`: formal model, search, evaluation, efficiency, the granularity study | Graded | ≤ 2 pages |

Suggested calendar:

- Sun–Mon: B0–B3.
- Tue: B4–B5.
- Wed: B6–B8.
- Thu morning: freeze, run final validation (20 vs HELIOS, 10 each vs the rest), finish B9, submit.

If time runs short, B2 + B3 + B4 already make a team that scores against static opponents and doesn't concede six to HELIOS. **[R]** The crude prototype already reached 6–0 against Agent2 and 0.42–2.75 against HELIOS, so those are the floors a real build must beat at each gate, not targets.

---

## 8. Experiments still to run

| ID | Question | Method | Decides |
|---|---|---|---|
| E-1 | Does the ball in behind really beat HELIOS's high line? | Drill: on a regain in our half, long ball over the press to an onside runner at halfway, against HELIOS; measure completions, shots, goals per attempt (20 matches) | How hard to push P2 |
| E-2 | ~~How good is the cut-back against this keeper?~~ | **Done [R]:** cut-back from (47, ±15): 5 goals from 14; near-post shot from (49, ±13): 8 of 8; far post 0 of 5 | P3 now shoots near post first |
| E-3 | Calibrated shot model | More drill spots: 14–24 m × 0–45°, aim offsets 0.5/0.7/1.0 m, one-touch vs set; 3 matches per spot | Shot threshold θ and the aim rule |
| E-4 | Calibrated pass-success model | Recompute the race margin at every kick in replays; fit σ(k(m − m₀)); check calibration by margin bins | P(success) in §4.3 |
| E-5 | When does a carry survive against HELIOS? | Replays of our builds: carry length vs nearest-defender distance vs outcome | The release distance in P7 |
| E-6 | Tackle model check | Replays: success vs (x, y) offset; confirm the 10-cycle freeze; measure power of backward tackles | Tackle threshold and direction |
| E-7 | Stamina policy | Compare dash-power policies by speed in the last 300 cycles and goals late | §3.8 numbers |
| E-8 | Sampling granularity vs branching (the PDF asks for this) | `points_around` n ∈ {4, 8, 12, 16}, r ∈ {1, 2, 4}; carry directions {8, 12, 16}; decision quality vs CPU | Option counts in §4.3; goes in the report |
| E-9 | Zone values (xT) | From the replay corpus: P(goal within 100 cycles \| team controls the ball in zone z), on a 6 × 4 grid | The threat term in V |
| E-10 | Offside semantics | Drill: a runner starts offside but stays > 2.5 m from the ball; check whether it's called | How freely runners can drift |
| E-11 **[R]** | Near-post map | Byline-zone spots x 44–50 × \|y\| 10–20, near vs far post, one-touch vs set; 1 match each | How big the second golden zone is |
| E-12 **[R]** | Stopping free runners on cut-backs, the biggest leak | Variants on v3D: track runners from 30 m out; two bodies in the cut-back zone once their winger passes our 18 m line; near-post defender. Measure the free-receiver share (now 25 of 28) and goals against, 12+ matches each | D3 |
| E-13 **[R]** | Tackle-from-behind filter | v3D plus the foul geometry check (§1); fouls per match should fall from 1.2 toward 0 without losing regains | D4 |
| E-14 **[R]** | Knock-and-run vs dribble | Drill against Agent2 and HELIOS: progress per cycle and loss rate of a 10–15 m push into space vs `dribble` | Carry options in §4.3 |

---

## 9. Risks and guardrails

| Risk | Guardrail |
|---|---|
| Over-fitting to HELIOS while TA agents differ | Exploits fire only when the state supports them (§3.9); test against a deep-block and a high-press variant (B8) |
| Two of our players chase the same ball, or nobody does | Shared-state role assignment with one reach function (§4.6); regression metric `why --stack chase` |
| Grading machine slower than ours | Anytime search keyed to `agent.budget`; ≤ 50% local usage |
| An exception voids a match | try/except around every decision; always emit a fallback (`hold`/`clear` on the ball, `go_to_point` off it) |
| Cards and fouls (tiebreakers, 4 v 5) | Never `foul=True`; tackle at probability ≥ 0.75 only from the front or side, never through a player's back **[R]** |
| Our runners caught offside | Onside check at the moment of the kick for every through-ball candidate |
| Back-pass to our keeper | Our keeper is never a pass target |
| Kick noise ruins precise balls | Aim 0.7–1 m inside the post; set the ball before long passes when there's time |
| Noisy match results | ≥ 20 matches per decision vs HELIOS; report mean GD with a confidence interval, not single scores |
| Sandbox | No file writes, threads or forbidden imports in `agent.py`; debug through `note()` and `a3.py why` |
| **[R]** Fouls from ordinary tackles | Geometry check before every tackle: no tackle when the carrier is between us and the ball, dashing and facing it (§1) |
| **[R]** Burn-out from framework actions | Hard stamina rules (§3.8); check effort and recovery at full time in every evaluation run |
| **[R]** Test harness overload | On this 20-core machine, 8+ simultaneous matches made some servers fail to kick off within `a3.py`'s 30 s window ("NO_SHOW_DATA"). Run ≤ 6 at a time, 1 s apart, and discard INVALID matches |

---

## Appendix A: how the numbers were measured

- **Clean copy:** `git archive 508c1a1` extracted to a scratch folder, the binaries and generated stubs linked in, and run with the repo's `.venv`. `a3.py doctor` reported all good.
- **Matches:**
  - starter vs HELIOS ×6 (both sides);
  - HELIOS vs HELIOS ×6;
  - starter vs Agent2 ×1;
  - shooting drills ×9 (one per spot; the cut-back drill failed by design, see E-2).
- **Replay parsing:** `.rcg` v6 show lines (positions, velocities, stamina, command counters) and playmode lines. A touch is a rise in a player's kick, tackle or catch counter. Passes and dribbles come from the sequence of touches, shots from kicks heading inside the posts with enough pace, goals from `goal_l`/`goal_r` modes.
- **Server and player parameters:** read from the `server_param` and `player_type` lines in the replays.
- **Simulator rules:** tackle probability, foul handling, tackle freeze and kick noise were read from rcssserver's `src/player.cpp` (GitHub master).
- **Search cost:** a micro-benchmark of candidate-pass rollouts on this machine.
- **Caveats:**
  - Pass counts under 10 m are polluted by dribble touches that got tackled, so only the 10 m+ bins are quoted.
  - Yellow-card counts come from the final frame, so a player sent off on a second yellow would be missed.
- **The scripts** (`rcg.py`, `scout.py`, `shape.py`, `shots2.py`, `passes.py`, `drills/agent.py`, `run_batch.sh`) are throwaway and live in the session scratchpad. Copy them into the repo before relying on them again.
- **[R] Improvisation round:**
  - Prototype teams: `drills/spike.py` (v1), `spike2.py` (v2), `spike3.py` (v3 A/B/C/D/Z).
  - Drills: `drills/agent.py` (`Byline`, `BylineNear`, `CutBack2`).
  - Analysis: `assist.py` (final-pass freedom), `passlog.py` (joins our trace to replay outcomes), `batch.sh` (≤ 6 parallel matches).
  - All in the scratchpad. 39 valid prototype matches against HELIOS, 3 against Agent2 or the starter, and 3 drill matches. 14 more never kicked off (INVALID, harness overload) and were re-run or discarded.

## Appendix B: football ↔ code glossary

| Football | Code |
|---|---|
| Scan | Read `agent.wm` into a plain-float snapshot |
| Game model / playbook | The evaluation function and role definitions shared by all four |
| First / second defender | Presser / Cover roles |
| Fixo / anchor | Anchor role (rest defense) |
| Pivot / runner | Runner role (depth, in behind) |
| Weight of pass | `Action.kick(agent, target, arrive_in)` |
| Set the ball, then strike | `Action.kick(agent, target, 1)` (up to 3 touches) vs `Action.kick_one_step` |
| Shield | `Action.hold` |
| Row Z clearance | `Action.clear` |
| Go and get it | `Action.intercept` (only the role-assigned player) |
| Stay on your feet | Tackle only if `wm.self.tackle_probability` ≥ 0.75 and not through the carrier's back; never `foul=True` |
| Attack the ball | Presser's target = the ball's position ~2 cycles ahead |
| Near post | From the byline corner: shoot at the near post; when defending: cover ours |
| Onside | Receiver x < `wm.offside_line_x` at the kick, or in his own half |
| Work rate | `max_dash_power` in `go_to_point` by role urgency and stamina |
| Video analysis | Replay scouting scripts (Appendix A) and `python3 a3.py why` |


---

# Part C. Combo agent plan (finished)

Source: `docs/superpowers/plans/2026-10-25-combo-agent.md`

# Combo agent (v12 + plan-2 defence) Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Find out whether v12 (live) plus plan-2's measured ideas beats v12, and promote the winner to `src/student/agent.py`.

**Architecture:** Every plan-2 idea becomes an off-by-default switch in v12's `P` dict, in a new snapshot `dev/snapshots/v15/agent.py`. Each switch is screened with `dev/variant.py` + `dev/batch.py` against `full`, then the best is confirmed against all three TA bots. A change is adopted only through the repo's A/B gate.

**Tech Stack:** Python 3.11 (`.venv`), rcssserver 19 via `a3.py`, `dev/batch.py`, `dev/bench.py`, `dev/variant.py`.

**Spec:** `plan2.md` (§2.5, §3.4 D3/D4, §8 E-12), with process rules from `handover.md` §1 and `dev/RESULTS.md` (round 4: winner's-curse rule).

## Global Constraints

- **Submission:** only `src/student/agent.py` (class `Agent1`, keep `Agent2`) and `report.txt` are submitted.
- **API limits:** the exposed API, stdlib, pyrusgeom and `src.student.interface` only. No numpy, threads, files or print. Never raise; never catch `BaseException`.
- **Budget:** 75 s CPU per player per match; 1 s wall per decision.
- **Gate:** screen at N = 24 against `full`. Confirm with ≥ 36 more (N ≥ 60 total). Adopt only if Δ ≥ 2·SE against `a4_v12tb_full` (v12: −2.88 ± 0.19, N = 60), with no loss beyond 2·SE against starter (+3.80) or Agent2 (+9.55).
- **Git:** commits on branch `parth` under the owner's name. No co-author line (handover rule), no push.

## Review Focus

- **Loose ball wide in our third (holder is None):** the cut-back guard must still be inserted after the press task; it is inserted after the holder-None press in `_defense_man`.
- **Zone edge:** at |y| ≈ 12, task-set flip-flop can make players oscillate. `_stick` hysteresis applies; check role churn with `dev/churn.py` on the winner.
- **New urgent roles and stamina:** the new urgent roles (`cbguard`, `p3*`) are urgent only above 30% stamina and never `critical`, so the governor's reserve still holds. Check fouls/m and bp in the batch summary.
- **v15 with all switches off must equal v12:** a fuzz run on the base snapshot (0 failures) plus code review that every new branch is gated by its switch.
- **Budget:** off-ball p99 must stay ≤ ~5 ms in `bench.py` (v12: ~4 ms).

---

### Task 1: Measure the plan-2 prototype on the repo harness

**Files:** Create `dev/snapshots/p3d/agent.py` (copy of the scratch prototype; class `Plan3D`).

- [x] `bench.py dev/snapshots/p3d/agent.py --cls Plan3D -n 600` → 0 failures.
- [x] `batch.py run --tag p3d_full --cand dev/snapshots/p3d/agent.py:Plan3D --opp full -n 36`, plus `p3d_starter` and `p3d_agent2` (n = 12 each); then `batch.py compare p3d_full a4_v12tb_full`. **Result:** −3.25 ± 0.25 vs full, +3.92 starter, +7.42 Agent2. Worse than v12.

### Task 2: v15 switches

**Files:** Create `dev/snapshots/v15/agent.py` (= v12 + switches); variants in `dev/variants/v15_{cbg,lead,p3d}/agent.py`.

**Interfaces:**
- `P["CUTBACK_GUARD"]`: insert task `("cbguard", (CBG_X, ±CBG_Y), W_CBG)` at rank `CBG_RANK` while `hpos.x() < CBG_ZONE_X` and `|hpos.y()| > CBG_ZONE_Y`.
- `P["PRESS_LEAD"]`: the press point is computed from `hpos + ball_vel · PRESS_LEAD`.
- `P["DEF_P3D"]`: `_defense_tasks` returns `_defense_p3d(agent, n)`, with tasks press / p3cover / p3guard / p3mark.

- [x] Fuzz each variant and the all-off base → 0 failures.

### Task 3: Screen (N = 24 each against `full`)

- [x] `batch.py run --tag s15_<v>_full --cand dev/variants/v15_<v>/agent.py --opp full -n 24` for `cbg`, `lead`, `p3d` and the base, plus `stam` (added: v12 burn-out measured at 12/96).
- [x] Compare. **All neutral** (|Δ| ≤ 0.09 ± 0.37). Only the stamina rules had a mechanical benefit.

### Task 4: Confirm the best

- [x] `stam` to N = 60 plus starter and Agent2: Agent2 −0.50 ± 0.27 (dribble block). Re-run as `stamnd` (dribbles allowed): full +0.17 ± 0.26 (N = 60), starter +0.15, Agent2 −0.10, burn-out 0/240.
- [x] Logged in `dev/RESULTS.md` ("Plan-2 combo round").

### Task 5: Promote

The gain is not significant, so this is not a Δ ≥ 2·SE adoption. It is adopted as a no-cost fix for a measured defect, following the v5 precedent.

- [x] v16 → `src/student/agent.py` (Agent2 kept); bench 9000 decisions, 0 failures; `--policy raise` matches clean; `make_submission.py` all ok.
- [x] `handover.md`, `plan2.md` §2.6, `report.txt` updated.
- [ ] Commit on `parth`: waiting for the owner's go-ahead.


---

# Part D. Plan 1 — earlier strategy and architecture

Source: `plan.md`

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


---

# Part E. Session handover (2026-10-26)

Source: `handover.md`

# COL333 A3: Session Handover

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
