# Game API and match rules

Reference for the 5-a-side agent. The calls below are what `src/student/interface.py` actually exposes. The sandbox and the action filter are what `src/student/framework/runtime.py` and `src/student/framework/policy.py` enforce. Where the file header and the protobuf disagree, the field that exists on the world model is the one listed here.

The only file that is submitted is `src/student/agent.py`. The graded class is `Agent1`.

```python
from src.student.interface import StarterAgent, Action, Tools, note
```

`Agent1` subclasses `StarterAgent` and overrides `on_ball` and `off_ball`.

## Who you control

Each team has five players. The goalkeeper is uniform number 1. The framework plays the goalkeeper for the whole match, including open play, and your code is never called for that process.

You control the other four players. Each one is a separate process. There is no channel between them.

| Unum | Role in `4-3-3-5aside` |
|---|---|
| 1 | Goalkeeper. Not your code |
| 2 | Centre-back |
| 3 | Left attacking midfielder, paired with 4 |
| 4 | Right attacking midfielder, paired with 3 |
| 5 | Centre-forward |

A match is two halves of 75 seconds. The simulator step is 100 ms, so each half is 750 cycles and the match is 1500 cycles. There is no extra time and no penalty shoot-out. A draw stands.

## When your code runs

The framework calls exactly one method per cycle, and only for a field player, and only while the mode is open play (`PlayOn`):

- `on_ball(agent)` when `agent.wm.self.is_kickable`
- `off_ball(agent)` otherwise

Kick-off, corners, throw-ins, goal kicks, free kicks, offside restarts, and the goalkeeper are automatic. Do not write set-piece logic. During those modes your method is not called.

At most one teammate can kick the ball in a given cycle, so almost every decision is `off_ball`.

If `on_ball` or `off_ball` raises a normal exception, actions already queued are still sent. If it raises before any action, nothing is sent and the player coasts. `BudgetExceeded` is a `BaseException`, so `except Exception` does not catch a timeout. Do not catch `BaseException` to ignore the clock.

The object passed as `agent` is read-only. Assigning `agent.something = ...` raises. Two places hold state across cycles, and both are private to this process:

- `self` on the `Agent1` instance. This is the place to keep your own notes.
- `agent.memory`, an object the framework already uses. It holds `dash_distance_tables`, which `cycles_to_reach_distance` reads. You can hang extra attributes on it. It is not a dict, so `agent.memory[key] = ...` does not work, and replacing `dash_distance_tables` breaks that helper.

That state is not visible to teammates. If the four players must agree on who chases or who marks, each one has to compute the same answer from the world.

## What you may use

Imports that are allowed:

- `StarterAgent`, `Action`, `Tools`, `note` from `src.student.interface`
- The Python standard library, except the modules in the block list below
- `numpy`
- `pyrusgeom`: `Vector2D`, `Sector2D`, `Line2D`, `AngleDeg`

`numpy` is allowed. One huge vectorised call is still dangerous: the timeout cannot interrupt a single C call, and a call still running at 1.5 seconds removes that player from the match. Prefer many small Python steps that check the clock.

## What you may not do

The sandbox raises `SandboxViolation` if student code does any of the following.

Imports:

| Blocked | Why |
|---|---|
| `scipy` | Forbidden even though it is installed. Plain Python and `numpy` only |
| `src.student.framework`, `src.utils`, `src.behaviors`, `src.decision_makers`, `src.strategy`, `src.interfaces`, `src.communication`, `base_agent`, `player_agent`, `coach_agent`, `server`, `start` | Framework internals. Use `Tools` |
| `service_pb2`, `service_pb2_grpc`, `google.protobuf` | Raw protobuf. Use `Action` |
| `socket`, `ssl`, `http`, `urllib`, `requests`, `asyncio`, `grpc`, and the other network modules | No network |
| `subprocess`, `multiprocessing`, `threading`, `concurrent`, `runpy`, `pty`, `tty` | No extra processes or threads |
| `ctypes`, `cffi` | No native code |
| `pickle`, `marshal`, `dill`, `cloudpickle`, `importlib`, `imp`, `pkgutil` | No loading extra code |
| `mmap`, `sqlite3`, `shelve`, `dbm`, `posix_ipc`, `sysv_ipc`, `tempfile`, `shutil`, `fcntl`, `signal`, `resource` | No shared state between players |
| `gc`, `inspect`, `traceback`, `atexit` | No interpreter internals |

Also rejected at runtime: opening a file for writing, `os.system`, `os.fork`, `os.remove`, `os.kill`, sockets, and `subprocess`.

Do not call `time.sleep`. A sleep still running at 1.5 seconds disconnects that player for the rest of the match.

`print` is not a useful debug channel. Every player writes to the same terminal. Record a decision with `note`.

