# Audit of `game-api.md`

Checked against `src/student/interface.py`, `src/student/framework/runtime.py`, `src/student/framework/policy.py`, `src/utils/tools.py`, `base.conf`, `src/decision_makers/goalie_decision_maker.py`, `src/decision_makers/play_on_decision_maker.py`, `src/decision_makers/set_play_decision_maker.py`, plus the world-model protobuf (`idl/service.proto`), `src/student/framework/world.py`, `src/utils/memory.py`, `src/strategy/starter_strategy.py`, `src/sample_player_agent.py`, and rcssserver 19.0.0 (`Player::tackle`, `Referee::checkFoul`, `FoulRef`, `ServerParam` defaults). The bundled server binary reports `19.0.0`.

"Changed" means `game-api.md` was edited. Quotes are the old claim and the replacement.

## Confirmed, left as written

- Submitted file is `src/student/agent.py`, graded class `Agent1`. `a3.py` `_team_env` sets `STUDENT_AGENT` to `Agent1` when no class is given. Import line matches `interface.py`.
- `Agent1` subclasses `StarterAgent` and overrides `on_ball` / `off_ball`. `interface.py` `StarterAgent`.
- Five players, goalkeeper uniform 1, student code not called for that process. `base.conf` `a3::team_size = 5`. `src/decision_makers/decision_maker.py` `DecisionMaker.make_decision` returns after `GoalieDecisionMaker` when `is_goalie` or `uniform_number == 1`. `PlayOnDecisionMaker.make_decision` is the only caller of `on_ball` / `off_ball`.
- No channel between the four field players. `runtime.py` header and `IAgent` memory are per process.
- Roles in the `4-3-3-5aside` file: 1 Goalie, 2 CenterBack, 3 OffensiveHalf side L pair 4, 4 OffensiveHalf side R pair 3, 5 CenterForward. `src/formations/4-3-3-5aside/offense-formation.conf` role array. The live slot from `Tools.home_position` does not use this file; that sentence was changed (below). The table itself was left.
- Two halves of 75 seconds, step 100 ms, 750 cycles a half, 1500 a match, no extra time, no shoot-out. `base.conf` `server::half_time`, `server::simulator_step`, `server::nr_extra_halfs`, `server::penalty_shoot_outs`, `server::extra_half_time`.
- Student code runs once per cycle, field player, `PlayOn` only: `on_ball` when `wm.self.is_kickable`, else `off_ball`. `PlayOnDecisionMaker.make_decision`. Set plays are `SetPlayDecisionMaker` with `SETPLAY` default `"helios"`, action `helios_set_play`.
- A normal exception still sends actions already queued; `BudgetExceeded` is a `BaseException`. `PlayOnDecisionMaker.make_decision`, `runtime.py` `BudgetExceeded`.
- `agent` is read-only. `world.py` `AgentView.__setattr__`.
- `agent.memory` is a `Memory` object, not a dict. It holds `dash_distance_tables`. `src/utils/memory.py` `Memory`, `IAgent.__init__`. `cycles_to_reach_distance` reads `agent.memory.dash_distance_tables`. Extra attributes work (`Memory` has no slots). Replacing the table breaks the helper. Indexing `agent.memory[key]` does not.
- `numpy` is not in `runtime.py` `BLOCKED_IMPORTS`. `scipy` is blocked with the reason "plain Python and numpy only", and `scipy` is in `requirements.txt`. A C call still running at `hard_ms` 1500 calls `os._exit`. `runtime.py` `_Watchdog._loop`.
- Blocked import groups that were already named (`scipy`, framework packages, protobuf, the named network modules, `ctypes`/`cffi`, `gc`/`inspect`/`traceback`/`atexit`) match `BLOCKED_IMPORTS`. Private aliases (`_ctypes`, `_socket`, `_posixsubprocess`, `_multiprocessing`) stay blocked and are not spelled out. The network row already says "and the other network modules", which covers `urllib3`, `ftplib`, `smtplib`, `telnetlib`, `poplib`, `imaplib`, `xmlrpc`, `webbrowser`, `selectors`.
- Runtime rejections named in the doc (write via `open`, `os.system`, `os.fork`, `os.remove`, `os.kill`, sockets, `subprocess`) are in `_BLOCKED_EVENTS` / the `open` hook. The sentence is a subset: the hook also rejects `os.forkpty`, `os.exec`, `os.rename`, `os.mkdir`, `os.chmod`, `os.chdir`, `os.killpg`, `shutil.copyfile` / `move` / `rmtree`, `sys.settrace`, `sys.setprofile`, and others. Not rewritten; the sentence does not say the list is complete.
- `helios_*` and `bhv_*` are stripped. `policy.py` `verdict`. Default `POLICY` is `strip`, which drops the bad action and keeps the rest. `policy.py` `MODE`, `check`.
- Neck and view commands do not add information under full state. `base.conf` `fullstate_l` / `fullstate_r`. `policy.py` still allows `neck_` and `view_` prefixes; the doc says they do not matter, not that they are stripped.
- Budget: `a3::budget_match_s = 75` becomes `BUDGET_MATCH_MS` 75000 in `a3.py` `_team_env`. `Budget.remaining_ms`, `Budget.decision_remaining_ms`, `ceiling_ms` 1000, `hard_ms` 1500, `max_cuts` 5. `BudgetView` is read-only. Startup (`load_student` and `cls()`) is `startup_ms`. `a3.py` `summarise` scores a team by the max `spent_ms`, not the sum. One player's `Budget` does not spend the others'. Exhausted or benched players emit nothing (`PlayOnDecisionMaker.make_decision`).
- Coordinates, `Vector2D` methods, and clockwise angles match the `interface.py` header.
- `server_params` fields named in the doc exist on `ServerParam` in `idl/service.proto`.
- `base.conf`: full state both sides, `player_rand = 0`, `ball_rand = 0`, `kick_rand = 0.1`, `player_types = 1`, `subs_max = 0`, `use_offside = true`, `forbid_kick_off_offside = true`, `offside_active_area_size = 2.5`, `red_card_probability = 0`, `illegal_defense_number = 0`, `drop_ball_time = 50`, no extra halves, no shoot-outs. `ServerParam::kickOffOffside` returns `M_forbid_kick_off_offside`; when true, `Referee::placePlayersInTheirField` pulls a player out of the opponent half at kick-off. `addParam("illegal_defense_number", ..., "if be 0, illegal defense rule will be disable")`.
- `neck_direction` does not exist. `face_direction` and, on `Self` only, `relative_neck_direction` do. `idl/service.proto` `Player` and `Self`. The `interface.py` header lists `neck_direction`; the doc correctly says that attribute is absent.
- `wm.self` fields listed (position, velocity, body and face, stamina, effort, recovery, stamina capacity, kickable, kick rate, uniform, goalie, tackle and foul probability, ball reach, dist and angle from ball, card, kicking, tackling, type id) are on `Self`. Other players have no `card`. `CardType` is `NO_CARD`, `YELLOW`, `RED`.
- Ball fields listed exist. No inertia field on `Ball`. `Tools.inertia_point`, `Tools.calculate_ball_inertia_final_point`.
- Other-player fields listed exist on `Player`, including `inertia_final_point`. `wm.teammates` excludes you (`interface.py` header). The goalkeeper is in that list for a field player.
- Intercept step fields and `self_intercept_info` exist on `InterceptTable`. `0` means nobody (`idl/service.proto` comments).
- Defense lines exclude the goalkeeper and, for the non-player lines, include the ball. `idl/service.proto` `WorldModel` comments. `kickable_*_existance` spelling matches. Scores, cycle, game mode, last kicker exist.
- Own-half offside: `OffsideRef::setOffsideMark` seeds the second defender at 0, so the line is never behind halfway for the attacking side. A teammate with `x < 0` is not past it. Left as written.
- Both keepers emit `helios_goalie` on `PlayOn`. `GoalieDecisionMaker.make_decision`. Student `on_ball` / `off_ball` are not called for uniform 1. Catch geometry fields exist on `ServerParam`. The file comment says `is_kickable` is false while the keeper holds the ball.
- `predict_opponent_reach_step`: goalkeeper inside `their` penalty rectangle uses `catchable_area`, otherwise `kickable_area`. `Tools.predict_opponent_reach_step`. Returns `(1000, None)` on give-up and when `estimate_min_reach_cycle` is negative. `CONTROL_AREA_BUF = 0.15`. Tackling sets `bonus_step = -5`, which requires five extra cycles (`n_step - bonus_step <= cycle`).
- Post-catch keeper restart: `SINCE_CATCH = 60`, modes `GoalieCatch_` or `FreeKick_`, `catch_time` within 60, ball `x < -36` and `|y| < 20`. Kickable: smart kick to `(-10, ±25)` (y opposite the ball), speed 2.7, threshold 1.5, `max_steps` 2. Otherwise `body_go_to_point` at power 100, threshold 0.5. `GoalieDecisionMaker._clear_to`, `_my_restart`. Other restarts return false and `SetPlayDecisionMaker` emits `helios_set_play`.
- Kick launch speed in `Action.kick` is `dist * (1 - decay) / (1 - decay ** n)` with `n = max(1, int(arrive_in))`, and `dist` from the ball to the target. At or above `ball_speed_max` the requested speed is `ball_speed_max` and the threshold is 0.1. `accept_late` is clamped to at least 1. `max_steps` is 3. The formula sentence was left. The 2.7 m and 45 m figures were not this formula; those were changed.
- `Action.dribble` queues `distance_threshold=1.0`, `dash_power=100.0`, `dash_count=2`, `dodge=True`. The "fixed parameters" sentence was left.
- `Action.kick_one_step` uses `ball_speed_max` and always queues. `hold`, `clear`, `advance_ball` (interface text says 30 m), `stop_ball` (interface text says it can fail with a fallback still running) match the wrappers.
- `go_to_point` default threshold is `max(ball.dist_from_self * 0.1, 1.0)`. `dodge=True` uses `Body_GoToPointDodge` and does not pass a threshold.
- `Tools` names in the tables match `interface.py` `_EXPOSED` plus `home_position`, `points_around`, `steps_required`, `nearest_to`. `predict_opponent_reach_step` in the header omits `ball_move_angle`, `receive_point`, and `description`. The real signature is the one in `src/utils/tools.py`.
- `first_ball_speed`, `ball_move_step` (ceil of the series), `steps_required` (nearest neighbouring step, `None` if the ball never arrives), `inertia_point`, `calculate_ball_inertia_final_point`, `effective_turn` (`moment / (1 + inertia_moment * speed)`), `predict_player_turn_cycle` (turns only) match `src/utils/tools.py`.
- `cycles_to_reach_distance`: 0 if `dash_dist <= 0.001`; else the 50-entry table from `update_dash_distance_table` (speed starts at 0, accel is `max_dash_power * dash_power_rate * effort_max`), then `ceil(rest / real_speed_max)`. No turn, no current speed, no obstacle. Built when `IAgent.set_player_types` runs.
- `estimate_virtual_dash_distance` sums a decay of `0.8 * real_speed_max` over `min(10, pos_count, seen_pos_count)`. It is a pad, not a run distance.
- `get_dash_power_to_keep_speed` does `agent.player_types[agent.wm.self.id]`. `player_types` is keyed by `PlayerType.id` (`IAgent.set_player_types`). `Self.id` is the proxy object id (`idl/service.proto`), not `type_id`. The lookup can miss. Formula, not stated in the doc: `speed * (1 - player_decay) / (dash_power_rate * effort)`.
- `predict_kick_count` buckets: above 2.5 returns 3, above 1.5 returns 2, else 1. The immediate 1 from `calc_max_velocity` runs only when `unum` is self and `is_kickable`. Outside `PlayOn` and `PenaltyKick_` it returns 1; student code is only called in `PlayOn`.
- Lookups: `nearest_to` is min `dist2` or `None`. Sorted helpers keep `uniform_number >= 0`. `get_teammate_nearest_to` does not drop the goalkeeper. `exist_opponent_in` tests opponent positions. `get_opponent_goalie` matches `their_goalie_uniform_number`.
- `points_around` steps `+360/n` from `start_deg`. In this frame that is clockwise.
- Back-pass: `CatchRef::ballCaught` / `ballPunched` call `callBackPass` when the keeper handles a ball last played by a teammate, and the later mode is `IndFreeKick`. `ServerParam::BACK_PASSES` defaults true. `base.conf` does not turn it off.
- Foul is never a penalty kick. `FoulRef::analyse` goes to `IndFreeKick` only when the ball is still in the fouling side's penalty area, otherwise `FreeKick`. `PenaltyRef::penalty_foul` runs only in a shoot-out, which `base.conf` disables. The "never a penalty" clause was kept. The "always hits" and "always indirect / always yellow" clauses were not true and were changed.
- Second yellow calls `Player::redCard` and `discard`. `red_card_probability` 0 disables the separate instant-red roll in `Referee::checkFoul`.
- `StarterAgent.on_ball` order: shoot, else pass if nearest opponent `< 10`, else dribble, else hold if nearest `> 2.5`, else clear. Shoot is `kick_one_step` inside 25 m at the farther post (`goal_width / 2 - 0.5`), no keeper check. Pass uses 12 points at radius 2, `arrive_in` 5, max `x`. Dribble rays are −30, 0, +30 at 5 m, lane ±20. Dash power is 100 / 75 / 50 at stamina ratios `> 0.7`, middle, `< 0.5`. Several players can intercept. `block_point` ignores teammates. `Agent2.on_ball` and `off_ball` return immediately. `super()` runs this policy.
- `note(agent, what, **fields)` matches `framework/trace.py` `note`. `a3.py` has `why`, `why --list`, `why -t`, `why --stack`, `match` names must differ, `--left` / `--right` specs, `doctor`, and `-p`. `add_log_message` / `add_log_circle` / `add_log_line` no-op unless `debug_mode` (`IAgent`).
- Tournament tie-break (goal difference, goals scored, yellows with a direct red as 2.5, fouls, random) is not implemented in the files under review. The same sentence is in `llm.md`. Not changed.

