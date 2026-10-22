# Results log

Append-only. Every measured number goes here. Batch rows come from `dev/batch.py summary <tag>` (raw rows in `dev/results/<tag>.jsonl`).
GD is our goals minus theirs, scores mapped by team name. SE = sd/√N. Matches cannot be paired (no simulator seed, see A3.4), so A/B uses SE_Δ = √(SE_a² + SE_b²).

## Environment (A1, 2026-10-22)

- `uv` 0.13.5 → CPython 3.11.17 in `.venv`; `requirements.txt` installed as pinned (psutil 5.8.0 built fine).
- rcssserver 19.0.0 and proxy 1.1.3 downloaded and extracted with the README steps (run the scripts with `sh`; they are not executable in git).
- Stubs generated with `.venv/bin/python -m grpc_tools.protoc …`. `a3.py doctor`: **all good**.
- **Gotcha: the repo path contains a space ("SEM 5").** rcssserver re-splits its argv on spaces, so `--include=<path with space>/base.conf` fails ("error while parsing '--include"). Framework files must not change, so matches run through a space-free symlink:
  ```bash
  ln -sfn "$PWD" ~/col333a3
  cd ~/col333a3 && .venv/bin/python /home/parth/col333a3/a3.py match …   # the script path must be the link path
  ```
  `a3.py` uses `os.path.abspath(__file__)`, which keeps the link. `dev/batch.py` does this automatically.

## A2: first match