Do not edit `interface.py`, `a3.py`, the formations, or `base.conf` for the submission. Extra files in the repo are not what gets graded.

### Actions the filter removes

`Action` is what you queue. The default mode removes a banned action and still sends the legal ones from that decision. A name the filter does not recognise is dropped the same way.

Banned, with the reason the filter logs:

- `say`, `attention_to`, `attention_to_of`, `point_to`, `point_to_of`: no communication. Full state already shows every player the same positions
- every `helios_*` action: that is the reference team, including the goalkeeper and set plays
- every `bhv_*` action: those behaviours are the assignment. Build them out of `Action`

There is no look-around command that matters. Full state is on, so neck and view commands do not reveal anything you do not already have.

## Time budget

Each field player has a private CPU budget for the whole match. `base.conf` sets it to 75 seconds (`BUDGET_MATCH_MS = 75000`). Importing the module, top-level code, and `__init__` are charged to it.

`agent.budget` is read-only:

| Field | Meaning |
|---|---|
| `remaining_ms` | CPU milliseconds this player has left for the rest of the match |
| `decision_remaining_ms` | Wall-clock milliseconds left of this decision's 1 second cap |

The match report scores the team by the player who spent the most, not by the sum. One player burning 75 seconds does not empty the other three. It does empty that player's own later cycles: once `remaining_ms` hits 0, that player emits nothing for the rest of the match.

A single decision is cut off at 1 second of wall clock (`ceiling_ms = 1000`). Either clock hitting 0 aborts the function. Actions already queued are still sent. If nothing was queued, the player does nothing that cycle.

Five cutoffs bench that player: no further decisions this match. A decision still running at 1.5 seconds (`hard_ms = 1500`) kills the process and that player leaves the match. The usual cause is `sleep` or one long C-level call started near the deadline.

Stop inside the search and return the best action found so far:

```python
while candidates and agent.budget.remaining_ms > 400 and agent.budget.decision_remaining_ms > 50:
    deepen(candidates)
return best_so_far
```

Leave a margin. A player who spends the 75 seconds in the first half stands still afterwards.

## Coordinates

Positions are always in this team's frame, on either side of the pitch.

- Own goal is at `x = -52.5`. Attack toward `+x`. The opponent goal is at `x = +agent.server_params.pitch_half_length`.
- Facing `+x`, `-y` is left and `+y` is right.
- Angles increase clockwise. `0` is `+x` (toward their goal), `90` is your right, `180` is behind you, `-90` is your left.

`Vector2D.x` and `.y` are methods: `p.x()`, `p.y()`. Also `p.r()`, `p.th()`, `p.dist(other)`, `p.dist2(other)`. `Vector2D.polar2vector(length, deg)` builds an offset. `p.th().degree()` is the angle in degrees.

Read pitch size, goal size, and physics from `agent.server_params` rather than hardcoding them. The fields that come up are `ball_decay`, `ball_speed_max`, `ball_accel_max`, `max_power`, `stamina_max`, `pitch_half_length`, `pitch_half_width`, `goal_width`, `kickable_area`, `kick_rand`, `foul_detect_probability`, `tackle_dist`, `tackle_back_dist`, `their_penalty_area_line_x`, `penalty_area_half_width`, `penalty_area_length`.

`base.conf` fixes the noise and the rules that differ from a stock server:

- Full state on both sides. Positions and velocities you read are exact
- `player_rand = 0`, `ball_rand = 0`. The only noise is `kick_rand = 0.1`, so a kick does not land exactly where the formula says
- One player type, no substitutions. Every field player has the same physical parameters
- Offside is on, including at kick-off. The offside active area is 2.5 m
- `red_card_probability = 0`, so a foul does not roll an instant red
- Illegal-defence counting is off
- No extra halves, no penalty shoot-outs
- A dead ball is dropped after 50 cycles

## World model

`agent.wm` is rebuilt every cycle and is read-only. Skip any player with `uniform_number <= 0`.

The header comment mentions `neck_direction`. That attribute does not exist. The body facing is `body_direction`. Where the player is looking is `face_direction`, and `relative_neck_direction` is the neck relative to the body.

### `wm.self`

This player.

| Field | Meaning |
|---|---|
| `position`, `velocity` | `Vector2D` |
| `body_direction` | Facing, degrees, in the team frame |
| `face_direction`, `relative_neck_direction` | Where the head is pointing |
| `stamina`, `effort`, `recovery`, `stamina_capacity` | Fitness. Dash power and recovery depend on these |
| `is_kickable` | Ball is inside the kickable area. This is what selects `on_ball` |
| `kick_rate` | How hard this touch can accelerate the ball. Depends on ball distance and the angle between the ball and the body |
| `uniform_number`, `is_goalie` | Identity. Your code only runs for non-goalkeepers |
| `tackle_probability`, `foul_probability` | Chance a tackle or a foul connects right now |
| `ball_reach_steps` | Cycles for this player to reach the ball |
| `dist_from_ball`, `angle_from_ball` | Ball relative to this player |
| `card` | `NO_CARD`, `YELLOW`, or `RED` for this player only. Other players do not carry a card field |
| `is_kicking`, `is_tackling`, `type_id` | What the body is doing, and which player type |