## Changed

### Sandbox block list was missing names that `BLOCKED_IMPORTS` rejects

Source: `runtime.py` `BLOCKED_IMPORTS`.

Old: the process row was `` `subprocess`, `multiprocessing`, `threading`, `concurrent` ``; the loader row had no `cloudpickle`; the shared-state row had no `dbm`, `posix_ipc`, `sysv_ipc`, `signal`, or `resource`.

New: `` `subprocess`, `multiprocessing`, `threading`, `concurrent`, `runpy`, `pty`, `tty` ``; `` `pickle`, `marshal`, `dill`, `cloudpickle`, `importlib`, `imp`, `pkgutil` ``; `` `mmap`, `sqlite3`, `shelve`, `dbm`, `posix_ipc`, `sysv_ipc`, `tempfile`, `shutil`, `fcntl`, `signal`, `resource` ``.

### The filter does not drop every non-`Action` name, and it also drops the `*_of` communication actions

Source: `policy.py` `verdict`, `_NO_COMMS`, `_RAW`, `_ALLOWED_PREFIXES`.

Old: "`Action` is the whole action space. The filter drops anything else." and "`say`, `attention_to`, `point_to`".

New: "`Action` is what you queue. The default mode removes a banned action and still sends the legal ones from that decision. A name the filter does not recognise is dropped the same way." and "`say`, `attention_to`, `attention_to_of`, `point_to`, `point_to_of`".

