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