### `wm.ball`

`position`, `velocity`, `dist_from_self`, `angle_from_self`. There is no inertia field on the ball. Compute where it will be with `Tools.inertia_point` or `Tools.calculate_ball_inertia_final_point`.

### Other players

`wm.teammates` excludes you. `wm.opponents` is the other team. Each entry has:

| Field | Meaning |
|---|---|
| `uniform_number`, `is_goalie` | Identity. Their goalkeeper is also `wm.their_goalie_uniform_number` |
| `position`, `velocity`, `body_direction` | Pose |
| `dist_from_self`, `angle_from_self` | Relative to you |
| `dist_from_ball`, `angle_from_ball` | Relative to the ball |
| `ball_reach_steps` | Cycles for that player to reach the ball |
| `inertia_final_point` | Where they coast to if they stop dashing |
| `is_tackling`, `is_kicking`, `type_id` | Current action and player type |

### Intercept table

`wm.intercept_table` is the framework's estimate of who reaches the current ball first. Smaller is sooner.

| Field | Meaning |
|---|---|
| `self_reach_steps` | You |
| `first_teammate_reach_steps`, `second_teammate_reach_steps` | Fastest teammates |
| `first_opponent_reach_steps`, `second_opponent_reach_steps` | Fastest opponents |
| `first_teammate_id`, `second_teammate_id`, `first_opponent_id`, `second_opponent_id` | Proxy object ids, matched to `Player.id`. `0` means nobody |
| `self_intercept_info` | Candidate intercepts for you: turn steps, dash steps, dash power, final position, final stamina |

These numbers describe the ball's current velocity. A pass you are about to make needs `Tools.predict_opponent_reach_step` instead, because the ball will leave on a new velocity.

### Lines, flags, score

| Field | Meaning |
|---|---|
| `offside_line_x` | The offside line. A teammate past this, and not in your own half, is offside |
| `our_defense_line_x`, `their_defense_line_x` | Minimum x of that team (excluding the goalkeeper) and the ball |
| `our_defense_player_line_x`, `their_defense_player_line_x` | Same, players only |
| `kickable_teammate_existance`, `kickable_opponent_existance` | Spelling is `existance`. True when someone can already kick |
| `our_goalie_uniform_number`, `their_goalie_uniform_number` | Goalkeepers |
| `last_kicker_uniform_number`, `last_kick_side` | Who last touched the ball |
| `our_team_score`, `their_team_score` | Goals |
| `cycle` | Simulator cycle, 0 to about 1500 |
| `game_mode_type`, `game_mode_side` | During your call this is open play |

`our_players_dict` and `their_players_dict` index the same players by uniform number.

Our goalkeeper is in `wm.teammates`, with `is_goalie` set. `wm.teammates` excludes only you.

## What you are given each cycle

Everything you may read or call, and nothing else.

| You receive | What it is |
|---|---|
| `agent.wm` | Exact positions, velocities, and body angles of the ball and every player. Score, cycle, offside line, defense lines, who can kick, who reaches the current ball first |
| `agent.server_params` | Pitch size, goal size, decays, speed caps, kickable and catchable distances, stamina, tackle and foul parameters |
| `agent.budget` | This player's remaining match CPU, and the wall-clock left in this decision |
| `self`, `agent.memory` | Private notes for this player across cycles |
| `Action.*` | The only commands. One body command per cycle, chosen from the queue you build |
| `Tools.*` | Geometry, ball flight, a rough race to a point, nearest-player lookups, the formation slot |
| `note` | A label on this cycle, for `a3.py why` |

You are not given a forecast of anyone's next decision, a preview of where `dribble` or `intercept` will actually walk, or a noise-free landing point for a kick. Those have to be computed, and the section below says which computations are exact.

With `player_types = 1`, every player has the same acceleration, decay, size, and kickable radius. Read those from `server_params` (`player_decay`, `player_speed_max`, `real_speed_max`, `dash_power_rate`, `kickable_area`, `kick_power_rate`, `max_power`). There is no faster opponent type to discover.

## The goalkeeper

Both goalkeepers are Helios. Yours is, even when the four field players are `Agent2`. Theirs is too, whether the opponent is this stack or `--right full`. You never choose the keeper's action, and your `on_ball` / `off_ball` are never called for uniform 1.

