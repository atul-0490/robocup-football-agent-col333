# Brief: build a new COL333 A3 agent from scratch

You are working in a new repository that contains the TA framework for COL333 Assignment 3 (IIT Delhi): a fork of PY2D running a 5-a-side RoboCup 2D Soccer Simulation match on rcssserver 19. Your job is to write, from an empty `src/student/agent.py`, the decision-making for our four field players, and to prove with measurements that it beats our previous best agent.

Everything below comes from about two weeks of experiments: roughly 1,500 measured matches, about 150 A/B arms, replay analysis, and a review of the HELIOS-base source code. Every number in this brief was measured or read from code. Treat the "proven" parts as the design to rebuild. Treat the "rejected" parts as things not to retry without a new reason. Treat the "open" parts as the experiments worth running.

Work in small steps. After every step, run the fuzz bench and a short batch of matches, and write the numbers in `dev/RESULTS.md` (the lab notebook). Ask the user before replacing the submitted agent, before committing, and before deleting anything.

---

## 0. The bar to beat

Our previous best agent is called **v30**. If the user gives you access to the old repo (`/home/atulk/asm/Sem5/COL333-A3`), its code is `dev/snapshots/v30/agent.py`. Copy it into this repo as `dev/reference/v30/agent.py` and use it as the control arm in every comparison. Read it when a detail below is unclear, but write your own code.