Raw `dash`, `turn`, `kick`, `tackle`, `catch`, `move` and the `body_` / `neck_` / `view_` / `focus_` prefixes are allowed. Student code cannot build them: `service_pb2` is blocked.

### Intercept ids are proxy object ids, not list indexes

Source: `idl/service.proto` `InterceptTable` comments and `Player.id` / `Self.id`.

Old: "Ids into the player lists. `0` means nobody".

New: "Proxy object ids, matched to `Player.id`. `0` means nobody".

### `home_position` during student play is `StarterStrategy`, not the 5-a-side offense/defense switch

Source: `a3.py` `_team_env` (`USE_STARTER` is `"1"` unless the side is `full`), `SamplePlayerAgent._initialize_strategy`, `StarterStrategy.get_position`, `ROLE_MAP` in `src/strategy/formation_file.py` (`{1: 1, 2: 2, 3: 7, 4: 8, 5: 11}`), `StarterStrategy._predict_ball_position`, `_apply_offside_rule`. The offense/defense rule and the `offside_line_x - 0.5` clamp live on `FormationStrategy`, which this process does not use.

Old: "The framework calls it offense when your side reaches the current ball first, with one extra cycle of optimism if the ball is in their half, and defense otherwise. The slot is then clamped so it is not past `offside_line_x - 0.5`. ... In 5-a-side the extra formation bias for uniform numbers above 6 never applies."