### Open play

On every open-play cycle the keeper process emits one opaque command, `helios_goalie`, and returns. That behaviour lives in the proxy, not in this repository, so there is no Python function here that says where it will stand next cycle.

What you can see, for both keepers, is the same as for any player: `position`, `velocity`, `body_direction`, `dist_from_ball`, `ball_reach_steps`, `is_goalie`. `Tools.get_opponent_goalie(agent)` is their keeper. Ours is the teammate whose uniform number equals `wm.our_goalie_uniform_number`.

What you cannot see:

- Their `catch_probability`. That field exists only on `wm.self`, and your process is never the keeper, so it is always a field player's number.
- Whether the next action will be a catch, a punch, or a step. You see the result one cycle later, when the position has changed or the mode has left open play.

A catch is legal only inside the penalty area, and only out to the catch distance on `server_params` (`catchable_area`, `catch_area_l`, `catch_area_w`). `catch_probability` and `catch_ban_cycle` on `server_params` are the server's catch chance and the ban after a catch. A catch is not certain just because the ball is near the keeper. While the keeper is holding the ball, `is_kickable` is false.

`Tools.predict_opponent_reach_step` is the one helper that treats a keeper differently. If that opponent `is_goalie` and the predicted ball point is inside their penalty area, the control radius is `catchable_area` instead of `kickable_area`. Outside the box the keeper is modelled as an ordinary player. The helper still does not know whether they will choose to catch.

Do not pass to your own keeper. A back-pass to them is an indirect free kick to the other team. `their_defense_line_x` and `our_defense_line_x` already ignore both keepers, so the offside line is not the keeper's x.

### After a catch, and every other restart

The only keeper logic written in this repository is the restart just after our keeper catches.

For 60 cycles after `catch_time`, if the mode is `GoalieCatch_` or `FreeKick_` and the ball is still in our box (`x < -36` and `|y| < 20`):

- If the keeper can kick, a smart kick toward `(-10, ±25)` at speed 2.7, threshold 1.5, at most 2 touches. The y sign is the opposite of the ball's y, so the clearance goes wide and upfield, away from our goal.
- If the keeper cannot kick yet, a dash onto the ball at power 100, stopping within 0.5 m.

That box is about our penalty area, and the numbers are hardcoded in the keeper handler. They are not read from `server_params`.

Every other restart falls through. The match runner leaves set plays on Helios, so goal kicks, corners, throw-ins, and free kicks are `helios_set_play` for the keeper and for your field players. Your code is not called. You do not take the goal kick, and you do not position for the corner.

## What you can compute

These follow from the current world and the decay formulas. They do not depend on what anyone decides next.

**Where everything is.** Positions, velocities, body angles, distances, and the angle of any segment. `p.dist`, `p.th().degree()`, `Sector2D`, `Line2D`. A player with `uniform_number <= 0` is not a player.

**Where the ball coasts if nobody touches it.** `Tools.inertia_point(pos, vel, n, ball_decay)` is the ball after `n` cycles. `Tools.calculate_ball_inertia_final_point` is where that coast ends. Same formula for a player who stops dashing, using `player_decay`, or the ready-made `inertia_final_point` on each other player.

**Whether a requested kick is physically possible.** The speed `Action.kick` will ask for is `dist * (1 - decay) / (1 - decay ** arrive_in)`, capped at `ball_speed_max`. `Tools.first_ball_speed`, `Tools.ball_move_step`, and `Tools.steps_required` are that same geometric series. `Tools.calc_max_velocity(angle, kick_rate, ball_vel, server_params)` is the fastest ball velocity this one touch can produce in a direction, given the ball's current velocity and your `kick_rate`. `Tools.effective_turn` is how many degrees one turn actually rotates at the current speed.

**The offside line, the pitch, and the goal.** `target.x() > wm.offside_line_x` is past the line. A teammate still in your own half (`x < 0`) is not offside. Out of play is `|x| > pitch_half_length` or `|y| > pitch_half_width`. The goal mouth runs from `(pitch_half_length, -goal_width / 2)` to `(pitch_half_length, +goal_width / 2)`. Their penalty area is the rectangle from `their_penalty_area_line_x`, width `2 * penalty_area_half_width`, depth `penalty_area_length`.

**Who is closest right now.** `Tools.nearest_to` and the `get_*_nearest_to` helpers are minimum distances over the current positions. Exact, with the caveat that the sorted helpers keep uniform number 0 and that the nearest teammate may be your keeper.

**Your formation slot.** `Tools.home_position(agent)` is deterministic for this cycle. It is the starter rectangles, not the `4-3-3-5aside` files in the role table. Uniforms 3, 4, and 5 read the slots written for 7, 8, and 11. The point follows where the ball will be when the first player reaches it, then x is clamped to `offside_line_x - 1`. If the fastest teammate reaches the ball in under 50 cycles and the ball at that cycle is further forward, the clamp moves up to one metre short of that point. It is a shape point, not a mark on an opponent.