| opponent | matches | goal difference per match | goals for / against |
|---|---|---|---|
| `full` (the TA's HELIOS reference team) | 130 | **−2.07 ± 0.11** (sd 1.21; W/D/L 3/9/118) | 0.43 / 2.50 |
| starter (TA bot) | 6 | +4.5 | conceded 0 |
| `:Agent2` (TA's static bot) | 6 | +9.0 | conceded 0 |

HELIOS beats every agent we have built. The realistic goal is to lose by less and to score more, while still winning every match against weak teams.

**Deadlines.**
- Phase 1, about 70 % of the grade: matches against fixed TA agents, HELIOS among them. Due **Thu 29 Oct 2026, 17:00 IST**.
- Phase 2, about 30 %: a class tournament, round-robin then a best-of-3 knockout, early November.

v30 stays the submission until your agent beats it in a proper A/B test (§9). Never ship an untested agent.

---

## 1. What is graded, and the hard rules

Breaking any of these rules voids a match or gets the team excluded.

**What is graded**
- `src/student/agent.py`: class `Agent1` is evaluated. Also keep a class `Agent2` in the file: the TA's static bot, whose `on_ball` and `off_ball` return immediately. Local tests use it as an opponent.
- `report.txt`: at most 2 pages. The first line is the names and entry numbers.
- Nothing else is graded. Do not edit framework files (`src/student/interface.py`, `a3.py`, the formations, `base.conf`). The single exception is the keeper file in §2.6.

**Imports**
- Allowed: `from src.student.interface import StarterAgent, Action, Tools, note`, the Python standard library, and `pyrusgeom` (`Vector2D`, `AngleDeg`, `Line2D`, `Sector2D`).
- `numpy` is technically allowed, but don't use it: a long C call cannot be interrupted by the timer.
- The sandbox blocks: `scipy`; framework internals (`src.student.framework`, `src.utils`, `src.behaviors`, `src.decision_makers`, `src.strategy`, ...); network modules; `subprocess`, `multiprocessing`, `threading`, `concurrent`; `ctypes`; `pickle`, `marshal`, `importlib`; `tempfile`, `shutil`, `signal`, `resource`; `gc`, `inspect`, `traceback`, `atexit`.
- Also forbidden: writing files, `os.system`, `print` (use `note(agent, "label", key=value)`), and `time.sleep`.

**Never raise**
- Wrap the whole body of `on_ball` and `off_ball` in `try/except Exception`, with a fallback.
  - On the ball: `Action.clear(agent)`.
  - Off the ball: `Action.go_to_point(agent, Tools.home_position(agent))`, and inside its own try, `Action.turn_to_ball(agent)`.
- **Never catch `BaseException`.** `BudgetExceeded` is one, and catching it is penalised.
- A traceback marks the match INVALID.

**Time budget**
- Each player has 75 s of CPU for the whole match. The import, module-level code and `__init__` count toward it.
- Each decision may take at most 1 s of wall clock.
- 5 cut-offs bench the player for the match, and a decision still running at 1.5 s disconnects him.
- Read `agent.budget.decision_remaining_ms` inside every candidate loop and return the best answer so far.
- Targets: p99 under 50 ms per decision, and under 20 % of the budget per match. v30 uses 8–13 %, with p99 30–50 ms and a max around 250 ms.

**State and communication**
- `agent` is read-only. Keep state on `self` (private to this process), or as attributes on `agent.memory`. `agent.memory` is an object, not a dict, and you must not replace its `dash_distance_tables`.
- There is **no communication**. The 4 field players are separate processes, and `say`, `point_to` and `attention_to` are banned.
- Coordination must therefore come from **identical, deterministic computation on the identical full-state world** (§3).

**What the framework controls**
- Our code runs **only in PlayOn**, and only for uniform numbers 2–5.
- The keeper (uniform 1) and every set piece are framework code that you cannot change. That includes kick-off, kick-in, free kick, corner, goal kick, everyone's position before the kick, and the keeper's restart after a catch.
- The action filter bans `helios_*`, `bhv_*` and the communication actions.

**Other rules**
- Grading runs **Python 3.11**. Compile-check with 3.11 (e.g. `~/.local/share/uv/python/cpython-3.11-*/bin/python3.11`). Avoid 3.12-only syntax.
- Tournament tie-breaks, in order: goal difference, goals for, fewest yellow cards (a red counts as 2.5), fewest fouls, then random.

---

## 2. The game, as it actually behaves

### 2.1 Match format and world model
- A match is 1,500 cycles (two halves of 750) at 10 cycles/s. The server is synchronous, so a local match takes about 100 s of wall time.
- **Full state.** Positions, velocities and body angles of all 10 players and the ball are exact. Two things are uncertain: kick noise (`kick_rand` 0.1) and what other players decide.
- **Coordinates** are always our frame. Our goal is at x = −52.5 and we attack +x. +y is to the right, and angles in degrees run clockwise (0 = +x, 90 = +y).

### 2.2 Constants
Read these once from `agent.server_params`; the defaults are in brackets.

| constant | value |
|---|---|
| `ball_decay` | 0.94 |
| `ball_speed_max` | 3.0. A kick travels at most 3 / (1 − 0.94) = 50 m. |
| `player_decay` | 0.4 |
| `player_speed_max` | 1.05 |
| `dash_power_rate` | 0.006, i.e. acceleration 0.6 per cycle at power 100 |
| `inertia_moment` | 5. Turn limit = 180 / (1 + 5·speed). |
| `kickable_area` | ≈ 1.085 |
| `catchable_area` | ≈ 1.3 |
| `tackle_dist` | 2.0 |
| `tackle_back_dist` | 0. Tackles only work in the forward arc. |
| pitch | 105 × 68; goal width 14.02; penalty area 16.5 deep, half-width 20.16 |
| `stamina_max` | 8000. Once stamina drops below 2400, recovery falls for the rest of the half. |

### 2.3 Roles
The framework's formation is a 1-2-1 diamond:
- uniform 2 = centre-back;
- 3 = left half;
- 4 = right half;
- 5 = centre-forward.

In the formation file these are roles 2, 7, 8 and 11.

### 2.4 World-model gotchas
- `Vector2D.x()` is a method, not an attribute.
- `wm.teammates` excludes you but **includes our keeper**: filter on `is_goalie` and `uniform_number > 0`. `wm.opponents` includes their keeper.
- The sorted `Tools` helpers keep uniform number 0.
- `Tools.get_opponents_from_ball` drops the opponent whose uniform number equals yours.
- Several `Tools` helpers can raise. Wrap them.
- **Never mix** the proxy's `wm.intercept_table.self_reach_steps` with team-mates' `ball_reach_steps`. They come from different models, and mixing them made two of our players both believe they were the chaser. Compute reach for everyone with your own single function (§3.1).

### 2.5 Actions
The first body action you queue that succeeds is the one executed, so always queue a fallback.

**On the ball**
- `Action.kick(agent, target, arrive_in, accept_late)`
  - Requested launch speed = dist·(1 − 0.94) / (1 − 0.94^arrive_in), capped at 3.0. It may take up to 3 touches.
  - If it cannot meet `arrive_in + accept_late`, it shields the ball instead, and a fallback queued after it never runs.
  - v30 uses `accept_late=2`.
- `Action.kick_one_step`: one touch at maximum pace, now.
- `Action.dribble(target)` has fixed settings (power 100, two dashes per kick, dodge on). The carrier moves only about 0.74–0.8 m per cycle while a sprinting defender moves 1.0, so dribbles get caught from behind.
- `Action.hold` shields for one cycle.
- `Action.clear` is wide and fast and never fails.

**Off the ball**
- `Action.go_to_point(target, max_dash_power, distance_threshold, dodge)`.
- `Action.intercept` always sprints at power 100.
- `Action.tackle(direction, foul)`.
- The turn actions.

### 2.6 Referee and keeper facts
- **Offside**
  - When one of our players touches the ball, every team-mate beyond the offside line is "marked". The line is max(0, ball x, x of their second-last player, keeper included).
  - A marked player is offside only if he is the next to touch the ball.
  - The ball carrier can never be offside.
- **Back-pass.** If our keeper catches a ball we last kicked, they get an indirect free kick. Never pass to our keeper. Never hold or tackle in our box in a way that sends the ball to him.
- **Tactical foul** (`tackle(..., foul=True)` on an opponent who can kick the ball)
  - The contact almost always succeeds (`foul_exponent` 10).
  - The referee sees it with p = 0.5. A seen foul is a direct free kick, or an indirect one inside our own box.
  - A yellow comes only with the dangerous geometry: the holder is nearer to us than the ball, in front of us, and facing the ball. Two yellows send the player off.
- **The keeper** (both teams in local matches)
  - In open play it is the HELIOS goalie.
  - After a catch (its restart, in FreeKick mode) it moves to a box corner (−37, ±18.5), on the side with fewer opponents.
  - Each cycle it then passes to a mate who reaches the ball's path within 8 cycles with a lead of at least 10 cycles over every opponent.
  - Otherwise, after 35 cycles, it kicks long at speed 3.0. It kicks earlier if the best long ball lands at x ≥ −10. The long ball goes where the first opponent meets it furthest upfield.
  - **Check that this repo's `src/decision_makers/goalie_decision_maker.py` is this updated TA version** (`HOLD = 35`, `CORNER = (-37.0, 18.5)`), not the original one, which clears to (−10, ±25). `game-api.md` still describes the original. The TA confirmed the updated keeper is the grading version, so test with it.

---

## 3. Architecture: proven

With 4 players and many actions each, the joint action space is far too big to search. Factorise it:

1. **Every cycle, every process runs the same world analysis** (`_prepare`, cached per cycle):
   - physics constants;
   - the reach estimate for every field player and for their keeper;
   - offside marks;
   - online-calibration bookkeeping;
   - restart-phase tracking.
2. **Only the player on the ball searches over ball actions**, by expected value (§4).
3. **The other three follow one team plan**: a chaser plus a role assignment (§5).
   - Every process computes the same plan: the same inputs, deterministic tie-breaks by uniform number, and hysteresis on the previous cycle's plan, which every process also computed.
   - **Compute the team plan every cycle in both `on_ball` and `off_ball`**, so the hysteresis state stays identical across processes.

**One file.** Only `agent.py` is submitted.
- Put a `P` dict at the top holding every tunable and every feature switch. Variants are then generated by overriding `P`, and an A/B test flips one switch.
- Order the sections as: physics helpers → `Agent1` → `Agent2`.
- Inside `Agent1`: entry points (try/except) → prepare and estimator → restart tracking → offside marks → calibration → on-ball (checks, candidate generators, P models, V model, search, commitment, fallback) → team plan → defence tasks → attack jobs → formation → assignment and stickiness → movement and stamina → tackles and fouls → utilities.

### 3.1 Physics and the shared reach estimator
This is the single most valuable piece. Going from "several players chase" to "exactly one chaser" was worth +1.3 goals a match.

- **`move_cycles(px, py, vx, vy, body, tx, ty, buf, limit)`** simulates turn-then-dash.
  - While the target is more than 12° (`TURN_TOL`) off the body direction, turn: the step is at most 180 / (1 + 5·|v|), and the player drifts with v *= 0.4.
  - Otherwise dash at power 100 along the body: v += 0.6·direction, cap |v| ≤ 1.05, p += v, v *= 0.4.
  - Return the first n at which the player is within `buf` of the target.
- **`ball_path(bx, by, vx, vy, horizon=45)`**: ball positions with v *= 0.94 per cycle, stopping when the ball leaves the pitch.
- **`intercept_time(player, path, buf)`**: the first t with `move_cycles(...) <= t`.
  - Prune with the bound "distance − buf > 1.05·t".
  - If the player never catches the ball, use the path's last point plus the time to reach it.
- **Use the same function for every player**, ours and theirs. The buffer is `kickable_area`; for their keeper with the ball inside their penalty area, use `catchable_area`.
- Store:
  - `squad` = [(t, unum, pos, vel, body)] for self plus field team-mates;
  - the best opponent's t and unum;
  - the path itself.

### 3.2 Restart-phase tracking
- **When a phase opens.** On the first PlayOn cycle after a stoppage: the cycle gap is > 1, or `wm.last_set_play_start_time` changed (read it with `getattr`).
- **The spot.** spot = ball − velocity / 0.94.
- **The kind**, from the spot:
  - kick-off if |spot| < 2.5;
  - corner if |x| > 50 and |y| > 29;
  - kick-in if |y| > 32;
  - goal kick if |x| > 43.5 and |y| < 12;
  - otherwise free kick, which covers fouls, offsides and keeper restarts.
- **The taker** is the side with the player nearest the spot.
- **When it closes:** when the other side controls the ball.

### 3.3 Offside marks
Do it exactly as the referee does:
- When one of us is within kickable range and was not already marked, mark every team-mate beyond the line.
- Clear the marks when an opponent controls the ball or play stops.
- A marked player never chases, never receives a pass, and walks back to 1.5 m onside.

### 3.4 Online calibration
- Each player keeps a Beta posterior of P(kept) per (action kind, zone). The prior is the fitted table, with a weight of 15 observations (`CAL_K`).
- Zones are our third, midfield and their third (x < −17.5, |x| ≤ 17.5, x > 17.5).
- **Outcome rule**:
  - lost if an opponent controls the ball first;
  - kept if a team-mate controls it, or if I still have it 4 cycles later;
  - dropped (unscored) after 40 cycles.
- This makes the same code play carefully against HELIOS and more boldly against weak teams.

---

## 4. On the ball: expected-value search (proven)

### 4.1 Order of checks
1. If a team-mate with a lower uniform number is also within kickable range, he plays it: turn to the ball and leave it.
2. If a shot is coming at our goal and the ball is in our box, `Action.clear`.
3. Finish a power shot that is already in progress.
4. In their penalty area, if a one-touch kick already beats the keeper, `kick_one_step` at that aim.
5. Otherwise run the **search**.
   - A kick in progress (multi-touch) is kept for 3 cycles with a small bonus (+0.07, or +0.12 if forward). It is dropped if it becomes invalid or an opponent comes within 1.4 m.
6. If nothing was found, the fallback ladder: one-touch shot near goal → pass to the furthest runner → short carry → `clear`.
7. Special case: on a slow ball under pressure (ball speed toward goal < 0.15 and nearest opponent < 2 m, or an opponent reaches the ball within 3 cycles), only shots this touch can deliver are allowed. Power shots need wind-up touches.

### 4.2 The score
```
Q(a) = P(a) · V_ok(a) + (1 − P(a)) · aversion · V_lose(a)
```
- **Nothing is hard-filtered** except hopeless passes (race margin ≤ −3). The older "filter everything risky, then clear when nothing survives" produced 200 of our 270 clearances, and most of them gave the ball away.
- **aversion** = 1 + 0.12·lead + 0.40·lead·max(0, t − 0.35), where t = cycle / 1500 and lead = our score − theirs. Clamp it to [0.55, 1.8]. A team that leads, especially late, plays safer.
- **Look one pass ahead (`_with_next`)**: the top 5 candidates also get a small, discounted value for what the receiver can do next (a shot from there, or an open mate further up).

### 4.3 Probability models
All are fitted on logged matches against HELIOS.

- **Pass = a race.**
  - For a kick that reaches the target in `arrive` cycles, step the ball cycle by cycle and compute how many cycles late the fastest opponent is (the race margin).
  - Opponent buffer is 1.05; their keeper in his box gets 1.85.
  - Margin 0, 1, 2, 3, 4, 5+ maps to **P = 0.25, 0.33, 0.62, 0.78, 0.86, 0.91**.
  - A lost race (margin < 0) gets 0.30 + 0.07·margin, with a floor of 0.06.
  - `arrive` = the fastest kick the receiver can meet whose speed at the target is ≤ 1.1 m/cycle, so he can stop it.
- **Dribble and hold, by zone** (our third / midfield / their third):
  - dribble **0.95 / 0.74 / 0.42**;
  - hold **0.97 / 0.87 / 0.62**;
  - both lower when opponents are close. A dribble with less than 2.2 m of room is interpolated down from 0.20.
- **Exposed dribbles** (beyond x = 0).
  - Model the ball as running 1.2 m ahead of the carrier at 0.8 m/cycle.
  - If any field opponent can get within 1.5 m of that path before the carrier passes, the dribble is "exposed".
  - Exposed dribbles keep their own Beta posterior, with prior 0.55 × the zone P.
  - This was worth part of +0.49, measured together with knock-ons.
- **Shot = a simulation** (`goal_p`).
  - Step the ball. At every point inside their penalty area, and at the goal line, compute how many cycles late their keeper is to get within catch range. The keeper moves by `move_cycles` from his current state.
  - Keeper margin < 0 → **0.03**; margin 0, 1, 2, 3+ → **0.10, 0.85, 0.93, 0.93**. This was fitted on 220 real on-target shots.
  - × **0.45** if a field opponent can reach the path (within 0.9 m) in time.
  - Beyond 18 m: × max(0.2, 1 − 0.08·(distance − 18)).
  - 0 if the ball misses the mouth (|y| > goal half-width − 0.15) or dies first.

### 4.4 Value model
- **Measured fact:** after HELIOS wins the ball, it scores 71 % of the time if it was in our third, 21 % in midfield, and 30 % in their third. Our own possessions score about 0 unless we reach a shot.
- **V_have(p)** = max( min(0.04 + 0.62·progress, 0.45), 0.9·xG(p) ), with progress = (x + 52.5) / 105.
  - xG(p) is a power shot (2.7 m/s) from p at both posts (aim ±(7.01 − 0.7)) and at the centre: ball travel cycles vs the keeper's time to the aim point, (distance − catch radius) / 0.9 + 1. Turn that margin into P with the table above.
  - Halve it per field opponent within 1.2 m of the line.
  - Apply the beyond-18 m factor, and set it to 0 beyond 30 m from the goal line.
- **V_lose(p)** = −0.05 − 0.92·max(0, −x) / 52.5. That is −0.05 anywhere in their half, falling to about −0.97 at our goal line.
- **Pass V_ok** = V_have(target) + 0.012·min(space at target, 8) + 0.02·max(0, ground gained).
- **Hold V_ok** = 0.9·V_have(ball). Holding only buys time.

### 4.5 Candidates
Each generator loop checks `decision_remaining_ms`.

- **Shots**
  - 9 aims across the mouth, inset 0.7 m from the posts.
  - Allowed within 36 m of the goal line and 32 m of the goal centre.
  - Two kinds per aim: a one-touch shot at the fastest speed this touch can give (≥ 1.2, from `Tools.calc_max_velocity`), and a 2–3-touch **power shot at 2.7** with a 1–2 cycle delay. The power shot is allowed only if no opponent can reach tackle range before it is struck.
  - Skip an aim if a team-mate stands within 0.95 m of the line.
  - Value: Q = P·1 + (1 − P)·aversion·V_lose(aim).
- **Passes**
  - **Direct passes** to team-mates.
  - **Lead passes** into space ahead of a mate, 4–14 m ahead, at a few angles.
  - **Through balls**: lead passes 14–18 m into space ahead of forward runners.
  - **Balls in behind**: for a runner near their line, 12 m ahead, at y offsets −5/0/+5, speeds 2.0 and 2.6, minimum gain 2 m. These use a **full-path race**: simulate the whole ball path, and compare our runner's first reach with every opponent's (keeper with his catch radius).
  - **Job passes** to the point the runner or link player is already running to.
  - **Outlet**: into the path of the furthest-up mate.
  - **Cut-back** from the byline toward the penalty spot, and **cross** from the wing into the box.
  - **Ring passes**: 8 points on a 3 m ring around each mate, only when nothing else scores ≥ 0.55.
- **Pass filters**
  - Length 5–26 m, or up to 38 m for a pass from the wing inward in their last 24 m.
  - Target not inside our penalty area + 2 m, and not more than 12 m backwards.
  - **Above x = −22, no backward passes**, except during our restart phase (§7).
  - A pass gaining < 4 m is allowed only when pressed (nearest opponent < 4 m) or cutting inside by ≥ 6 m.
  - The receiver must be onside. Lead passes never go to men at the offside line.
  - No opponent within 1.2 m of the pass segment.
  - The race margin must be ≥ the floor (−3, raised by ADAPT, below).
- **Knock-on** (+0.49 together with exposed dribbles)
  - One touch into the space toward goal, then sprint onto it. Directions 0 and ±20° toward goal (or toward (40.5, 0) when wide); speeds 1.0, 1.3, 1.6 and 1.9, each within what this touch can give.
  - Scored with the full-path race. The carrier drifts during the kick cycle. Opponents get a 1.4 m tackle reach, the keeper his catch radius.
  - Conditions: nearest opponent ≥ 2 m, ball x ≥ −10, gain ≥ 4 m, stamina ≥ 2,900.
  - Reason: after a ball in behind, a runner who dribbles is caught (16 of 18 were), and a knock-on is not.
- **Dribbles**
  - Lengths 5 and 8 m, plus 12, 15 and 20 m drives when the nearest opponent is > 5 m away.
  - Directions: straight at goal, plus 40° and 20° inward when |y| > 4, otherwise ±25°.
  - **Escape** directions away from the nearest opponent (0, ±35°).
  - Never dribble in our box. Skip a dribble gaining < 0.8 m unless pressed.
- **Push**: kick the ball 5–16 m ahead into free space when the nearest opponent is ≥ 4 m away.
- **Hold.** Never inside our penalty area: back-pass risk.
- **Clear**: P 0.17, 25 m, only below x = 10, upfield and wide.

**ADAPT.** Track outcomes of our own kicks. A kick is "bad" if they score, they get the ball, or the ball ends more than 8 m behind the target x within arrive+2 to arrive+12 cycles. Every 4 outcomes: a failure rate above 50 % raises the margin floor (max +2); below 20 % lowers it (min −1).

---

## 5. Off the ball: one team plan (proven)

### 5.1 Chaser
- The chaser is the fastest player by the shared estimator, among those not marked offside.
- Keep last cycle's chaser unless someone else is at least 2 cycles faster (`CHASE_HYST`).
- **Exactly one player chases, ever.** Every second chaser we tried tested worse.

### 5.2 Mode: attack or defend
- **Shot coming**: the free ball crosses our goal line within the posts (+0.8 m) within 30 cycles, and no sooner than the chaser's time + 2.
- **Defend** when a shot is coming, or the ball is "loose and deep" and not rolling forward for us. Loose and deep: nobody has it, ball x < 8, and not (ball x > −8 and our chaser wins by more than 1 cycle).
- **Attack** when the free ball rolls forward (vx > 0.2, ball x > −8), **but only if our chaser wins the race** (`FWD_FIX`). Without that condition, their pass rolling our way was read as our attack.
- Otherwise attack if we have the ball or our chaser wins the race.
- When the race is within 3 cycles and ball x ≥ 8, keep the previous mode.

### 5.3 Should the chaser intercept?
- Shot coming: yes, if he reaches it within 5 cycles.
- **Their ball in our half (x < 5): no.** The holder's marker jockeys instead; chasing their ball tested worse.
- Otherwise yes if the ball is loose in our box, or if ball x ≥ −28 and the ball is contested (chaser time ≤ max(6, opponent time + 5)).
- Never when we have the ball.
- Below 2,600 stamina the chaser **walks** (governed `go_to_point` to the meeting point) instead of `Action.intercept`, which always sprints.

### 5.4 Outlet
While we defend with the ball at x ≥ 8, the furthest-up player stays up as a runner and target.

### 5.5 Defence tasks
Goal-side man marking, plus the formation for spare players.

**A shot is coming.** The tasks, in order:
1. cover: the point on the shot line where we beat the ball;
2. screen: the most central non-shooter within 30 m of goal;
3. press: 1.5 m from the ball toward goal;
4. near post: (−51.5, ±6).

**Otherwise**
- **Press / jockey the holder.** Stand 1.2 m goal-side of the ball on the ball–goal line, weight 1.6. If the ball is loose and they will win it, use the ball's point instead. Never dive in.
- **Mark every other opponent field player.**
  - Project his position 3 cycles of inertia ahead: position + velocity × (1 − 0.4³) / (1 − 0.4).
  - If he is more than 50 m from our goal, he is not marked.
  - Otherwise the marker stands min(3.5 m, 30 % of his distance to goal) goal-side of him, on his line to our goal centre, weight 1.3.
  - Order the tasks by danger (distance to our goal), so with fewer free players the least dangerous man is dropped first.
- **Spare players take formation slots** (`FORM_ZONE`, part of the +0.6 to +0.9 formation gain).
  - Use the barycentric formation's four slots for the ball position (§5.7), deepest first.
  - These replaced a sweeper plus fixed zone spots at (−40.5, ±6), which pulled two of our players into our box at their kick-offs and goal kicks.

### 5.6 Attack jobs
These apply to everyone except the carrier (or the chaser, if he is intercepting). Part of the formation gain is `FORM_ATT`.

- **Runner**: the player furthest up. His run point:
  - x = min(offside line − 1.15, ball x + 18, 50.5), and at least ball x + 8;
  - y chosen from {0, ±4, ±6, ±12} with the cost 0.08·|y| − 2.5 (to keep the same side as last cycle) + 3 per defender ahead within 3.5 m in y + 1.2 per defender within 8 m.
- **The others take formation slots**: the CB slot (job "safety") and the two half slots (job "link").
  - Cap each slot at x ≤ offside line − 1.
  - Assign by minimum total travel cycles over all permutations, ties broken by uniform number.
- Before the formation, the jobs were:
  - safety: behind the ball, no higher than halfway, goal-side of their deepest forward;
  - link: a short option 12 m ahead, on the side with more room.
  The formation version is better. **Dropping the formation in attack while the ball is in midfield cost 0.55–0.70 goals a match**, so keep it everywhere.

### 5.7 The barycentric (Delaunay) formation
This is how HELIOS positions players (Akiyama & Noda 2008). It was the biggest gain since 26 Oct: **+0.6 goals a match** (v30 vs v27: −1.97 vs −2.57 at N ≈ 39; it held at N = 130).

**Build the table offline** with a dev script, where scipy is fine (never in the agent):
- Source: the framework's `normal-formation.conf` (in the proxy's `formations-dt` folder; the old repo has it at `my-formations/formations-dt/normal-formation.conf`).
- It is JSON: `"data"` is a list of 115 samples, each with `"ball": {x, y}` and role keys `"1"`…`"11"`, each `{x, y}`.
- Take roles `"2"`, `"7"`, `"8"`, `"11"` (CB, left half, right half, CF).
- Delaunay-triangulate the 115 ball positions, which gives 220 triangles.
- Embed both in `P`:
  - `FORM_PTS`: 115 tuples of (bx, by, cbx, cby, lhx, lhy, rhx, rhy, cfx, cfy);
  - `FORM_TRI`: 220 tuples of (i, j, k).

**At runtime**
- Clamp the ball to the pitch and find the triangle that contains it.
- Compute barycentric weights and blend the four slots.
- If the ball is outside every triangle, use the nearest sample.
- Cache the result per ball position (one point location per cycle; under 220 triangles).

**Alternatives we tried**, none better than this diamond:
- compact (3 m deeper, 20 % narrower): −0.21;
- deep (6 m deeper in our half): −0.53;
- up (halves and CF 4 m higher in their half): −0.10;
- futsal 2-2 box: +0.70 vs the old zone spots;
- futsal 3-1: +0.40 vs the old zone spots.

### 5.8 Assignment and stickiness
- **Assignment**: brute force over all permutations (at most 4! = 24, so exact).
  - Minimise Σ weight × `move_cycles`(player → task point, buf 0.8, limit 25). "cover" counts its cycles twice.
  - Role weights: cover 2.2, screen 1.4, near 1.3, far 1.6, press 0.9, run 1.0, safety 1.0, link 0.6, man marks 1.3, holder 1.6, sweep / formation slot 0.8.
  - Ties are broken by the tuple of uniform numbers.
- **Stickiness**: keep last cycle's jobs (with freshly computed points) unless the new plan is cheaper by more than 3 weighted cycles.
  - Always take the new plan when the chaser changes in attack, when the attack formation is on, or when the chaser is among the old jobs.

### 5.9 Movement and stamina
- **Stopping and dodging.** If you are within the task's threshold, turn to the ball. Thresholds: press 0.5, man marks 0.6, cover 0.4, link 1.4, safety 1.6, others 1.3.
  - Otherwise `go_to_point` with `dodge=True` only when an opponent is within 2.3 m and you are outside our third.
- **Urgent runs**:
  - the runner, when stamina ratio > 0.25;
  - a link moving up in attack, > 0.40;
  - the presser when defending, > 0.30;
  - man marks when defending, > 0.30;
  - **recovery**: when we defend and I am upfield of the ball, > 0.30.
- **Critical runs**: press and man marks in our third.
- **Stamina governor**
  - sustain = 45 × recovery.
  - Stamina ≥ 4,000: power 100 if urgent, else 70.
  - Between 2,700 and 4,000: linear between sustain and top.
  - ≤ 2,700: sustain.
  - Critical runs: 100 while stamina > 2,600, else sustain.
  - Result: 0 of 240 player-matches lost recovery, against 12 of 96 before.

---

## 6. Tackles and fouls (proven)

**When to try at all.** Only when we don't have the ball and our own kick isn't still leaving, and `tackle_probability` > 0.
- Never within 9 m of our goal line: back-pass risk.
- Never at a ball rolling away upfield while I am behind it.
- If nobody holds the ball, I win the race, and we are outside our box: intercept instead.

**Tactical foul** (HELIOS's own tool; **+0.38 goals a match**). Use `foul=True` on a holder when all of these hold:
- ball x < 0 and |y| < 18;
- holder within 40 m of our goal;
- not in our penalty area (+1 m margin);
- I have no card;
- `foul_probability` ≥ 0.55.

It costs about 0.4–0.7 fouls and 0.2–0.5 yellows a match, with no reds. Tuning results:
- TF_NEED 0.45: +0.15;
- TF_NEED 0.65: −0.01;
- fouling only below x = −10: **−0.51**;
- |y| < 12: −0.21.

**Ordinary tackle.**
- Requires p ≥ 0.72 (0.85 in our box; +0.05 when carded).
- EV = p·R − (1 − p)·M must exceed a floor:
  - outside the box: R = 0.40, M = 0.35, floor 0.16;
  - in the box: R = 0.85, M = 0.90, floor 0.02.
- Never in the dangerous geometry (holder nearer than the ball, in front, facing it).
- **Direction**: the relative angle in −150…150, in steps of 15, that pushes the ball furthest upfield. Tackle power falls linearly to 0 at 180°. Add a small credit for going wide.

---

## 7. Restarts: what is ours and what the data says

Our code takes over only once the ball is in play after a restart.

**Proven (in v30).**
- **`RS_KEEP`**: for 40 cycles after **our** kick-in, free kick, corner or goal kick, backward passes are allowed and aversion is × 1.4.
- **`FWD_FIX`**: see §5.2.

**Where v30 concedes after restarts** (81 matches against `full`). GA200 = their goal within 200 cycles of play after the restart; the base rate is about 8 %.

| restart | per match | GA200 | what happens |
|---|---|---|---|
| our kick-in | 1.4 | **40 %** | In our third, lost at the touchline ~7 cycles after the throw. In their third, lost in their corner. |
| our keeper's restart | 1.0 | **33 %** | In all 12 cases inspected: the keeper's long ball after its 35-cycle wait, won by `full` at (+3, ±26). |
| our free kick, midfield / their third (mostly after their fouls) | 3.0 | 18 % | 71 of 244 of these sequences end in another foul. |
| their goal kick | 0.2 | **56 %** | They keep the ball ~80 cycles and play out past us. |
| their keeper's restart | 0.5 | 37 % | We win their long ball near halfway, then lose it again. |
| their free kick in our third (our fouls) | 0.4 | 36 % | |

The keeper's choice, and everyone's position before every restart kick, are framework code. The levers we do have are the receiver's decision, the support around him, and the rest-defence once we lose the ball.

---

## 8. Rejected: neutral or worse against `full`

Don't repeat these without a new reason. N was 20–100 per arm.

**Defence shape**
- zonal defence instead of man marking;
- a fixed sweeper;
- lane marking (marks pulled toward the passing lane): worse;
- tight box marking;
- cut-back guard and cut-back screen;
- double team; a second chaser; role hysteresis;
- a defensive formation learned from HELIOS replays: much worse;
- pass-target prediction marking;
- shot-line markers; offside trap; ball-trap point;
- shot-line blocking near our box (`DEF_BLOCK`, `BOX_BLOCK`).

**Pressing**
- presser lead (aiming where the ball will be);
- counter-press;
- a looser contest margin for loose balls (+0.70 at N = 36 → +0.17 at N = 100);
- lower tackle thresholds;
- chasing a ball they already hold;
- pressing their kick-off receiver.

**Ball security**
- forced wide clearances;
- banning inward passes in our third;
- a "contested ball = defend" mode;
- tackling toward the touchline.

**Attack shape**
- open-space support;
- CYRUS-style unmarking;
- a learned attacking shape;
- two strikers; a second rest defender; all-in attack;
- an onside breakaway run;
- pass-reachable support;
- pushing the rest defender up;
- `BACK_OUTLET`, a backward safety outlet in their half: goals for fell to 0.10 a match;
- a short support man after our restarts (`RS_SUP`): +0.15 ± 0.36, noise;
- the attack formation only in our half: −0.55 to −0.70.

**On the ball**
- self-passes; knock-and-run with a full-speed push;
- finer candidate sampling; 12-direction knock-ons; short dribbles;
- 2-ply action chains;
- an imitation ranker trained on HELIOS's choices: much worse;
- pass-execution variants;
- a ball-retention game whenever 2+ opponents are within 4 m (`CROWD_KEEP`).

**Shooting**
- open-angle long shots: worse;
- one-touch shots at the corner away from the keeper: −0.50;
- a last-resort shot: neutral;
- making `_xg` consistent with the shot model (`XG_SIM`): fewer goals.

**Value model**
- possession value or hybrid value instead of territory/xG (hybrid: −0.60, z −3.5);
- values learned from 364 replays.

**Tuning.** More than 15 one-knob screens (fouls, pressing, marking, stamina, risk, `XG_GAMMA`, `T_CAP`, shot range, `SHOT_FAR`): none beat the values above.

**Restart switches**, all within noise:
- marking far attackers at their kick-off, goal kicks and free kicks (`KO_FIX`, `FAR_MARK`, `RS_FAR`);
- keeping marks at their restarts (`RS_MARK`);
- retention when tired (`REST_KEEP`);
- jockeying wide carriers down the line (`WIDE_JOCKEY`);
- no box chase (`BOX_NOCHASE`).

**The pattern.** Single changes move goal difference by at most ~0.2 a match, which is below what 100-match tests can resolve. The big gains were all **structural**:

| change | gain |
|---|---|
| one shared estimator → one chaser | +1.3 |
| calibrated soft EV search + goal-side man marking | ~+1.4 |
| barycentric formation | +0.6 |
| knock-ons + exposed dribbles | +0.49 |
| tactical fouls | +0.38 |

Off-ball repositioning alone rarely pays against HELIOS, which wins the ball back too fast for better positions to matter. The formation was the exception, because it fixed concrete holes.

---

## 9. How to measure

There is no seed, so matches cannot be repeated or paired.

### 9.1 The harness
Build these tools, or copy them from the old repo if the user allows. The old repo's `dev/batch.py`, `dev/arena.py`, `dev/bench.py` with `dev/server_params.json`, `dev/variant.py`, `dev/make_submission.py`, `dev/restarts.py`, `dev/formations.py` and `dev/hfo_lab.py` work with this framework as they are.

- **One match:** `.venv/bin/python a3.py match CAND OPP --left <agent.py> --right full -p 6000 --no-trace`.
  - The two team names must differ.
  - The output contains `result : <LEFT> x-y <RIGHT> [valid]` and `wall clock : Ns`.
  - Opponent specs: `full`, a path to `agent.py`, `path:Class`, or `:Agent2`.
  - The server decides which side each team plays, so map scores by team name.
- **Batch runner**:
  - N matches in parallel on separate ports (base + 10·slot), alternating `--left` / `--right`;
  - one JSONL row per match (gf, ga, gd, valid, side, budget %, cut-offs, fouls, cards);
  - retry NO_SHOW_DATA starts;
  - after each match, kill orphan proxies **on that port only**. Never `pkill -f sample_player`, which also matches your own shell.
  - Also scan each team's `.out` log for `Traceback`, `BENCHED`, `BUDGET`, `STUDENT CODE RAISED` and `SandboxViolation`.
- **Interleaved arena**: several arms round-robin per slot, so every arm sees the same machine conditions. Separate control batches on different days ranged from −1.86 to −2.53.
- **Stats**:
  - mean GD, SE = sd / √N, Δ = mean_B − mean_A, SE_Δ = √(SE_A² + SE_B²);
  - report GF and GA too.
- **Fuzz bench** (no server):
  - a fake `agent` with random full-state worlds: positions, velocities, bodies, stamina, scores, cycles, cards;
  - edge cases: ball at the corners and touchlines, players stacked on the ball, missing keeper, zero velocities, a player missing after a red card;
  - call `on_ball` / `off_ball` thousands of times;
  - it must print **0 failures**, plus p50/p99/max CPU per decision.
- **Submission checker**:
  - AST scan for banned imports and calls;
  - classes `Agent1` and `Agent2` present;
  - compiles under Python 3.11;
  - `report.txt` ≤ 2 pages with names on the first line.
- **Replay tools**:
  - a restart analysis like the table in §7;
  - conceded-goal sequences;
  - decision labels via `note()` and `a3.py why` / `a3.py why --stack <label>`, which counts how many players fired a label at once. Use it to check that only one player intercepts.
- **Optional HFO-style lab**: short attack / defend episodes on half a pitch, run by a trainer on the offline-coach port of an ordinary match (`server::coach=true`). It gives about 45 attack and 45 defend episodes per 3-minute match and measures attack and defence separately.
  - Our HFO numbers: attacks end CAPTURED 33–40 %, fouled by them 14–26 %, OUT or kick-in 20–30 %, keeper catch 5–11 %, GOAL 7–12 %, with only 0.22–0.36 shots per attack.

### 9.2 The statistics and the rules
- **Spread**: per-match GD against `full` has sd ≈ 1.2–1.4.
  - N = 20 → SE ≈ 0.28
  - N = 40 → SE ≈ 0.20
  - N = 100 → SE ≈ 0.13
- **Screens**: at N ≈ 20–36, only to kill bad ideas. **Winner's curse:** every screen that showed +0.5 to +0.9 at N = 36 shrank to ≤ 0.2 when re-run, except the formation.
- **Adopt a change only if** it reaches Δ ≥ 2·SE_Δ against `full` at N ≥ 60–100, with an interleaved control, **and** it is not worse against starter and `:Agent2`. For Phase 2, also test it against a zoo of different styles (older versions, weak, static).
- **Machine limits** (8 cores, 5 GB):
  - **at most 4 matches in parallel.** With more, servers miss a3.py's 30 s kick-off window and matches go INVALID (NO_SHOW_DATA). Check that no other session is running matches before you start a round.
  - Each match writes about 25 MB of logs; delete them once parsed.
  - Keep the laptop on mains power.
- **Every adopted feature stays a switch in `P`**, so it can be re-tested later.

---

## 10. Milestones

After every milestone: run the bench (0 failures), a short batch, and record the numbers.

1. **M0, setup (30 min)**
   - `a3.py match` runs against `full` and prints a valid result.
   - Python 3.11 is available.
   - The keeper file is the updated TA version (§2.6).
   - v30 is copied as the reference arm, if the user allows.
2. **M1, harness (1–2 h)**: batch runner, arena, stats, fuzz bench, submission checker.
3. **M2, skeleton**
   - `P` dict, physics, shared estimator, single chaser, `Tools.home_position` positioning, safe on-ball (shoot near goal, else clear), try/except everywhere.
   - Accept: bench clean; never two players intercepting; beats starter by > +2 and Agent2 by > +5.
4. **M3, defence**
   - Team plan, goal-side marks, press/jockey, exact assignment, shot-coming tasks, offside marks, stamina governor, ordinary tackles.
   - Accept: goals against `full` clearly below the skeleton's.
5. **M4, on-ball EV search**
   - Race-based passes, dribbles, holds, clears, simulated shots, value model, aversion, commitment, online calibration, ADAPT.
   - Accept: about −2.2 against `full` (v21's level) or better.
6. **M5, attack extras**: balls in behind / through balls, knock-ons, exposed dribbles, power shots, cut-backs and crosses, the one-pass look-ahead.
7. **M6, structure**: barycentric formation for spare defenders and support players, `RS_KEEP`, `FWD_FIX`, tactical fouls.
   - Accept: ≥ v30 against `full` in an interleaved screen.
8. **M7, decide**
   - Interleaved A/B against v30: 40 + 40 first, then 100 + 100 if promising.
   - 6–10 matches each against starter and Agent2, plus the zoo.
   - Final checks and the report. Hand the decision to the user.

---

## 11. Open: worth testing once the base matches v30
Each item is a switch, default off, A/B tested as in §9.

1. **Retention after our restarts**: `RS_KT` 80, `RS_AV` 2.0, i.e. a longer and stricter retention game after our kick-ins and free kicks. +0.35 ± 0.59 at only N = 5. Unconfirmed; the best point estimate we have.
2. **Shoot on sight** (the HELIOS shot gate, below): within 20 m, take any shot with P(goal) ≥ 0.20, even when a dribble or pass scores higher.
   - It scored more (GF 1.0 vs ~0.2, N = 4) but conceded more. A caught shot gives their keeper a restart, and those lead to a goal 37 % of the time.
   - Try a stricter gate (P ≥ 0.3, or a free angle ≥ 20° within 17 m), together with an immediate defensive reset after the shot.
3. **Their goal kicks** (56 % GA200): mark their attackers within ~62 m of our goal during their goal kicks and keeper restarts in their half. This was neutral on an older base; untested on the formation base.
4. **Our kick-ins** (40 % GA200): the receiver at the touchline loses the ball within ~7 cycles. Test safer first touches, a nearby support angle, and a counter-press plus a deeper rest-defence for the first 40 cycles after our kick-in.
5. **Shot model vs xG.** Byline spots beside the post have xG ≈ 0.93, while a real shot from there scores ≈ 0.04, so carriers dribble to the corner and never shoot.
   - Recalibrate the shot model on more shots first (a table by distance, angle and keeper margin).
   - Then make the value model agree with it. Doing the second step alone (`XG_SIM`) cost goals.
6. **HELIOS-base rules** (read from the helios-base / agent2d source in the HFO repo), as ideas rather than code to copy:
   - **Shot gate** (`FieldAnalyzer::can_shoot_from`): within 17 m of goal, sweep aims between the posts. Each opponent within 20 m blocks asin(control radius / distance), using the catch radius for the keeper. Shoot if the largest free angle is ≥ 20° for yourself (≥ 15° for a team-mate).
   - **`ShootGenerator`**: within 30 m, 25 aims. Drop courses the keeper or a field player reaches first. Prefer one-step kicks nobody can reach, and aim away from the keeper: weight 1 − exp(−Δθ² / 200), with Δθ = the angle between the shot line and the keeper.
   - **Chain evaluator**: ball.x + max(0, 40 − distance to goal), plus a huge bonus if the end state can shoot. Any chain that ends in a shootable spot beats every chain that does not.
   - **`Bhv_BasicOffensiveKick`**: dribble only when the nearest opponent is ≥ 5 m away, otherwise pass. Hold if > 2.5 m, else clear.
   - **`CrossGenerator`**: passer within 35 m and receiver within 16 m of goal, onside. Fast first ball (≥ 0.67 × max). Pick the aim with the widest angle gap to opponents.
   - **Chase rule**: go only if my reach ≤ 3 cycles, or (I am the fastest mate and my reach < opponent's + 3).
   - **Tackle** at success p ≥ 0.8.
   - **Block**: the closest player stands on the holder–goal line (Hades2D 2021), or on the predicted dribble path (Cyrus2D base).
   - **Marking** as a global assignment (CYRUS 2021). v30 already does this.
7. **Phase 2 robustness**: student teams play more like weak or aggressive bots than like HELIOS. Measure candidates against a zoo as well as `full`. Tie-breaks count yellows and fouls, so watch the tactical-foul card rate.

---

## 12. Report and references
- **`report.txt`**: at most 2 pages; names and entry numbers on the first line. Cover:
  - the formal model: state = full world; actions = the `Action` API; transitions = server physics, re-implemented, plus opponent races; reward = goals, through a value of field states measured from logs;
  - the factorisation: the on-ball EV search, and the shared team plan with exact assignment and no communication;
  - calibration from logs and the online Bayesian update;
  - the formation;
  - the measurement method;
  - a results table.
- **References**, for the plagiarism check:
  - Akiyama & Noda 2008 (Delaunay formations);
  - the HELIOS team description papers (e.g. HELIOS2010) and the helios-base / agent2d source;
  - Hausknecht et al. 2016 (HFO);
  - CYRUS 2021 (arXiv 2206.02310);
  - the Cyrus2D base (arXiv 2211.08585);
  - Hades2D 2021 TDP.

  Write your own code. Do not paste team code.

---

## 13. Definition of done
- The bench prints 0 failures over at least 1,500 random worlds. Decision p99 < 50 ms, total < 20 % of the budget, 0 cut-offs in matches.
- The submission checker passes under Python 3.11, and the agent has no banned imports or actions.
- An interleaved A/B against v30 with N ≥ 60–100 per arm against `full` shows Δ ≥ 2·SE_Δ, and the agent is not worse against starter and `:Agent2`. Otherwise v30 stays the submission, and you report the numbers honestly.
- `dev/RESULTS.md` records every batch: date, tag, N, GD ± SE, GF/GA and the verdict. A short `handover.md` gives the current state and commands.
- Ask the user before replacing the submitted `agent.py`, and before any commit.