New: "It is the starter rectangles, not the `4-3-3-5aside` files in the role table. Uniforms 3, 4, and 5 read the slots written for 7, 8, and 11. The point follows where the ball will be when the first player reaches it, then x is clamped to `offside_line_x - 1`. If the fastest teammate reaches the ball in under 50 cycles and the ball at that cycle is further forward, the clamp moves up to one metre short of that point."

### `"T"` keys off velocity x and the receive point, and it also changes the control-area subtraction

Source: `Tools.predict_opponent_reach_step`.

Old: "`"T"` skips the virtual-dash credit for a ball faster than 2 m/cycle that is past the offside line or past `x = 30`." The tools table said "the helper treats `"T"` differently for a fast ball past the offside line".

New: "`"T"` does so when the ball's initial velocity has `x > 2` and the receive point is past the offside line or past `x = 30`: it skips the virtual-dash credit, and it subtracts only the control area instead of the control area plus 0.5 or 0.2." The tools table now says "`"T"` changes the buffer when `first_ball_vel.x() > 2` and the receive point is past the offside line or past `x = 30`".

### `estimate_min_reach_cycle` returns −1 when the player is behind the target, not the other way around

Source: `Tools.estimate_min_reach_cycle`. `target_to_player.x() < -1` after rotating into the target's direction. The return is otherwise `max(1, int(abs_y / speed_max))`.