**How much of the match is left.** `wm.cycle` runs to about 1500. Half-time is 750. `our_team_score` and `their_team_score` are the goals. `wm.self.stamina / server_params.stamina_max` is the stamina fraction. `wm.self.card` is your own card.

## What is not reliable

Full state makes the current snapshot exact. The uncertainty is in kicks, in other people's decisions, and in helpers that approximate a chase.

**The kick does not go where you aimed.** `kick_rand = 0.1` is applied by the server to the kick. `Action.kick` and `kick_one_step` set a requested speed and a requested point. The velocity you read next cycle is the noisy one, and that next-cycle velocity is exact. Until the kick happens, a landing point is an aim, not a fact. A pass or a shot that is only just on is the case this noise flips.

**`Action.kick` may not kick.** If no touch sequence meets `arrive_in + accept_late`, the command shields the ball and the fallback behind it never runs. A target past `ball_speed_max / (1 - ball_decay)` is short of the point even before noise. At the server defaults, 3.0 and 0.94, that is 50 m. `arrive_in = 1` asks for a launch speed equal to the distance, so past `ball_speed_max` it is just maximum power.

**Black-box commands.** You name a target. The behaviour chooses the steps, and nothing returns the path:

| Command | What you do not get back |
|---|---|
| `dribble` | How many kicks, whether an opponent takes it, the curve around bodies. Power and dodge are fixed |
| `hold` | A promise the shield wins a 50-50 |
| `clear` | The direction. It always emits a command. The ball can still go to them |
| `advance_ball` | Which lane, and it spends time choosing |
| `intercept` | The point it is running to. It chases the current ball, not a pass you wish a teammate would play |
| `go_to_point(..., dodge=True)` | The path around bodies |
| `tackle` | A goal. `tackle_probability` is the chance this lunge wins the ball. `foul=True` is a foul only against an opponent who can kick, and a card still needs `foul_detect_probability` plus the dangerous-tackle geometry |

**The intercept table is about the ball's current velocity.** `self_reach_steps`, `ball_reach_steps`, and `first_*_reach_steps` assume the ball keeps the velocity it has now and that players run onto it. They do not include a kick you are about to make, a turn you have not started, or the opponent's actual choice. Use them to rank who is first to the ball in hand. For a pass you are considering, build the new ball velocity and call `predict_opponent_reach_step`.

**`predict_opponent_reach_step` is a heuristic, not a simulation.** It walks cycles up to `max_cycle` and returns `(1000, None)` when it gives up. Along the way it shrinks the dash by a control-area buffer, treats a goalkeeper in their box as catching rather than kicking, and makes a tackling opponent about 5 cycles slower. The `description` argument changes the buffer. `"T"` does so when the ball's initial velocity has `x > 2` and the receive point is past the offside line or past `x = 30`: it skips the virtual-dash credit, and it subtracts only the control area instead of the control area plus 0.5 or 0.2. Two calls with different descriptions are not the same number. A result of 8 means "the heuristic thinks 8", not "the opponent arrives on cycle 8".

**The other race helpers are bounds or straight-line dashes.**

| Helper | What it actually is |
|---|---|
| `estimate_min_reach_cycle` | A lower bound: lateral distance over max speed, at least 1. `-1` if the player is more than 1 m behind the target along its travel. Not a travel time |
| `estimate_virtual_dash_distance` | A pad from `pos_count`, which is how stale a position was under noisy vision. Full state keeps positions exact, so this pad is about 0. It is not distance the player will run |
| `cycles_to_reach_distance` | Dashes in a straight line from rest, at full acceleration, from a 50-cycle table built at startup. No turn, no current speed, no tired stamina, no one standing in the way. Past 50 cycles it assumes `real_speed_max` |
| `predict_player_turn_cycle` | How many turns to face a direction, if you can pass it a player type. It does not dash |
| `predict_kick_count` | A bucket, not a three-touch simulation. 1 if this touch can already produce the speed, else 3 above 2.5, 2 above 1.5, otherwise 1 |
| `get_dash_power_to_keep_speed` | Looks up the player type by `wm.self.id`. That field is a proxy object id, not `type_id`, so the lookup can miss. Prefer `stamina / stamina_max` and `server_params` |

`pos_count`, `seen_position`, `heard_position`, and `ghost_count` are leftovers from partial vision. Under full state the position fields are the positions. Do not discount a player because a count is non-zero, and do not add `estimate_virtual_dash_distance` on top of a full-state distance.