| date | match | result | wall | notes |
|---|---|---|---|---|
| 2026-10-22 | MINE(v0a) vs full, solo | **FULL 6–0 MINE**, valid | 45 s play, 54 s total incl. start-up; ≈103 CPU-s for the 12 processes | budget 3% (worst #4); `full` ended on the **left** although asked `--right` |

## A3: Day-0 probes (`dev/probe_agent.py`)

### A3.1 Server params (`note "sp"`, 226 fields, player 2)

| param | value | | param | value |
|---|---|---|---|---|
| ball_decay | 0.94 | | tackle_dist | 2.0 |
| ball_speed_max | 3.0 | | tackle_back_dist | **0.0** |
| ball_accel_max | 2.7 | | tackle_width | 1.25 |
| player_decay | 0.4 | | tackle_exponent | 6 |
| player_speed_max | 1.05 | | tackle_cycles | 10 (a miss freezes 10 cycles) |
| real_speed_max | 1.0 | | max_back_tackle_power | **0.0** |
| player_accel_max | 1.0 | | foul_exponent | 10 |
| dash_power_rate | 0.006 → **accel 0.6** at effort 1 | | foul_cycles | 5 |
| max/min_dash_power | 100 / **0** | | foul_detect_probability | 0.5 |
| side/back_dash_rate | 0.4 / 0.7 | | red_card_probability | 0 |
| kickable_area | 1.085 (margin 0.7 + size 0.3 + ball 0.085) | | kick_rand | 0.1 |
| catchable_area | 1.3 (l 1.2, w 1.0), catch_probability 1.0 | | kick_power_rate | 0.027 |
| stamina_max | 8000, inc 45/cycle, extra 50 | | max_moment | 180, inertia_moment 5 |
| stamina_capacity | **130 600** (wm.self shows 129 700 at cycle 46) | | effort_min / dec_thr / inc_thr | 0.6 / 0.3 / 0.6 |
| recover_dec_thr / recover_min | 0.3 / 0.5 | | goal_width | 14.02 |
| penalty_area_length / half_width | 16.5 / 20.16 | | their/our_penalty_area_line_x | 36 / −36 |
| half_time | 75 (s) → 750 cycles | | offside_active_area_size | 2.5 |

Max turn at speed v is 180/(1+5v): 180° standing, 30° at full speed. Atul's `_cycles` hard-codes accel 0.62 and vmax 1.05; the real values are 0.6 and 1.05.

### A3.2 `wm.cycle` semantics

- `wm.cycle` **equals the rcg `show` cycle** of the same state (ball positions match to 0.01 m at offsets 0; ±1 differ). The snapshot has no lag.
- It never repeats across a player's decisions (0 duplicates in 1114 decisions of one player). Our code only runs in PlayOn (mode 2), and the clock does not advance during stopped play: the rcg repeats a `show` cycle up to 51 times at restarts.
- The range seen in decisions is about 46…1499. Each player gets about 1110 decisions per match (4456 for 4 players).
- `agent.budget` at the first decision: about 74 993–74 995 ms left, so import and `__init__` cost ≈5–7 ms. `decision_remaining_ms` ≈995–1000.

### A3.3 Helper audit (one call each, inside try)

| Helper | Result |
|---|---|
| `predict_opponent_reach_step(agent, opp, pos, vel, 20)` (the docstring's 5 args) | **TypeError** (missing receive_point, max_cycle, description) |
| `predict_opponent_reach_step(…8 args…, "T")` | ok → (14, point) |
| `predict_player_turn_cycle(sp, None, …)` / `inertia_final_point(None, …)` | **AttributeError** (needs a PlayerType we cannot legally get) |
| `get_opponent_nearest_to(agent, Vector2D)` | **raises** ("The input should be a Vector2D or two numbers") |
| `agent.memory["x"]` | **TypeError**: `Memory` object is not subscriptable |
| `opp.card` | **AttributeError**: other players have no card field |
| `get_opponents_from_ball(agent)` | ok but **drops the opponent whose unum equals ours** (filters on `wm.self.uniform_number`): returned 4 of 5. New bug |
| `get_dash_power_to_keep_speed(agent, 0.8, 1.0)` | ok → 80.0, because `wm.self.id` happens to be 0 = the only type id. Still fragile; not used |
| everything else (`first_ball_speed`, `ball_move_step`, `inertia_point`, `calculate_ball_inertia_final_point`, `cycles_to_reach_distance`, `effective_turn`, `estimate_min_reach_cycle`, `estimate_virtual_dash_distance` (=0.0), `predict_kick_count`, `calc_max_velocity`, the other lookups, `home_position`, `points_around`, `steps_required`, `nearest_to`) | ok |

`wm.self` also carries `catch_probability`, `catch_time`, `get_safety_dash_power`, `side`, `stamina_capacity`, `face_direction`, `card`, `foul_probability`. `wm` has `stoped_cycle`, `time_stopped`, `set_play_count`, `left/right_team_score`, `helios_home_positions`, `kickable_teammate_id`/`kickable_opponent_id`.

### A3.4 Determinism

- **rcssserver 19 has no `server::random_seed`**: `-o server::random_seed=7` is rejected ("'server' has no parameter called 'random_seed'").
- `player::random_seed` (42 in base.conf) only seeds heterogeneous player types. The server log prints a time-based "Simulator Random Seed" every run.
- **The same configuration twice gave MINE 0–7 FULL and FULL 6–0 MINE**, and the sides were swapped too. Matches are not repeatable, so **paired seeds are impossible**. Use unpaired SE_Δ.
- **Sides are assigned by the server, not the command line.** In 4 solo runs asking `--right full`, `full` ended left twice. In the batch smoke test the candidate was left both times, including when asked right. `batch.py` alternates the request and records the real side (`cand_left`).

### A3.5 Rule counts from rcg (`dev/rcgstats.py`)

Play-mode suffix = the offending side; card/charge bits are the rcssserver PlayerState flags (TACKLE 0x1000, TACKLE_FAULT 0x2000, FOUL_CHARGED 0x20000, YELLOW 0x40000, RED 0x80000). Tackle count is index 8 of the `(c …)` command counters.

| match | ours: fouls / Y / offside / back-pass | `full`: fouls / Y | notes |
|---|---|---|---|
| a2_first (v0a) | 0 / 0 / 0 / 0 | 1 / 0 | our players charged 4× by `full` |
| det_a (v0a) | 0 / 0 / 0 / 0 | 0 / 0 | |
| det_b (v0a) | 1 / 0 / 0 / 0 | 3 / 1 | |
| smoke_000 (v0a) | 0 / 0 / 0 / **1** | 1 / 1 | **v0a conceded a back-pass** (indirect FK in our box) |
| probe_full (starter) | 0 / 0 / 1 / 0 | 2 / 1 | |

- **`full` commits about 1–3 fouls per match with normal tackles, sometimes with a yellow.** So normal tackles are called as fouls in this server, consistent with §2.1b.
- No catch faults or illegal-defence events were seen.

### A3.6 `foul=True` tackle (FoulProbe vs `full`, 11 attempts)

- **In range (dist ≤ 2, tackle_probability > 0): 6 attempts. All 6 charged the holder** (FOUL_CHARGED, frozen `foul_cycles`=5).
- **4 of the 6 were called** (foul_charge_l → direct free_kick_r; one at x = −26.9). The other 2 went unseen, at x −39.3 and −34.8.
- **1 yellow** (cycle 190). It is the only attempt where the holder was nearer to us than the ball (holder 0.78 m, ball 1.14 m) and we faced the ball (rel 1°). The other called fouls had the ball nearer than the holder (69, 145) or rel 54° (482): no card. This is consistent with §2.1b's card geometry.
- **Out of range (dist 2.3–2.5, tp = 0): 4 attempts, all TACKLE_FAULT** (a miss that freezes us 10 cycles). Never tackle at tp = 0.
- `foul_probability` > `tackle_probability` at every distance (e.g. 0.53 → 0.76 at 1.9 m; 0.97 → 1.00 at 1.1 m), as `foul_exponent` 10 vs 6 predicts.
- Against Agent2: 0 attempts (static players never hold the ball).
- **Verdict:** a seen foul (≈50–65%) gives a direct free kick where it happened. It is a tool only for stopping a breakaway, and only with the ball nearer to us than the holder (no card). §4.6 stands; E17 needs an A/B before use.

## B1: batch runner throughput