Old, in the bounds table: "`-1` if the target is already behind the player." The tools table said "`-1` if the target is already past the player".

New, both places: "`-1` if the player is more than 1 m behind the target along its travel." The bounds table also says the positive result is at least 1.

### The one-cycle and full-coast distances follow `ball_speed_max` 3.0, not the old 2.7

Source: `Action.kick` (the cap is `sp.ball_speed_max`). rcssserver 19 `ServerParam::BALL_SPEED_MAX = 3.0` (comment: was 2.7) and `BALL_DECAY = 0.94`. `base.conf` does not override either. For `arrive_in = 1` the ideal speed equals `dist`. The infinite coast is `ball_speed_max / (1 - ball_decay)` = 50 m. `BALL_ACCEL_MAX` is still 2.7; that is not the speed `Action.kick` requests.

Old: "A target past about 45 m is short of the point even before noise, because of `ball_speed_max`. `arrive_in = 1` past about 2.7 m is just maximum power." Also "a target beyond about 45 m lands short" and "`arrive_in=1` past about 2.7 m is simply maximum power".

New: "A target past `ball_speed_max / (1 - ball_decay)` is short of the point even before noise. At the server defaults, 3.0 and 0.94, that is 50 m. `arrive_in = 1` asks for a launch speed equal to the distance, so past `ball_speed_max` it is just maximum power." The kick section says the same 50 m figure, and "`arrive_in=1` past `ball_speed_max` (3 m at the server default) is simply maximum power and always succeeds".

The launch-speed formula itself was already the code and was not changed.

### A foul does not always connect, is not always indirect, and is not always a yellow

Source: rcssserver 19 `Player::tackle` and `Referee::checkFoul`, `FoulRef::callFoul` / `analyse`. `ServerParam::TACKLE_DIST = 2.0`, `TACKLE_BACK_DIST = 0`, `MAX_BACK_TACKLE_POWER = 0`, `FOUL_EXPONENT = 10`, `FOUL_DETECT_PROBABILITY = 0.5`. The `interface.py` `Action.tackle` docstring still says the foul always charges and is never a penalty, and that ahead is twice the force of behind. That docstring does not match this server. The "never a penalty" part does match `FoulRef`.

Old: "Lunge at a ball roughly 1–2 m away. ... Ahead is about twice the force of behind, and a ball that is behind you loses up to half of that again. ... `foul=True` is a deliberate foul. It connects, and it is a yellow if the referee sees it. ... The restart is an indirect free kick, never a penalty." The rules section said "`Action.tackle(..., foul=True)` always hits. ... A seen foul is a yellow and an indirect free kick, including inside the box." The black-box row said a card is drawn with probability `foul_detect_probability` alone.

New: a ball behind the body misses because `tackle_back_dist` is 0; `±180` adds no speed because `max_back_tackle_power` is 0. `foul=True` is a foul only when an opponent can already kick; the contact is still rolled under `foul_exponent` 10. A seen foul is indirect only inside your own penalty area, and direct otherwise, and never a penalty. A yellow also needs the opponent dashing, between you and the ball, and facing the ball.

### Starter pass, dribble, and intercept predicates were looser than the code

Source: `StarterAgent.valid_target`, `dribble`, `off_ball`.

Old pass: "past the offside line". New: "past `offside_line_x - 0.5`" (`target.x() > wm.offside_line_x - 0.5`).

Old dribble: "Skips out of bounds". New: "Skips a point within 1 m of the pitch edge" (`pitch_half_length - 1` and `pitch_half_width - 1`).

Old off-ball: "intercept if no teammate can kick and you are within 3 steps, or you beat the nearest teammate and are within 3 steps of the nearest opponent." The `or` let the second branch drop the kickable check, "beat" was strict, and "within 3 steps of the nearest opponent" is not `my_steps < nearest_opp + 3`.

New: "Off the ball, only if no teammate can kick: intercept if you are within 3 cycles, or if you are no slower than the fastest teammate and fewer than 3 cycles behind the fastest opponent." The code is `not kickable_teammate_existance and (my_steps <= 3 or (my_steps <= first_teammate_reach_steps and my_steps < first_opponent_reach_steps + 3))`.

### `predict_kick_count` does not test an arbitrary `unum`

Source: `Tools.predict_kick_count`.

Old: "Returns 1 immediately if this player can already produce `first_speed`".

New: "Returns 1 immediately when `unum` is you, the ball is kickable, and this touch can already produce `first_speed`".