**People, including both keepers.** You see pose and velocity. You do not see the command they are about to send. A teammate you pass to might dribble, hold, or be tackled. Their keeper might catch, punch, or be out of the penalty area, where a catch is illegal. Your own keeper will not come out and play the pass you hoped for. The reliable check on a shot is geometric: does the ball's aimed path reach the goal mouth before a player at the keeper's current position, moved at `real_speed_max`, can enter `catchable_area` of it, and is that meeting point inside their penalty area. That is still an aim, because of `kick_rand`, and it is still not the Helios policy.

**Cards of anyone but you.** `wm.self.card` is yours. Teammates and opponents have no card field. A second yellow removes a player, but you will see that as a player missing from the list, not as a card value you can read ahead of time.

## How an action is chosen

Call `Action` methods to queue commands. You may queue more than one. The first body action that the behaviour layer accepts is the one that runs. If every queued action fails, no command is sent and the player coasts to a stop.

Always finish with a fallback that cannot fail: `Action.clear` or `Action.hold` on the ball, `Action.go_to_point` to the formation slot off the ball.

`Action.kick` is the exception. If it cannot deliver the ball in time it shields the ball itself, and a fallback queued after it never runs.

One decision produces one body command. A turn uses the cycle. You do not dash and kick in the same call.

## On the ball

Only from `on_ball`.

### `Action.kick(agent, target, arrive_in, accept_late=3)`

Pass, shot, and clearance are this call. `target` is a `Vector2D`. `arrive_in` is whole cycles until the ball should get there. The implementation may use up to 3 touches.

Speed is capped by `ball_speed_max`, so a target beyond `ball_speed_max / (1 - ball_decay)` lands short. That is 50 m at the server defaults, 3.0 and 0.94. `accept_late` is how many extra cycles you will still accept. It is clamped to at least 1.

| `accept_late` | Meaning |
|---|---|
| 1 | Within a cycle of the request. Strictest |
| 3 | Default |
| 10 | Almost never refuses |

If no touch sequence is fast enough, nothing is kicked and the player shields. `arrive_in=1` past `ball_speed_max` (3 m at the server default) is simply maximum power and always succeeds, whatever `accept_late` is.

The launch speed it asks for is

```text
ideal = dist * (1 - ball_decay) / (1 - ball_decay ** arrive_in)
```

with `dist` measured from the ball to `target`. Above `ball_speed_max` it kicks at the maximum and sets a loose threshold.

### `Action.kick_one_step(agent, target)`

One touch, immediately, at `ball_speed_max`. Never refuses. Use it when three cycles of wind-up would lose the ball.

### `Action.dribble(agent, target)`

Carry the ball to `target`. The parameters are fixed: dash power 100, two dashes, dodge on, stop within 1 m. You cannot pass a different power.

### `Action.hold(agent)`

Shield for one cycle.

### `Action.clear(agent)`

A wide, fast clearance, released in one touch once an opponent is close enough to take the ball. Never fails. This is the correct last on-ball fallback.

### `Action.advance_ball(agent)`

About 30 m up the clearest lane. It spends time choosing the lane, so use it when nobody is pressing and nothing better is on.

### `Action.stop_ball(agent)`

Kill the ball's speed relative to you. One kick cannot fully reverse a fast ball, so this buys a free touch next cycle. This is the on-ball action that can fail without doing anything, so a fallback after it still runs.

## Off the ball

### `Action.go_to_point(agent, target, max_dash_power=100, distance_threshold=None, dodge=False)`

Run to `target`. The default threshold is `max(ball.dist_from_self * 0.1, 1.0)`: loose when the ball is far, tight when it is near. `dodge=True` steers around bodies and ignores the threshold.

`max_dash_power` is how you spend stamina. `Tools.get_dash_power_to_keep_speed` estimates the power that holds a chosen speed.

### `Action.intercept(agent)`

Go to the predicted ball and arrive as soon as the framework's intercept can manage.

### `Action.tackle(agent, direction=0.0, foul=False)`

Lunge at a ball in front of you, out to `tackle_dist` (2 m). The chance of winning it is `wm.self.tackle_probability`. A ball behind the body misses: `tackle_back_dist` is 0.

`direction` is degrees relative to the body. `0` sends the ball straight ahead. `max_back_tackle_power` is 0, so `±180` adds no speed. Turning to face the ball can be worth a cycle.

`foul=True` is a deliberate foul only when an opponent can already kick the ball; otherwise it is an ordinary tackle. The contact still has to succeed, under `foul_exponent` (10) rather than `tackle_exponent`, so a ball well inside the area almost always connects. If the referee sees it (`foul_detect_probability`, 0.5 unless `server_params` says otherwise) the other team gets a free kick. That kick is indirect when the foul is inside your own penalty area, and direct anywhere else. It is never a penalty. A yellow is added only when the seen foul is also dangerous: the opponent is dashing, stands between you and the ball, and is facing the ball. A second yellow sends that player off, and the team finishes a player down. Fouls and cards are also tie-breakers. Foul only when conceding is worse than the card.

## Body angle

Legal from either method. The body angle sets `kick_rate` and the direction of the next dash.

- `Action.turn_to_point(agent, target)`
- `Action.turn_to_angle(agent, angle)` faces an absolute pitch angle in degrees
- `Action.turn_to_ball(agent)`

## Tools

Pass `agent` into every helper that needs the world. They unwrap it. Do not import `src.utils.tools`.

### Where to go, and where the ball can go

| Call | Result |
|---|---|
| `Tools.home_position(agent)` | Formation slot for this player this cycle. The slot moves with the ball. Default off-ball target |
| `Tools.points_around(center, radius, n, start_deg=0.0)` | `n` points on a circle. `start_deg` 0 is `+x`, 90 is your right. Points go clockwise. This is the intended way to turn a continuous pass into a small candidate set |

### Ball flight

| Call | Result |
|---|---|
| `Tools.first_ball_speed(dist, steps, ball_decay)` | Launch speed that covers `dist` in `steps` cycles |
| `Tools.ball_move_step(speed, dist, ball_decay)` | Cycles for a ball kicked at `speed` to cover `dist`. Rounds up. Negative if it never gets there |
| `Tools.steps_required(speed, dist, ball_decay, ball_speed_max)` | The `arrive_in` whose launch speed is closest to `speed`. `None` if that speed never covers `dist` |
| `Tools.inertia_point(pos, vel, n_step, decay)` | Where a ball or a player is after `n_step` cycles. Pass the matching decay |
| `Tools.calculate_ball_inertia_final_point(pos, vel, ball_decay)` | Where the ball stops if nobody touches it |

### Who arrives

| Call | Result |
|---|---|
| `Tools.predict_opponent_reach_step(agent, opponent, first_ball_pos, first_ball_vel, ball_move_angle, receive_point, max_cycle, description)` | `(cycle, ball_pos)` for an opponent chasing a ball you are about to kick. `(1000, None)` if they cannot make it inside `max_cycle`. `ball_move_angle` is an `AngleDeg`. `description` is a short string. `"T"` changes the buffer when `first_ball_vel.x() > 2` and the receive point is past the offside line or past `x = 30` |
| `Tools.cycles_to_reach_distance(agent, player, dash_dist)` | Dash cycles to cover `dash_dist`, using the framework's dash table |
| `Tools.predict_player_turn_cycle(server_params, player_type, body, speed, dist, target_angle, dist_thr, use_back_dash)` | Turn cycles before a dash is aligned |
| `Tools.estimate_min_reach_cycle(player_pos, speed_max, target_first_point, target_move_angle)` | A lower bound on cycles to a moving target. `-1` if the player is more than 1 m behind the target along its travel |
| `Tools.inertia_final_point(player_type, pos, vel)` | Coasting endpoint for a player |
| `Tools.effective_turn(moment, speed, inertia_moment)` | Degrees one turn actually rotates at the current speed |
| `Tools.estimate_virtual_dash_distance(player, real_speed_max)` | A small reach credit used inside the opponent-arrival estimate |

The header comment in `interface.py` omits arguments of `predict_opponent_reach_step`. The signature in the table is the one that runs.

### Kicking

| Call | Result |
|---|---|
| `Tools.predict_kick_count(agent, unum, first_speed, move_angle)` | 1, 2, or 3 touches. Above 2.5 it returns 3, above 1.5 it returns 2, otherwise 1. Returns 1 immediately when `unum` is you, the ball is kickable, and this touch can already produce `first_speed` |
| `Tools.calc_max_velocity(angle, kick_rate, ball_vel, server_params)` | Fastest next ball velocity you can add in the direction `angle`, given the ball's current velocity and your `kick_rate` |

### Lookups

| Call | Result |
|---|---|
| `Tools.nearest_to(players, point)` | Closest of any list you pass, or `None` if it is empty |
| `Tools.get_opponent_nearest_to(agent, point)` | |
| `Tools.get_opponent_nearest_to_self(agent)` | |
| `Tools.get_opponent_goalie(agent)` | |
| `Tools.get_teammate_nearest_to(agent, point)` | Includes the goalkeeper if the goalkeeper is the closest teammate |
| `Tools.get_teammates_from_ball(agent)` | Teammates sorted by distance to the ball. Keeps `uniform_number >= 0` |
| `Tools.get_opponents_from_ball(agent)` | Same for opponents |
| `Tools.get_teammates_from_self(agent)` | Sorted by distance to you |
| `Tools.get_opponents_from_self(agent)` | |
| `Tools.exist_opponent_in(agent, region)` | True if any opponent position lies in `region`. A pass lane is a `Sector2D(ball, inner_r, outer_r, start_deg, end_deg)` |

Filter `uniform_number > 0` yourself before treating a lookup result as a real player. The sorted helpers keep uniform number 0.

### Stamina

`Tools.get_dash_power_to_keep_speed(agent, speed, effort)` is meant to return the dash power that maintains `speed` at the given effort. It looks the player type up by `wm.self.id`, which is not `type_id`, so treat a result from it as suspect. The stamina fraction `wm.self.stamina / server_params.stamina_max` is the reliable input.

## Rules that change the score

These are match events, not optional style.

**Offside.** A pass received by a teammate who is past `wm.offside_line_x`, and who is not still in your own half, gives them a free kick. The starter refuses a target with `target.x() > wm.offside_line_x - 0.5`.

**Back-pass.** A pass from a field player back to your own goalkeeper is an indirect free kick to the other team. Do not use the goalkeeper as a relief pass.

**Foul.** `Action.tackle(..., foul=True)` fouls an opponent who can already kick the ball, and the contact is still rolled under `foul_exponent`. Detection probability is `server_params.foul_detect_probability` (the API documents 0.5). A seen foul is a free kick to the other team, indirect inside your own penalty area and direct otherwise, and never a penalty. The yellow comes only with the dangerous-tackle geometry. Two yellows dismiss the player. `red_card_probability` is 0, so there is no separate instant-red roll.

**Goalkeeper.** Automatic, on both teams. A shot has to account for where that goalkeeper is standing. The starter does not: from anywhere inside 25 m of the goal centre it kicks at the farther post.

**No extra time, no penalties.** The match ends 1500 cycles after kick-off, draws included. In the tournament, ties then break by goal difference, goals scored, fewest yellow cards (a direct red would count as 2.5 yellows), fewest fouls, then random.

## What the starter does

`StarterAgent` is the policy you inherit until you override a method. `Agent2` in `agent.py` returns immediately, so those players take no actions and stand in formation.

On the ball, in order: shoot, else pass if an opponent is within 10 m, else dribble, else hold if the nearest opponent is farther than 2.5 m, else clear.

- Shoot: inside 25 m of the goal centre, `kick_one_step` at the farther post. No goalkeeper check.
- Pass: 12 points on a 2 m ring around each field teammate. Drops targets farther than 30 m from the ball, closer than 2 m to yourself, past `offside_line_x - 0.5`, or with an opponent in a ±15° sector. Among the rest, picks the largest `x`. `arrive_in` is 5. No check of who reaches the ball first.
- Dribble: three rays of 5 m toward goal, at −30°, 0°, and +30°. Skips a point within 1 m of the pitch edge, and an occupied ±20° lane. Picks the point closest to goal.
- Off the ball, only if no teammate can kick: intercept if you are within 3 cycles, or if you are no slower than the fastest teammate and fewer than 3 cycles behind the fastest opponent. If the opponent reaches the ball first, run to a point a few metres from the ball toward your own goal. Otherwise jog to `home_position`, with dash power 100, 75, or 50 from stamina ratio above 0.7, in the middle, or below 0.5.

Several teammates can all intercept the same ball. The block point ignores teammates. Marking does not exist. Passes only happen when someone is within 10 m.

Calling `super().on_ball(agent)` or `super().off_ball(agent)` runs this policy for that phase.

## Seeing what you decided

```python
note(agent, "pass", to=mate.uniform_number, score=0.82)
```

Then:

```bash
python3 a3.py match MINE SIMPLE --right :Agent2
python3 a3.py why
python3 a3.py why --list
python3 a3.py why -t MINE --stack chase
python3 a3.py watch
```

`a3.py why` shows the labels, how often each fired, and how many of your players shared one label in the same cycle. Traces are on unless `--no-trace`. Replays land in `logs/*.rcg`.

`agent.add_log_message`, `add_log_circle`, and `add_log_line` draw on the replay, but only while debug mode is on, and the level argument is a protobuf enum that student code is not allowed to import. `note` is the debug channel that works from `agent.py`.

Team names in `a3.py match` are the two positional arguments and must differ. Code is chosen with `--left` and `--right`:

| Spec | Code |
|---|---|
| omitted | `src/student/agent.py`, class `Agent1` |
| `:Agent2` | same file, class `Agent2` (stands still) |
| `full` | HELIOS, the reference used in grading |
| `path/to/agent.py` | that file, class `Agent1` |
| `path/to/agent.py:Alpha` | that file, class `Alpha` |

`python3 a3.py doctor` checks the install. If UDP 6000 is busy, pass another port with `-p`.
