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

`dev/batch.py run` (v0a vs `full`, traces on). "elapsed" is one match end to end, including start-up and teardown.

| jobs | stagger | N | invalid | cut short | max decision wall | mean elapsed | throughput |
|---|---|---|---|---|---|---|---|
| 4 | 0 s | 8 | 0 | 0 | 30 ms | 57 s | 4.2 matches/min |
| 8 | 0 s | 16 | 0 | 0 | 97 ms | 85 s | 5.7 /min |
| 12 | 0 s | 24 | **24** (NO_SHOW_DATA) | – | – | – | – |
| 16 | 0 s | 32 | **32** (NO_SHOW_DATA) | – | – | – | – |
| **12** | **4 s** | 24 | **0** | **0** | 74 ms | 80 s | **9.0 /min** |
| 16 | 4 s | 32 | 5 (NO_SHOW_DATA) | 0 | 95 ms | 86 s | – |

- **Use `-j 12` (with the default 4 s stagger).** That is the largest setting with 0 invalid and 0 cut-offs.
- The failure mode at high parallelism is not budget cut-offs. A burst of ~150 Python brains starting at once delays kick-off past a3's "replay stopped growing for 30 s" check, so a3 ends the match before kick-off (NO_SHOW_DATA). Staggering launches by 4 s fixes it up to j=12.
- **Orphan proxies:** `sample_player`/`sample_coach` survive a3's process-group cleanup when a match ends early, and would join the next match on that port. `batch.py` now kills any proxy still holding the match's `-p` port after each match.
- The summary was checked against the per-match `result :` lines in a 2-match smoke test run with `--keep` (CAND 0–5 OPP → gd −5; CAND 1–6 OPP → gd −5).

Pooled v0a vs `full` from the throughput runs (thr_j4/j8/j12, 48 valid, 0 cut): every match lost. GD per run: −5.38 ± 0.53, −5.62 ± 0.27, −5.71 ± 0.21. **Back-passes conceded: 0, 2, 2** (4 in 48 matches). Intercept-stack cycles: 59–71 per match.

## B3: baselines (2026-10-22, `-j 12`, traces on)

| date | version | opponent | N | W/D/L | GF/GA | GD ± SE (sd) | budget max | invalid / cuts | stacks/m | notes |
|---|---|---|---|---|---|---|---|---|---|---|
| 10-22 | v0a | full | 30 | 0/0/30 | 0.07/5.63 | **−5.57 ± 0.18** (0.97) | 2.0% | 0 / 0 | 65.8 | back-passes 4; fouls 0.27/m |
| 10-22 | v0b | full | 30 | 0/0/30 | 0.03/5.63 | **−5.60 ± 0.19** (1.04) | 2.2% | 5* / 0 | 99.2 | *5 NO_SHOW_DATA start-up races, replaced by 5 more (i = 30–34); bp 1 |
| 10-22 | v0a | :Agent2 | 20 | 17/3/0 | 1.80/0.00 | **+1.80 ± 0.30** (1.36) | 4.5% | 0 / 0 | 149 | **offside 5.45 per match** |
| 10-22 | v0b | :Agent2 | 20 | 17/3/0 | 1.35/0.00 | +1.35 ± 0.20 (0.88) | 6.7% | 0 / 0 | 279 | offside 6.35/m |
| 10-22 | v0a | starter | 20 | 15/5/0 | 1.20/0.00 | **+1.20 ± 0.20** (0.89) | 2.1% | 0 / 0 | 113 | |
| 10-22 | v0b | starter | 20 | 7/12/1 | 0.50/0.05 | +0.45 ± 0.18 (0.83) | 2.7% | 0 / 0 | 181 | |
| 10-22 | v0a pooled (thr_j4/8/12 + v0a_full) | full | 78 | 0/0/78 | 0.10/5.71 | −5.60 ± 0.12 (1.06) | 2.0% | 0 / 0 | 65.8 | **8 back-passes in 78 matches** |

- **v0b − v0a:** vs full Δ = −0.03 ± 0.26 (tied); vs Agent2 −0.45 ± 0.36; vs starter **−0.75 ± 0.27** (worse, beyond 2·SE).
- **v0 = v0a.** It is tied against `full`, better against both weaker bots, has fewer intercept stacks, and carries 4× fewer cycle-specific patches.
- These agree with Atul's single-match logs (−5.7 vs full, ≈ +1.7–2.2 vs Agent2), so there is nothing surprising. The new findings are the back-passes (≈0.1 per match) and the very high offside count against a static defence.
- v0a never scores against `full` (0.07 goals per match) and concedes 5.6. The per-match sd is ≈1.0, as Atul's data predicted, so N=30 gives SE ≈ 0.18.

## C1–C5: clean v1 (`dev/snapshots/v1/agent.py`)

### What v1 is (vs v0a)

- **Kept** Atul's general primitives: the Q = P·V_ok + (1−P)·aversion·V_bad search; shots via `calc_max_velocity` + keeper race; direct/lead/ring/outlet/job/cutback/cross/push passes; the stoppable-pass `_arrive`; `_race_margin`; `_commit`; `_with_next`; `_aversion`; `_observe`; permutation `_assign` + `_stick`; and the defence tasks (shot-meet, cutback screen, press, posts).
- **Dropped** every cycle-cited branch:
  - `_carry12`, `_release_36`, `_step_aside`, `_hope_shot`, `_shot_aim`;
  - the x/y-banded pass filters and value bonuses in `_score_pass`, `_dribbles` and `_shots`;
  - the 5 extra intercept overrides in `_follow` (keep-intercept, rebound, shot_at, near_pass, ahead, press→intercept).
- **Constants from `server_params`** (`Phys`): accel 0.6, vmax 1.05, decay 0.4, turn moment/inertia, kickable 1.085, catchable 1.3, pitch and box sizes. The motion model now uses the server's order (v += a; cap; x += v; v *= decay). v0a decayed the observed velocity once too often.
- **One shared reach estimator** (`_estimate`): the same `intercept_time` over the free-ball path for all 9 field players, ours and theirs, every cycle. It replaces `_squad`'s mix of `self_reach_steps` and `ball_reach_steps`, and `first_opponent_reach_steps`. Only the plan's chaser intercepts.
- **Tackles (C3):**
  - only when `tackle_probability` > 0, i.e. in the forward arc (`tackle_back_dist` = 0);
  - never within 9 m of our goal line;
  - **skipped when the referee's foul geometry holds** (holder nearer than the ball, in front of us, facing the ball);
  - direction chosen to maximise upfield push under the linear power falloff (`max_back_tackle_power` = 0);
  - never `foul=True`.
- Tunables in one `P` dict; `note()` labels at every decision point (`intercept`, role names, `pass`/`dribble`/`shoot`/`clear`/`hold`, `tackle`, `tackle-skip`, `leave`, `pass-drop`, `*-error`).

### C4: `dev/bench.py` (synthetic full-state worlds, stubbed Action/Tools)

| agent | decisions | exceptions / error notes | on-ball cpu p50/p99/max | off-ball cpu p50/p99/max |
|---|---|---|---|---|
| v1 (n=3000, seed 7) | 9000 | **0** | 0.31 / 6.8 / 13.7 ms | 0.25 / 0.73 / 1.56 ms |
| v1 (n=300, seed 1, loaded machine) | 900 | 0 | 0.98 / 16.9 / 24.9 ms | 0.74 / 2.3 / 3.3 ms |
| v0a (n=300, seed 1) | 900 | 0 (but 196 on-ball calls queue nothing: the "leave" rule) | 0.51 / 21.9 / 24.6 ms | 0.18 / 0.82 / 0.88 ms |

Static scan: imports are only `itertools`, `math`, `pyrusgeom`, `src.student.interface`. No print/open/os/sys/numpy/threading/`player_types`/`strategy`/`add_action`/`memory[`/`BaseException`/bare except. `py_compile` passes under 3.11.17. One `--policy raise` match vs `full`: valid, 0 POLICY lines, 0 tracebacks.

### C5: A/B v1 vs v0 (= v0a), `-j 12`

| date | version | opponent | N | W/D/L | GF/GA | GD ± SE (sd) | budget max | invalid / cuts | stacks/m | fouls/m, Y, offside/m, bp |
|---|---|---|---|---|---|---|---|---|---|---|
| 10-22 | **v1** | full | 30 | 0/0/30 | 0.13/4.43 | **−4.30 ± 0.19** (1.06) | 4.0% | 0 / 0 | **0.0** | 0, 0, 0.07, **0** |
| 10-22 | **v1** | :Agent2 | 20 | 20/0/0 | 4.50/0.00 | **+4.50 ± 0.37** (1.64) | 9.9% | 0 / 0 | 0.0 | 0, 0, 3.15, 0 |
| 10-22 | **v1** | starter | 20 | 20/0/0 | 2.50/0.00 | **+2.50 ± 0.30** (1.36) | 4.5% | 0 / 0 | 0.0 | 0, 0, 0.85, 0 |

- **Δ(v1 − v0a):** full **+1.27 ± 0.26**, Agent2 **+2.70 ± 0.48**, starter **+1.30 ± 0.36**. All exceed 2·SE.
- **Gate M1: PASS.** Not worse (in fact better by >2·SE everywhere); intercept stacks 0 per match (< 5; v0a 66); 0 invalid; 0 cut-offs.
- **Promoted** into `src/student/agent.py` (Agent2 kept). Doctor all good; MINE 3–0 `:Agent2` check match valid.
- Most of the gain against `full` is defensive: GA 5.63 → 4.43, while GF only moves 0.07 → 0.13. Against Agent2 the goals rise 1.8 → 4.5. The data do not yet separate the three causes (one chaser, foul-free tackles, dropped patches). A leave-one-out A/B would.

## Core-logic investigation (2026-10-22/23): v2 → v9

The TA bots are exactly what the initial commit (`508c1a1`) ships: `full` (HELIOS reference, in the framework), the starter `Agent1` (= `StarterAgent`, our `dev/opponents/starter.py`) and the static `Agent2`. Atul only ever changed `src/student/agent.py`.

### Diagnosis (12 v1-vs-full matches kept, `dev/analyze.py`, `dev/goalseq.py`)

- **Calibration point:** `full` vs static players (Agent2 as candidate): **9.83 ± 0.11 goals per match**. v1's defence already removes ~5.5 of those.
- **Turnover cost is flat, not territorial.** P(they score | they win the ball): our third **0.71**, midfield **0.21**, their third **0.30**. Our possessions scored 1 in 154. v0a/v1's value function said the opposite (possession at x=+20 worth 0.47; losing it in midfield costs 0.05).
- **The success model was miscalibrated** (`dev/calibrate.py`): dribbles predicted 0.2–0.3 were kept 0.84; tight passes (margin 0–1) predicted 0.5 were kept 0.30; dribbles in their third predicted 0.8 were kept 0.40.
- **The search gave the ball away.** Hard filters removed every candidate under pressure, and the fallback cleared: 200 of 270 clearances came from the fallback, 165 of them in midfield or attack. Clearances ended 4.1 of ~12 possessions per match.
- **Defence was ball-centric.** Every task sat relative to the ball, so all four players were drawn to the ball's wing. `full` switched to an unmarked central or far-side runner, who dribbled 30 m at goal with our players chasing from behind (closing at only 0.25 m/cycle). At the shot, 0 of our players were goal-side in 21/52 goals (v1).
- **Fatigue:** our field players average about 4800 stamina against `full`'s 6500, with individual players below the 2400 permanent-recovery-decay threshold in the first half.

### Experiments vs full (24 matches each unless noted; SE ≈ 0.2–0.3; unpaired)

| version | change | GD ± SE | GF / GA | verdict |
|---|---|---|---|---|
| v1 | clean port (N=30) | −4.30 ± 0.19 | 0.13 / 4.43 | baseline |
| v2 | goal-anchored press/cover/marks | −4.21 ± 0.26 | 0.25 / 4.46 | neutral |
| v2 cap | + line ≤ −5 | −4.29 ± 0.20 | | neutral |
| v2 mid | + no press above halfway | −4.62 ± 0.20 | | worse |
| v3 | possession value model (alone) | −4.46 ± 0.10 | 0.04 / 4.50 | neutral |
| v3 | + calibrated dribble P | −3.96 ± 0.22 | 0.12 / 4.08 | better |
| v3 terr | same P, territory value | −3.92 ± 0.19 | 0.42 / 4.33 | ≈ |
| v4 | goal-side man-marking | −3.62 ± 0.29 | 0.12 / 3.75 | better |
| v5 | stamina governor | −3.58 ± 0.22 | 0.04 / 3.62 | ≈ (kept: no cost) |
| v6 | soft search (no hard filters, no give-away fallback) | −3.42 ± 0.29 | 0.21 / 3.62 | ≈/better |
| v7 | P tables calibrated from v6 logs | −3.38 ± 0.20 | 0.12 / 3.50 | ≈ (0 back-passes) |
| v7 sweep | always a sweeper in the shooting zone | −3.38 ± 0.27 | | neutral |
| v7 deep | marker 3.5 m / 30 % goal-side | −2.92 ± 0.21 | 0.04 / 2.96 | **better** |
| v7 deep+lead6 | | −2.67 ± 0.23 | | (lead is noise: inertia projection) |
| v7 deep2 (5 m / 45 %) | | −3.42 ± 0.29 | | |
| v7 deep2+lead6 | | −2.46 ± 0.31 | 0.21 / 2.67 | first win: W/D/L 1/2/21 |
| v7 deep+run-lead3 / 6 | constant-velocity anticipation | −2.67 ± 0.27 / −3.04 ± 0.25 | | ≈ |
| v7 deep2+run-lead3 / deep2 | | −3.12 ± 0.25 / −3.12 ± 0.20 | | ≈ |
| pooled 3.5 m/30 % family (96) | | ≈ −2.83 | | chosen |
| **v8** | v7 + MAN_D 3.5, MAN_FRAC 0.30 | −2.54 ± 0.27 | 0.12 / 2.67 | (3 back-passes, from a hold in our box) |
| **v8** | + no hold in our penalty area | −2.83 ± 0.20 | 0.17 / 3.00 | kept (rule safety, 0 bp) |
| v8 hold6 | hold in our third only if nobody within 6 m | −3.17 ± 0.16 | | worse |
| v8 tk | tackle thresholds 0.85 / 0.92 | −2.88 ± 0.16 | | neutral |
| v9 | open-space support positioning | −2.54 ± 0.29 | 0.00 / 2.54 | **rejected: vs starter +0.75 (v8 +2.75)** |
| v9 run | support + keep the forward run | −2.96 ± 0.24 | 0.04 / 3.00 | rejected (starter +2.58) |

### Final v8 evaluation and the attack problem (2026-10-23)

| tag | opponent | N | W/D/L | GD ± SE | note |
|---|---|---|---|---|---|
| fin_v8 | full | 40 | 0/0/40 | −2.90 ± 0.20 | 4 cut-offs: machine suspended 08:49–10:02 (decision wall 6.7 s, CPU ms); not the agent |
| fin_v8 | starter | 20 | 19/1/0 | +2.50 ± 0.29 | |
| fin_v8 | :Agent2 | 20 | 10/10/0 | **+1.25 ± 0.33** | regression from v1 +4.50 |

- **Diagnosis:** the possession value gives no reward for progress, and the P tables were calibrated on `full` only. Against a static defence a dribble in their third always works, but the table says 0.42, so we hold instead of attacking. Separately, offsides ran at 2.8/match vs Agent2 (v8 territory): every touch, dribble kicks included, marks team-mates beyond the line, and we never tracked marks.

| variant (24 vs full / 12 vs others) | full | starter | Agent2 |
|---|---|---|---|
| v8 + territory value | −3.04 ± 0.29 | +2.67 ± 0.43 | +3.17 ± 0.64 (offside 2.83/m) |
| v8 + hybrid value | – | – | +1.50 ± 0.31 |
| v10 = v8 + territory + offside marks + online calibration (buggy outcome rule) | −3.54 ± 0.25 | +3.80 ± 0.22 (N=20) | +8.10 ± 0.27 (N=20) |
| v10 buggy, no online cal | −3.25 ± 0.23 | | |
| v10 buggy, no marks | −2.79 ± 0.23 | | |
| **v10 fixed (A): marks + retreat** | **−2.71 ± 0.29** | | **+8.58 ± 0.31** (offside 0.25/m) |
| v10 fixed, marks without retreat | −3.29 ± 0.29 | | +4.00 ± 0.43 |
| v10 fixed, no marks | −2.58 ± 0.31 | | +1.75 ± 0.41 (offside 2.0/m) |

- **Online-calibration bug:** a decision replaced by the next one while still kickable was counted as kept one cycle later, so the midfield dribble posterior rose to 0.8–0.9 while the truth was 0.65. Fixed to the offline rule: lost if an opponent controls the ball first; kept if a team-mate does, or the same player still has it 4 cycles later.
- **Offside marks are what fix the attack against a static line**, and they cost nothing measurable against `full` once calibration is fixed.

### v10 final evaluation → promoted to `src/student/agent.py` (2026-10-23)

| tag | opponent | N | W/D/L | GF/GA | GD ± SE (sd) | budget max | invalid / cuts | offside/m | bp |
|---|---|---|---|---|---|---|---|---|---|
| fin_v10 | full | 40 | 1/1/38 | 0.28/3.15 | **−2.88 ± 0.23** (1.44) | 5.9% | 0 / 0 | 0.05 | 1 |
| fin_v10 | starter (TA Agent1) | 20 | 20/0/0 | 3.95/0.00 | **+3.95 ± 0.28** (1.23) | 8.5% | 0 / 0 | 0.20 | 0 |
| fin_v10 | :Agent2 (TA static) | 20 | 20/0/0 | 8.70/0.00 | **+8.70 ± 0.29** (1.30) | 7.3% | 0 / 0 | 0.15 | 0 |

- **v10 − v1:** full **+1.42 ± 0.30**, starter **+1.45 ± 0.41**, Agent2 **+4.20 ± 0.47**. All exceed 2·SE.
- **v10 − v0a (Atul):** full +2.69, starter +2.75, Agent2 +6.90.
- bench: 0 failures / 6000 decisions; on-ball p99 12 ms, off-ball p99 2 ms. `--policy raise` match clean. doctor all good.

## Tuning round 1 on v10 (2026-10-24, 24 vs full each; base fin_v10 −2.88 ± 0.23, N=40)

| change | GD ± SE | GF/GA | verdict |
|---|---|---|---|
| PRESS_D 2.5 (jockey further back) | −2.58 ± 0.24 | 0.08 / 2.67 | promising |
| PRESS_D 0.6 (tighter) | −3.62 ± 0.24 | 0.21 / 3.83 | **worse** |
| OUTLET_X −20 (runner kept up more often) | −3.67 ± 0.28 | 0.33 / 4.00 | **worse** |
| OUTLET_X 60 (never an outlet) | −2.75 ± 0.31 | | ≈ |
| TACKLE_NEED 0.6 | −2.79 ± 0.17 | | ≈ |
| CHASE_THEIR_BALL (chase a held ball in our half) | −2.50 ± 0.29 | 0.33 / 2.83 | promising |

Jockey distance trend: 0.6 m → −3.62, 1.2 m → −2.88, 2.5 m → −2.58. Stepping in close lets HELIOS dribble past; staying back keeps the defender goal-side.

## Tuning round 2–3 (2026-10-24, 24 vs full each)

| change | GD ± SE | verdict |
|---|---|---|
| PRESS_D 4.0 | −2.96 ± 0.27 | ≈ |
| PRESS_D 2.5 + CHASE_THEIR_BALL | −2.88 ± 0.30 | ≈ |
| PRESS_D 4.0 + CHASE_THEIR_BALL | −2.54 ± 0.25 | ≈ |
| ASSIGN_HYST 3 (credit for keeping last task) | −3.42 ± 0.28 | worse |
| ASSIGN_HYST 8 | −3.96 ± 0.25 | **worse** (Δ −1.08 ± 0.34) |

- **Role churn** (`dev/churn.py`, task switches per 100 defending decisions): v10 10.3, h3 8.4, h8 7.3. Hysteresis stabilises roles but loses goals: quick hand-overs between markers (zonal-style) beat following a man.
- **Single-parameter tuning is at the noise floor.** Everything in rounds 1–3 except the clear losers is within ±0.35 of v10; confirming a 0.3 effect needs ~100 matches per arm. v10 stays.

## E12: candidate granularity (2026-10-24, v11 knobs; defaults = v10)

| arm | vs full (24) | GF/GA | vs starter (12) | CPU p99 | max budget |
|---|---|---|---|---|---|
| coarse: LEAD_N 2, RING_N 4 | −2.88 ± 0.21 | 0.12 / 3.00 | +3.67 ± 0.31 | 16 ms | 5.4% |
| default: LEAD_N 4, RING_N 8 | −2.75 ± 0.30 | 0.08 / 2.83 | +3.67 ± 0.33 | 22 ms | 7.3% |
| fine: LEAD_N 8, RING_N 16, ring always | −2.96 ± 0.27 | 0.46 / 3.42 | +3.50 ± 0.36 | 30 ms | 18.5% |

Granularity does not move GD. Finer sampling finds more passes (more GF vs full) but loses more of them (more GA); the limit is the accuracy of P, not the density of targets. In `report.txt` §7.

## Round 4: second chaser on contested loose balls (2026-10-24)

| tag | N | GD ± SE | note |
|---|---|---|---|
| r4_sc_full (first 24) | 24 | −2.46 ± 0.30 | looked +0.42 |
| r4_sc_full (all) | 60 | **−2.95 ± 0.16** | Δ vs v10 −0.08 ± 0.28: **no effect** |
| r4_sc_agent2 | 12 | +7.92 ± 0.50 | (v10 +8.70) |

**Winner's curse:** with many variants at N=24, some show +0.4 by chance. Rule from now on: a candidate needs a large effect at N=24 *and* has to survive a confirmation run of ≥ 36 more matches.

## Round 5: double-team the holder (2026-10-24)

| change | N | GD ± SE | verdict |
|---|---|---|---|
| DOUBLE_TEAM, holder x < −10 (cover 5 m behind the jockey) | 24 | −3.08 ± 0.18 | ≈/worse |
| DOUBLE_TEAM, holder x < +10 | 24 | −3.08 ± 0.22 | ≈/worse |

**Status after rounds 1–5:** no parameter or role variant beats v10 beyond noise. v10 stays live.

## Round 6: lane marking (2026-10-24)

| change | N | GD ± SE | verdict |
|---|---|---|---|
| LANE_W 0.35 (mark point pulled toward holder→man lane) | 24 | −3.04 ± 0.24 | ≈/worse |
| LANE_W 0.60 | 24 | −3.25 ± 0.28 | worse |

Leaving the goal-side position to cut lanes is punished. Goal-side depth is what works (v7→v8).

## Attack investigation (2026-10-24): v12 / v13

### Diagnosis (`dev/attack.py`, `dev/shotprobe.py`, `dev/shotcal.py`, `dev/attseq.py`; v10 vs full, 12 matches)

| metric | us | full |
|---|---|---|
| possession (cycles/match) | 427 | 684 |
| on-target shots / match | **0.33** | **2.92** (86 % scored) |
| possessions reaching the attacking third / match | 3.8 | 8.4 |
| carries > 10 m / match | 0.9 | 2.0 |

- **Open field in their third: we dribbled 42 %, held 40 %, shot 1 %.**
- **Bug 1, the offside clamp on our own carry:** `_dribbles` and `_push` clamped the target to `offside_line_x − 1` (that line includes the ball's own x). A carrier level with the last defender therefore had no forward option. The carrier cannot be offside → removed (`SELF_OFFSIDE_CAP=False`). After the fix, open-field decisions in their third were 87 % dribble.
- **Bug 2, value above a goal:** V_have(x = 45) = 0.04 + 0.58 + 0.08 + 0.45 = **1.14 > 1**, so holding the ball beat any shot. Now V_have = max(territory capped at 0.45, 0.9 × xG(p)), with xG from our own shot physics vs the keeper.
- **Bug 3, one-touch shots only:** shot candidates used only this touch's speed (`calc_max_velocity`). Added 2–3 touch power shots at 2.7 m/cycle, allowed only if nobody can challenge first, with the keeper given the extra cycles; the player commits across touches.
- **Shot-model calibration** on 220 real on-target shots, both teams (both keepers run the HELIOS goalie): by our keeper margin, < 0 → 0 % scored, 0 → 9 %, 1 → 91 %, 2 → 100 %, 3+ → 94 %; "blocked" by a field player still scored 47 %; 20 m+ on target scored 31 %. The old table (0.35/0.55/0.68/0.78) was far too pessimistic. Refit: (0.10, 0.85, 0.93, 0.93); blocked × 0.45; distance discount beyond 18 m. After the refit: predicted 0.77 vs actual 0.84; the 0.8 bin scored 88 %, the 0.9 bin 98 %.
- **How full scores:** median 68 cycles from winning the ball, median 2 passes (16.6 m long), ~24 m carried, shot from x ≈ 40 (12 m), |y| ≈ 8.
- **How full defends:** with our ball in their half, **their deepest outfield player is only +2.8 m beyond the ball** (median +1.9); the keeper is at x 49.6; the penalty spot is 13.6 m from the nearest defender. A high press with **~30 m of empty space behind it**.
- **No classic counter:** when we win the ball in our third, 3–4 of their outfield players are already goal-side of it (95/101).

### Experiments

| version | N full / st / A2 | GD vs full | GF/GA vs full | starter | Agent2 |
|---|---|---|---|---|---|
| v10 (live) | 40/20/20 | −2.88 ± 0.23 | 0.28 / 3.15 | +3.95 | +8.70 |
| v12a: offside-clamp fix, value cap, power shots, drives, longer leads | 24/12/12 | −3.08 ± 0.29 | 0.21 / 3.29 | +4.00 | +9.33 |
| v12b: + xG position value | 24/12/12 | −2.71 ± 0.30 | 0.25 / 2.96 | +3.58 | +8.83 |
| v12c: + calibrated shot table | 24/12/12 | −3.17 ± 0.20 | 0.12 / 3.29 | +4.50 | +8.92 |
| **v12d: + balls in behind (full-path race)** | **60/20/20** | **−2.88 ± 0.19** | **0.37 / 3.25** (W/D/L 0/4/56) | **+3.80 ± 0.32** | **+9.55 ± 0.15** |
| v12d wider search (3×3×5 aims) | 24 | −2.88 ± 0.28 | 0.17 / 3.04 | | (36 % budget) rejected |
| v12d + rest defender follows their deepest man | 24 | −2.92 ± 0.34 | 0.50 / 3.42 | | ≈ |

- **Balls in behind (v12d, 24 matches):** 78 played, 44 won by our runner (received at x ≈ 14), 22 by them, 1 keeper; **6 led to a goal within 60 cycles (6 of our 11 goals)**.
- v12d − v10: full −0.01 ± 0.29 (GF +0.09, GA +0.10); starter −0.15 ± 0.42; **Agent2 +0.85 ± 0.33 (ADOPT)**.
- Back-passes in v12d: 4 in 60 matches (a clearance inside our box caught by our keeper; tackles at x ≈ −38). v13 adds a safe clearance: wide and upfield, one touch, inside our box.

### v13 / v14 and promotion (2026-10-24)

| version | N full / st / A2 | GD vs full | GF/GA | starter | Agent2 | verdict |
|---|---|---|---|---|---|---|
| v13 = v12 + safe in-box clearance + self-pass (full-path race) | 24/12/12 | −3.00 ± 0.23 | 0.25 / 3.25 | +4.50 ± 0.38 | +8.83 ± 0.27 | ≈ (bp still 2) |
| v14 = v13 − self-pass + two strikers | 24/12/12 | −3.08 ± 0.32 | 0.38 / 3.46 | +4.17 ± 0.34 | +9.67 ± 0.19 | ≈ (GA up) |

**v12 attack metrics vs full** (`dev/attack.py`, first 25 kept): on-target shots 0.33 → **0.48**/match (67 % scored); possessions reaching their third 3.8 → **5.3**; open field in their third: dribble 72 %, pass 17 %, hold 7 % (was hold 40 %).

**Promoted v12 to `src/student/agent.py`** (Agent2 kept). Checks: 6000-decision fuzz, 0 failures; `make_submission.py` all ok (report 94 lines); doctor all good; `--policy raise` match clean; Agent2 check 7–0.

## Plan-2 combo round (2026-10-25): p3d, v15 switches → v16 promoted

Source: `plan2.md` (fresh football-first strategy) and its throwaway prototype. All runs: `dev/batch.py`, `-j 12`, stagger 4 s, `--no-trace`.

### The plan-2 prototype alone (`dev/snapshots/p3d/agent.py:Plan3D`)

| tag | opponent | N | GD ± SE | GF / GA | note |
|---|---|---|---|---|---|
| p3d_full | full | 36 | −3.25 ± 0.25 | 0.08 / 3.33 | fouls/m 0.67 (tackles through the holder) |
| p3d_starter | starter | 12 | +3.92 ± 0.40 | | |
| p3d_agent2 | :Agent2 | 12 | +7.42 ± 0.31 | | offside/m 1.67 (no offside marks) |

Worse than v12 vs full and Agent2. The 12-match −2.33 measured in the scratchpad was the winner's curse.

### v15 = v12 + plan-2 switches (all off = v12), screened vs full (N = 24 each)

| tag | change | GD ± SE | GF / GA | Δ vs a4_v12tb (N=60) |
|---|---|---|---|---|
| s15_base_full | none (fresh control) | −2.83 ± 0.20 | 0.21 / 3.04 | +0.05 |
| s15_cbg_full | CUTBACK_GUARD: task on (−38, ±6) while their holder is wide in our third (median spot where full's cut-back receivers took the ball vs v12, 40 wide final passes) | −2.79 ± 0.32 | 0.50 / 3.29 | +0.09 ± 0.37 |
| s15_lead_full | PRESS_LEAD 2: presser aims at the ball 2 cycles ahead | −2.83 ± 0.30 | 0.33 / 3.17 | +0.05 ± 0.35 |
| s15_p3d_full | DEF_P3D: the prototype's zonal defence inside v12 | −2.83 ± 0.32 | 0.46 / 3.29 | +0.05 ± 0.37 |
| s15_stam_full | STAMINA_HARD with dribbles blocked below 2800 | −2.88 ± 0.35 (N=24) → −2.85 ± 0.20 (N=60) | 0.38 / 3.23 | +0.03 ± 0.27 |
| s15_stam_agent2 | same | +9.05 ± 0.22 (N=20) | | **−0.50 ± 0.27** vs Agent2 |
| s15_stamnd_full | STAMINA_HARD, dribbles allowed (HARD_DRIB 0) | −2.46 ± 0.30 (N=24) → **−2.72 ± 0.18 (N=60)** | 0.40 / 3.12 | **+0.17 ± 0.26** |
| s15_stamnd_starter | same | +3.95 ± 0.35 (N=20) | | +0.15 ± 0.48 |
| s15_stamnd_agent2 | same | +9.45 ± 0.15 (N=20) | | −0.10 ± 0.22 |

- **Burn-out (final-frame `(s …)` recovery < 1):**
  - v12 (a4_v12tb_full, 24 kept logs): 12/96 player-matches; worst recovery 0.888, effort 0.72. 22/96 dipped below 2400.
  - STAMINA_HARD (both forms): 0/96 and 0/240.
  - The deep dips came from `Action.intercept` (always dashes 100) and critical runs allowed down to 0.6 × RESERVE = 1620, not from dribbles.
- **The defensive ideas are neutral inside v12's deep goal-side man-marking.** Swapping in the whole prototype defence plays exactly like v12, so the prototype's deficit is its attack.
- **The near-post byline finish needs no change:** `src/student/agent.py`'s `_goal_p` already gives 0.93 near / 0.03 far when the keeper is central or far side, and ≈ 0.03 when he stands on the near post (checked on the drill frames).
- **Back-passes:** 2 in 60 (v12: 4 in 60).

**Promoted v16** = v12 + STAMINA_HARD (HARD_FLOOR 2600, HARD_DRIB 0):
- not worse than v12 on any bot, with a measured defect removed (v5 precedent: no-cost safety fixes are kept);
- the GD gain vs full (+0.17 ± 0.26) is **not** significant.

Checks: bench 9000 decisions 0 failures; `--policy raise` matches clean (full 1–3, Agent2 10–0, ≤ 5% budget); `make_submission.py` all ok (report 101 lines).

## Box-defence / own-third / tactical-foul round (2026-10-25): v17 switches → v18 promoted

**Diagnosis** (12 traced v16 matches; 39 goals against; `dev/RESULTS` tags `diag16_full`; scripts in the session scratchpad):
- **Receivers:** 26 of 34 final-pass receivers had a man-marker, but only 2 were within 2 m (15 at 4 m+). Many goals were first-time finishes.
- **Contested balls:** in 5 goals our players were in attack roles at the cut-back (contested ball in our corner or box, or the keeper kickable).
- **Where it started (72 matches, 226 goals against):** 103 followed our own last touch in our third (kick 50, tackle 31, keeper 22). In the traced cases the framework `clear` and our tackles sent the ball inward, and passes from our corner crossed our box.

**Screen vs full (N = 24; base v16 = s15_stamnd_full, −2.72 ± 0.18 at N=60):**

| switch | GD | Δ | confirm (N = 60) |
|---|---|---|---|
| SAFE_CLEAR (own wide/long clearance by race) | −2.58 ± 0.23 | +0.13 | — |
| TACKLE_OUT (tackle toward the near touchline in our half) | −2.46 ± 0.23 | +0.26 | −2.78 ± 0.16 (−0.07) |
| NO_INWARD_OWN (no inward passes in our third unless margin ≥ 4) | −3.25 ± 0.25 | −0.53 | — |
| MODE_SAFE (contested ball in our third keeps defend mode) | −3.12 ± 0.26 | −0.41 | — |
| BOX_TIGHT (markers 1.5 m within 22 m of goal) | −2.42 ± 0.33 | +0.30 | −2.73 ± 0.17 (−0.02) |
| PUSH_RUN (knock-and-run; the old push could never exceed ~5 m) | −3.00 ± 0.21 | −0.28 | — |
| CB_SCREEN (task 4 m from a byline holder toward the cut-back spot) | −3.04 ± 0.23 | −0.32 | — |
| clear + tackle + tight | −3.29 ± 0.21 | **−0.57 (worse)** | — |
| all five | −3.04 ± 0.27 | −0.32 | — |
| TAC_FOUL, card-free geometry only, our half ≤ 40 m | −2.58 ± 0.28 | +0.13 | (fired ~0.04×/match) |
| TAC_FOUL, card-free geometry, anywhere | −3.21 ± 0.23 | −0.49 | — |
| **TAC_FOUL, card risk accepted (foulc)** | −2.46 ± 0.29 | +0.26 | −2.40 ± 0.17 → **N=100: −2.47 ± 0.13, Δ +0.38 ± 0.19 ADOPT**; fouls 1.16/m, Y 0.79/m, R 0 |
| **TAC_FOUL, card risk, central only, \|y\| < 18 (foulz)** | | | **N=100: −2.47 ± 0.14** (GF 0.41, GA 2.88), Δ +0.38 ± 0.19; fouls 0.36/m, Y 0.18/m, R 0; starter +4.35 ± 0.30, Agent2 +8.85 ± 0.26 (no fouls possible vs a static team: noise) |

- **Winner's curse again:** every +0.3 at N = 24 except the foul vanished at N = 60.
- **Called fouls (foulc, 24 kept matches):** 21 called. Wide ones (|y| ≥ 20) were followed by a goal within 150 cycles more often (6/15 vs 3/11 central), hence the central-only version.
- **Baseline re-measured:** v16 at N = 100 is −2.85 ± 0.13.

**Promoted v18** = v16 + TAC_FOUL (TF_NO_CARD_GEOM False, TF_MAX_Y 18):
- foul=True only on a holder in our half, within 40 m of our goal, |y| < 18, outside our penalty area, and only by a player without a card (so never a second yellow);
- `dev/make_submission.py` now reports foul=True instead of failing it.

Checks: bench 9000 decisions 0 failures; `--policy raise` clean (full 1–5, Agent2 10–0); make_submission all ok (report 108 lines).

## Tuning round on v18, breakaway diagnosis, v20 attack switches → v21 promoted (2026-10-25/26)

All runs `dev/batch.py`, `-j 12`, `--no-trace` unless noted. Tools: `dev/tune.sh` (one-knob screen), `dev/qrun.sh` (file-driven queue), `dev/rank.py` (arms vs a pooled control), `dev/behind.py` (ball-in-behind / final-third replays).
**Machine note:** at ~19:00 the laptop ran on battery (power-saver, 900 MHz): matches stopped kicking off (NO_SHOW_DATA) and the 3 arms run then were discarded and re-run on AC. Throughput on AC with v18-class agents: ~5.5 matches/min (not 9).

### v18 control, pooled

| tag | N | GD ± SE | GF / GA |
|---|---|---|---|
| s17_foulz_full (promotion run) | 100 | −2.47 ± 0.14 | 0.41 / 2.88 |
| t18_ctlA / ctlB | 36 / 36 | −2.81 ± 0.20 / −2.81 ± 0.22 | 0.33 / 3.14, 0.39 / 3.19 |
| t18_ctlD1..4 (alternated with kdts0 confirm) | 64 | −2.77 ± 0.17 | 0.45 / 3.22 |
| **v18ctlall_full** | **236** | **−2.65 ± 0.09** | 0.41 / 3.06 |

### One-knob screen on v18 (N = 36 each, Δ vs the N=236 control)

| knob | Δ ± SE | | knob | Δ ± SE |
|---|---|---|---|---|
| TF_MAX_Y 24 | +0.18 ± 0.27 | | MAN_D 2.5 | −0.13 ± 0.24 |
| TF_NEED 0.45 | +0.15 ± 0.23 | | TF_GOAL_D 60 + TF_X_MAX +10 | −0.15 ± 0.20 (fouls 0.94/m) |
| TF_NEED 0.65 | −0.01 ± 0.21 | | TF_MAX_Y 12 | −0.21 ± 0.20 |
| TF_GOAL_D 50 | −0.07 ± 0.23 | | TF_GOAL_D 30 | −0.21 ± 0.21 |
| PRESS_D 2.5 | −0.13 ± 0.24 | | V_LOSE_BASE −0.15 | −0.26 ± 0.22 |
| PRESS_D 4.0 | −0.35 ± 0.23 | | CHASE_THEIR_BALL | **−0.49 ± 0.24** |
| TF_X_MAX −10 | **−0.51 ± 0.24** | | | |

Nothing beats the tuned values. `V_HAVE_CAP` is dead code under `XG_VALUE` (the function returns before it), so T_CAP / XG_GAMMA are screened instead. The remaining knobs (marking fraction, sweep depth, tackle need, risk, value cap, shots, balls in behind, commitment, dribble table, stamina) were re-based on v21 and are queued (`t20_*`).

### Breakaway diagnosis (`dev/behind.py`, 36 traced v12/v16 matches vs full)

- Balls in behind 2.9/match; our runner wins 58 of 104, at a median x 18.8 (34.5 m from goal), **0 outfielders goal-side**, nearest chaser 5 m behind. **6 shots from 58**; 17 end with full fouling him.
- Frame by frame: `Action.dribble` (kick + 2 dashes) moves the carrier **0.74 m/cycle**; the chaser sprints 1.0 and kicks the ball away around x 25 (median furthest x 25.1).
- A knock-on replayed offline on those frames has a race margin of only −2..+2 cycles in most cases (P 0.25–0.62), while the dribble gets the flat zone P (0.42–0.74) that ignores the chaser: the two are scored inconsistently.
- The attack "run" role on a break targets ball.x + 8 (704 of ~1100 cycles): an offside spot.

### v20 switches (N = 36 vs full unless noted; Δ vs pooled control)

| arm | GD ± SE | GF / GA | Δ |
|---|---|---|---|
| KNOCK (one-touch knock-on, full-path race; not below HARD_FLOOR+300 stamina) | −2.92 ± 0.20 | 0.50 / 3.42 | −0.31 |
| DTS in their half (v19 exposed-dribble ×0.55, DTS_X 0) | −2.53 ± 0.22 | 0.39 / 2.92 | +0.08 |
| **KNOCK + DTS (kdts0)** | −1.94 ± 0.24 → **N=100: −2.19 ± 0.15** | 0.69 / 2.88 | **+0.46 ± 0.17** |
| KNOCK + DTS, KNOCK_OPP_BUF 1.1 | −2.17 ± 0.24 | 0.78 / 2.94 | +0.44 |
| RUN_ONSIDE (trail the ball on a break) | −3.08 ± 0.19 | 0.28 / 3.36 | **−0.47** |
| KNOCK + DTS + RUN_ONSIDE | −2.75 ± 0.18 | 0.47 / 3.22 | −0.14 |
| kdts0, DRIB_EXPOSED_F 0.40 | −2.28 ± 0.19 | 0.75 / 3.03 | |
| kdts0 vs starter | N=40: +3.85 ± 0.17 | | **−0.57 ± 0.26 vs v18 (+4.42 ± 0.20, N=40 alternated): FAIL** |
| kdts0, DTS final third only, vs starter | N=20: +4.00 ± 0.35 | | |

- The fixed ×0.55 exposure penalty cannot be undone by online calibration, so vs the starter (which rarely wins those balls) we under-dribbled. **DTS_LEARN**: exposed dribbles keep their own online Beta posterior per zone (prior = zone table × 0.55; their outcomes no longer feed the plain-dribble posterior).
- 12 traced kdts0 matches: knocks ~2/match; final-third possessions 5.4 → 6.8/match, goals 0.33 → 0.67/match; breakaway conversion not visibly changed (small sample). The gain is in progression through their half, not only on breaks.

### kdl = KNOCK + DTS (DTS_X 0) + DTS_LEARN → **v21**

| opponent | N | GD ± SE | W/D/L | Δ vs v18 |
|---|---|---|---|---|
| full | 100 | **−2.16 ± 0.14** (GF 0.68, GA 2.84) | 1/11/88 | **+0.49 ± 0.16** (pooled 236); +0.61 ± 0.22 (concurrent ctlD) — ADOPT |
| starter | 40 | +4.03 ± 0.25 | 40/0/0 | −0.40 ± 0.32 (not worse) |
| :Agent2 | 20 | +9.20 ± 0.27 | 20/0/0 | +0.35 ± 0.38 |
| zoo v10 / v8 / v1 / p3d | 16 each | +0.62 / +0.25 / +1.06 / +0.75 | 35/22/7 pooled | pooled −0.16 ± 0.23 (v18 zoo +0.83, N=48); v8 alone −0.58 ± 0.31 |
| zoo v0a | 12 | +4.17 ± 0.41 | 12/0/0 | +0.09 |

Fouls 0.36/m and yellows 0.17/m vs full (v18 0.36 / 0.18); zoo yellows 0.11/m (v18 0.04). Budget ≤ 15%, p99 30 ms, 0 invalid, 0 cut-offs.
Checks: bench 1500 decisions 0 failures; `--policy raise` clean (full 2–0 FULL, Agent2 6–0); `make_submission.py` all ok (report 110 lines).

## Champion-idea round on v21 (2026-10-26 night): v22 switches

Ideas from published team description papers (HELIOS2023, CYRUS 2021/2022: [arXiv 2205.10953](https://arxiv.org/pdf/2205.10953), [arXiv 2401.03406](https://arxiv.org/pdf/2401.03406)); every line our own (the assignment forbids looking at others' code). All N = 36 vs full; control = fresh v21 (`b22_ctl_full`, −2.46) pooled with `a20_kdlall_full` (N=136, −2.24 ± 0.12).

| switch | idea (source) | GD | GF / GA | Δ |
|---|---|---|---|---|
| KNOCK 12 directions, from anywhere (`mad360`) | agent2d basic dribble: kick + dashes in 30° steps (CYRUS 2021) | −2.08 ± 0.27 | 0.64 / 2.72 | +0.16 ± 0.30 |
| KNOCK forward half (`mad180`) | same, ±90° | −2.50 ± 0.23 | 0.67 / 3.17 | −0.26 |
| CHAIN2 | 2-ply action chain, static opponents after ply 1, margin cut 0.34/cycle (HELIOS chain action) | −2.42 ± 0.22 | 0.61 / 3.03 | −0.17 |
| UNMARK (link) | support picks the ring spot (4/8 m × 8) a pass reaches first (CYRUS unmarking) | −2.56 ± 0.23 | 0.72 / 3.28 | −0.31 |
| UNMARK + runner | same for the runner | −2.86 ± 0.22 | 0.33 / 3.19 | **−0.62** |
| PRED_MARK 1.2 m / 0.8 m | tight mark on their most dangerous pass target (CYRUS opponent pass prediction) | −2.50 / −2.58 | | −0.26 / −0.34 |
| REST2 | second rest defender in their half (16 of 40 goals: nobody goal-side) | −2.78 ± 0.22 | 0.44 / 3.22 | **−0.54** |
| DEF_FORM + presser (`formp`) | full's defensive shape learned from 86k frames of 216 replays (`dev/formation.py`) | −3.39 ± 0.26 | 0.72 / **4.11** | **−1.15** |
| DEF_FORM (`form`) | the learned shape alone | −3.94 ± 0.26 | 0.83 / **4.78** | **−1.70** |

- Standing where full stands without full's behaviours leaves men free: our goal-side man-marking is a strong design on its own. Positional imitation is not the gap.
- Pass P is roughly calibrated on 12 traced kdts0 matches (predicted 0.6–0.7 → kept 0.72; 0.9 → 0.80); own-third passes keep only 13/34. Dribble P: AUC 0.69–0.71, kept 82%; dribbles predicted 0.3–0.5 are kept 0.63–0.69 (under-predicted).
- How full takes the ball off our carrier (40 matches, 374 steals within 8 cycles of our touch): 216 tackles, 149 kicks; 6 cycles before, the winner was **ahead of the ball along its path in 58%** of cases, median 5.3 m away. → BLOCK (presser on the carrier's path) is being tested.

### More v22 switches and data findings (2026-10-26, 02:00–03:30)

| switch | idea | GD (N=36) | GF / GA | Δ vs pooled v21 |
|---|---|---|---|---|
| BLOCK 3 m / 4 m / 5 m (vel w 0.8) | presser on the carrier's path (how full steals: winner ahead on the path, median 5.3 m) | −2.14 / −2.61 / −2.50 | 0.86/3.00, 0.44/3.06, 0.50/3.00 | +0.10 / −0.37 / −0.26 |
| CPRESS (30 cycles, x > 0) | second presser right after losing it upfield | −2.61 | 0.36 / 2.97 | −0.37 |
| BACK_LINE_X 60 | backward passes everywhere | −2.42 | 0.64 / 3.06 | −0.17 |
| VALUE hybrid | | −2.14 | 0.75 / 2.89 | +0.10 |
| ATT_FORM | full's attacking shape (147k frames) for support players | −2.47 | **0.08 / 2.56** | −0.23 (lowest GA of all, no goals) |
| ATT_FORM_RUN | same, keeping our runner | −2.75 | 0.28 / 3.03 | −0.51 |
| OUTLET_X 0 / −20 | keep a runner up while defending | −2.64 / −3.00 | 0.83/3.47, 0.75/3.75 | −0.40 / −0.76 |
| VLEARN (+ half loss / + offset 0.2) | V_have, V_lose learned from 364 replays by x and goal-side counts | −2.53 / −2.28 / −2.75 | | −0.29 / −0.04 / −0.51 |
| URGENT_D 25 / 35 | goal-side markers far from the ball jog | −2.25 / −2.53 | | −0.01 / −0.29 |
| FULL_ABOVE 3000, RESERVE 2500 | less stamina throttling | −2.64 | | −0.40 |
| mad360 + BLOCK 3 + hybrid | the three small positives together | −2.22 | 0.58 / 2.81 | +0.02 |

Learned value tables (`dev/vtable.py`, 364 replays, 120-cycle horizon): losing the ball in their half is followed by their goal 8–25% of the time (model: 5%), 0.25 with only one of ours goal-side vs ~0.1 with two or more; having the ball in midfield is worth ≈ 0. Using them directly did not help.

Restarts (72 matches, v16/v21): **our keeper's free kick after a catch (0.74/match) is followed by their goal within 200 cycles 66% of the time** (35 goals; full wins the 2nd touch 21/51); our kick-ins in midfield/own half 32–40%; our free kicks in their third convert 11% for us, kick-ins in their third 19%. Restart positioning and the kick are automatic (helios set play + goalie), so only the first PlayOn decisions are ours.

Goals by time: GA 0.29–0.31 in the first 250 cycles of each half vs 0.48–0.65 later; our mean stamina 6700 → 5000 while full stays ~6700.

**12-direction knock-on confirmation:** `b22_mad360call_full` (64, alternated with `b22_ctlcall_full` v21 64): −2.17 ± 0.20 vs −2.28 ± 0.22, Δ +0.11 ± 0.30; pooled with the first 36, N=100 at about −2.14 vs v21 pooled −2.28 ± 0.10 (N=236): Δ ≈ +0.14, **not significant**; yellows 0.28/m vs 0.17. Not adopted; v21 stays live.

### Round after reading full's own logic and open-source bases (2026-10-26 day; see docs/REFERENCES.md)

`full` = the course framework's `KickDecisionMaker` (HELIOS chain planner via the proxy) + `MoveDecisionMaker`: tackle at p ≥ 0.8; intercept if self ≤ 3 cycles or fastest and < opp + 3; else block a dribble assumed straight at our goal at 0.7 m/cycle; else formation spot; recovery mode below 4000 stamina.

| switch (N=36 vs full unless noted) | idea / source | GD | Δ vs pooled v21 (−2.28, N=236) |
|---|---|---|---|
| PASS_1T 2.2 m | passes needing >1 touch under pressure | −2.69 | −0.41 |
| SHOTLINE 25 m / 22 m tight / 30 m | markers on the open-post line | −2.58 / −2.47 / −2.44 | −0.30 / −0.19 / −0.16 |
| ATT_FORM below x 0 | full's build-up shape in our half only | −2.36 (GF 0.19, GA 2.56) | −0.08 |
| TRAP (wait 6 / 3) | HELIOS2023 ball-trap point | −2.39 / −2.19 | −0.11 / +0.09; vs v8 −0.15 |
| OTRAP line −34 / −30 / −38 | trap line / step-up (Cyrus2D base) | −2.19 / −2.42 / −2.03 | +0.09 / −0.14 / +0.25 |
| EVADE | avoid full's straight-line block (straight dribbles kept 0.72 vs 0.85 angled with nobody within 5 m) | −2.67 | −0.39 |

v8 screen (N=24, v21 control +0.60 ± 0.13, N=48): XG_GAMMA 0.8 +0.02, T_CAP 0.55 −0.15, SHOT range 36 −0.23, SHOT_FAR 22 −0.27, mad360 −0.31, **VALUE hybrid −0.60 (z −3.5)**.
v21 top-ups: starter +4.05 (N=20; pooled N=60 +4.03), Agent2 +9.20 (N=20; pooled N=40 +9.20), v10 +0.33 (N=12), p3d +0.50 (N=12).
Own-third diagnosis (24 traced matches): 122 own-third gains (5.1/match), 56% lost again in our third, 59% followed by their goal within 250 cycles; single-touch kicks lost 35/42, single tackles 25/31; passes under pressure (<1.5 m) kept 0.44 vs predicted 0.46 (the model is calibrated).

| CONTEST_M 9 / **13** (Cyrus2D-style loose-ball pressing margin; v21 = 5) | | −2.17 / **−1.58 (GF 1.00, GA 2.58)** | +0.11 / **+0.70 ± 0.28 at N=36** |
| TACKLE_NEED_OWN 0.5 / 0.6 | lower tackle threshold in our half | −2.53 / −2.56 | −0.25 / −0.28 |
| EVADE 0.75 | | −2.72 | −0.44; EVADE vs v8 +0.10 |

**CONTEST_M 13 confirmation:** next 64 matches −2.48 ± 0.18 vs concurrent v21 control −2.53 ± 0.15 (Δ +0.05 ± 0.23); pooled N=100 −2.16 ± 0.15 (GF 0.88, GA 3.04) vs v21 pooled N=300 −2.33 ± 0.08: Δ +0.17 ± 0.18, **not significant** (winner's curse: +0.70 at N=36). Starter +4.60 (vs v21 +4.03, N=60), Agent2 +9.45, v8 +0.42 (−0.19). Not adopted.

### Attack round (2026-10-26 afternoon): all-in, shooting, short dribbles, imitation, pass execution

| switch | GD (N) | GF / GA | Δ |
|---|---|---|---|
| ALLIN x>15 / x>0 / x>15+CONTEST_M 13 / + risk+long shots / CONTEST+risk+shots | −2.75 / −2.39 / −2.53 / −2.89 / −2.44 (36 each) | 0.78/3.53, 0.81/3.19, 0.92/3.44, 0.72/3.61, 0.58/3.03 | −0.38 / −0.02 / −0.16 / −0.52 / −0.08 (pooled v21) |
| SHOOT_OPEN 24 m / 20 m (p 0.8 for open-angle pace shots) | −3.25 / −2.75 | 0.22/3.47, 0.47/3.22 | **−0.88** / −0.38; vs v8 −0.48. (The "16/16 from 20–24 m" log stat was a detection bias.) |
| KNOCK 12 dirs + low speeds, buffer 1.4 (`sd`) / buffer 2.0 (`sdb`) / knock-only (`sdonly`) | −2.47 / **−1.58** / −2.44 | 0.61/3.08, 0.86/2.44, 0.56/3.00 | −0.10 / **+0.79 at N=36** / −0.08 |
| `sdb` confirmation (64, alternated with v21 64) | −2.31 vs −2.33 | | **+0.02 ± 0.24**; vs v8 **−0.52**. Not adopted. |
| IMIT ranker alone / blended 0.5 (`dev/imitate.py`: 25k labelled full decisions; ranker top-1 agreement 0.165 vs our Q 0.088) | −3.78 / −2.56 | 0.08/3.86, 0.53/3.08 | **−1.42** / −0.19 |
| STOP_SPEED 1.5 / 2.0 (interleaved control −2.06) | −1.92 / −2.61 | | +0.14 / −0.56 |
| PASS_LATE 5 / 9 (13% of passes never left with 2; interleaved control −1.86) | −2.33 / −2.89 | | −0.47 / **−1.03** (refusing an infeasible pass is protective) |

**Method:** three +0.7–0.8 screens at N=36 vanished on confirmation; separate v21 control batches range −1.86 … −2.53. Only interleaved controls (alternating blocks in the same queue) are trustworthy now.
| DRIB_COMMIT 0.03 / 0.08 (bonus for keeping the dribble direction; interleaved control −2.36) | −1.78 / −2.08 (36) | 0.94/2.72, 0.72/2.81 | +0.58 / +0.28 |
| DRIB_COMMIT 0.03 confirmation: next 60 vs interleaved 60 | −2.05 vs −1.97 | | **−0.08 ± 0.25**; pooled 96 vs 96: +0.17 ± 0.20; 0.05: +0.03; vs v8 −0.06, starter −0.03. Not adopted. |

**Pattern after ~70 arms:** every screen above +0.5 regressed to |Δ| ≤ 0.2 on confirmation. True effects of single changes to v21 are ≲ 0.2 goals/match, below what 100-match arms resolve (SE_Δ ≈ 0.2).

### Atul's HEAD (b0f888b) and XG_SIM vs v21 (2026-10-28, Atul's machine: 8 cores, 5 GB, j=4, no traces)

Atul's commit b0f888b changed `agent.py` (one-touch shot gate `_take_one_touch`, `_shot_fail` loss point, higher `_v_lose` for central/uncovered losses in their half, `SAFE_CLEAR` on, `PRESS_LEAD` 1.0, `_confirm_margin`, runner onside cap, `ADAPT_N` 8) plus the framework goalie restart (not submitted; affects both keepers locally). Frozen as `dev/snapshots/head/agent.py`. v21 re-run alongside as the control, in alternating blocks of 20.

| arm | vs full | GF / GA | vs starter | vs :Agent2 |
|---|---|---|---|---|
| v21 control `ab_v21_full` | −2.20 ± 0.20 (N=60) | 0.72 / 2.92 | (+4.03, N=40 earlier) | (+9.20, N=20 earlier) |
| HEAD `ab_head_*` | −2.43 ± 0.16 (N=53) | **0.34** / 2.77 | +4.45 ± 0.22 | +8.65 ± 0.33 |
| v21 + XG_SIM `ab_xg_*` | −2.33 ± 0.16 (N=60) | 0.48 / 2.82 | +3.70 ± 0.36 | +9.40 ± 0.17 |

- HEAD − v21: −0.23 ± 0.26 (vs pooled v21 N=160: −0.26 ± 0.19). Not adopted. It halves our goals; its 3 single matches at GA 0.33 were luck.
- XG_SIM (`dev/snapshots/v21xg`): `_xg(p)` through `_goal_p` (keeper on the path, blockers), because the flat-speed xG rated the byline beside the post at 0.93 while a shot from the carrier's spot scored 0.04 (byline dribbles that never shoot, replay 2026-10-28_00-05-07 c1393–1424). −0.13 ± 0.25 vs v21, fewer goals. Not adopted.
- 7 HEAD matches INVALID (NO_SHOW_DATA) at 00:39–00:44 while bench.py ran alongside 4 matches on 8 cores: machine overload, not the agent.
- **v21 stays the agent to submit.**

### v23 strategy switches (2026-10-28 04:00–06:10, Atul's machine, j=4, no traces)

`dev/snapshots/v23/agent.py` = v21 + five switches (all off = v21); variants in `dev/variants/v23_*`. N = 36 each vs full, interleaved in blocks of 12 with a fresh v21 control (`s23_ctl_full` −2.11 ± 0.25); pooled v21 = ctl + `ab_v21_full` + `a20_kdlall_full` (N=196, −2.16 ± 0.10).

| switch | idea | GD | GF / GA | Δ vs pooled v21 |
|---|---|---|---|---|
| SUPPORT | link player at the grid spot with an open lane, space, gain and an open next pass (to the runner / a shot) | −2.31 ± 0.25 | 0.50 / 2.81 | −0.14 ± 0.27 |
| SUP_REST | rest defender 14 m behind the ball when it is beyond x 15 (≤ 22, goal-side of their deepest) | −2.61 ± 0.21 | 0.56 / 3.17 | **−0.45 ± 0.23** |
| SHOT_CORNER | one-touch shots where the keeper is latest along the path (corner away from him) | −2.67 ± 0.23 | 0.53 / 3.19 | **−0.50 ± 0.25** |
| LAST_SHOT | pressed (< 3 m) within 20 m of goal, best option a dribble/hold: shoot if P ≥ 0.08 | −2.14 ± 0.25 | 0.58 / 2.72 | +0.02 ± 0.27 |
| DEF_BLOCK | in our third / wide near goal, markers 1.5 m on the man→goal line, shaded 0.2 to the holder | −2.31 ± 0.17 | 0.61 / 2.92 | −0.14 ± 0.20 |
| all five | | −2.44 ± 0.21 | **0.31** / 2.75 | −0.28 ± 0.23 |

None adopted. SUP_REST and SHOT_CORNER look worse (≈ −2 SE); the rest are within noise. Same pattern as UNMARK, LANE_W, PRED_MARK, BOX_TIGHT: off-ball repositioning against full does not pay. v21 stays.

### v24 switches from AttackPlan.pdf (2026-10-28 14:30–19:00, Atul's machine, TA keeper b0f888b, no traces)

`dev/snapshots/v24/agent.py` = v21 + switches (all off = v21); variants `dev/variants/w_*`. Interleaved blocks of 12 vs full with a fresh v21 control (`w24_ctl_full`); j=4 until 17:00, then j=2 (another checkout ran 3–4 matches alongside: load 50–68 on 8 cores, many NO_SHOW_DATA starts, 2 cut-offs from machine stalls at 166/322 ms CPU). Results measured with the old TA keeper (508c1a1) were discarded (`oldgk_w24_*`): the repo keeper is the TA's update.

| arm | idea (AttackPlan section) | N | GD | GF / GA | Δ vs ctl |
|---|---|---|---|---|---|
| v21 control | | 41 | −2.51 ± 0.19 | 0.56 / 3.07 | |
| **COUNTER** | counter mode X1 (§6.2): our ball at x < 10, their last outfielder at x < 12 → balls in behind 12/20/28 m ahead, dy ±8, speeds up to 2.9, + 0.004/m gained | 40 | −2.30 ± 0.21 | **0.78** / 3.08 | **+0.21 ± 0.28** (+0.58 ± 0.37 at N=24) |
| BYPASS | +0.03 per opponent outfielder between ball and end point (§6.1, §7.2) | 27 | −2.33 ± 0.28 | 0.56 / 2.89 | +0.18 ± 0.34 |
| SHOT19 | 19-point goal-mouth scan (§6.4) | 17 | −2.18 ± 0.41 | 0.53 / 2.71 | +0.34 ± 0.46 |
| all five | COUNTER + BYPASS + SHOT19 + RISK + CUTBACK2 | 38 | −2.45 ± 0.25 | 0.66 / 3.11 | +0.06 ± 0.32 |
| RISK | forward passes in their half priced at +1 cycle of margin (Gliders pass risk, §4.3) | 19 | −2.53 ± 0.35 | 0.58 / 3.11 | −0.01 ± 0.39 |
| CUTBACK2 | four cut-back spots from a wider byline zone (§6.3) | 18 | −2.61 ± 0.33 | 0.61 / 3.22 | −0.10 ± 0.39 |

- Not built: keeper restart trap (§11.4; the updated keeper no longer clears to a fixed point), heterogeneous player roles (§2.2; `player_types = 1`). Already in v21 or rejected earlier: shared reach estimator, permutation roles, knock-ons, tackle reach, offside marks, tactical fouls, stamina tiers, depth-2 chains (CHAIN2), Voronoi/unmark support.
- COUNTER costs CPU: budget ≤ 26.6 %, p99 92 ms, max 263 ms vs control 13.5 % / 44 / 119 in the same queue.
- **COUNTER put in `src/student/agent.py` as v25 (`dev/snapshots/v25/agent.py`, v21 + counter code only) at the owner's request.** Not significant (Δ < 2·SE); not yet measured vs starter / Agent2. Same decisions as `w_ctr` on 3000 synthetic worlds; bench 1500: 0 failures.

## Restart round (2026-10-28 evening, Atul's machine, TA keeper b0f888b, j=4, no traces, replays kept)

Owner's brief: `src/student/agent.py` is v21 again; decide v21 vs v23_sc; fix kick-off defence after the opponent kicks off; fix defending their restarts (kick-ins, corners, free kicks) and our own restarts (retention). New tools:
- `dev/arena.py`: interleaved runner, arms in round-robin at the match level (same machine conditions for every arm), `--rcg` keeps each replay as `logs/<stamp>.rcg`.
- `dev/restarts.py`: per restart (kind, taker, spot) what follows: second touch, cycles until the other side controls, and the goal that ends the play sequence (every goal ends exactly one sequence, so each goal belongs to one restart). `--by-arm --brief` gives one line per arm.
- `dev/replay_probe.py`: rebuilds the full-state world of any replay frame for each of our players and runs an agent's real `on_ball`/`off_ball` on it, carrying the agent object frame to frame. Prints each player's role note and queued action. Diagnosis without running matches.

### Diagnosis (v21, replays of `r1_ctl_full` and the owner's 8 matches)

- **Goals against are mostly byline cut-backs.** 91 goals in 33 matches: 45 assisted from x < −36, |y| > 12 (35 after open-play turnovers, 10 after restarts), 17 from other wide passes, 15 central passes, 14 solo; median shot at x −42, |y| 5.6; median possession before the goal 90 cycles.
- **Their kick-off is one fixed routine:** T5 → T4 (short, −y), T4 squares it to T3 at about (0, +13), and T3 dribbles and knocks the ball down the +y touchline to our byline in 60–80 cycles, then cuts back. Our chasers trail behind him (inside and upfield), so no tackle is possible.
- **v21 at their kick-off (replay probe, r1_ctl_full_000 c46–c100):**
  1. c46: their first pass rolls slightly toward +x, so `_roles` reads a free ball moving forward as our attack: two players run upfield to (14.9, −12) and (12.4, 12).
  2. c49–c58: their three attackers are ~53 m from our goal, beyond `SWEEP_DIST` 50, so nobody marks them. The leftover tasks are the zone spots (−40.5, ±6), and two players run back toward our box. Roles thrash between zone, sweep and press every few cycles.
- **Their kick-in in our third (r1_ctl_full_000 c159, goal 26 cycles later):** set-play positions leave our #5 13 m from their #4. At play-on, our #2 (nearest to #4) is sent to intercept the throw because v21 always chases a loose ball near our box, even when their receiver wins the race by ~10 cycles. #4 is left free and scores.
- **Our restarts lose the ball quickly:** free kicks (3.6 a match, mostly full's tactical fouls) are lost within 30 cycles 50 % of the time, kick-ins 89 %. The HELIOS kicker passes to a team-mate with 3–4 opponents within 4 m. Our search then dribbles into them, because a pass backwards is not a candidate above `BACK_LINE_X` (−22).
- **9 of our 39 kick-ins and 2 of 6 corners were never taken** (referee drop ball after 50 cycles); 0 of their 33 kick-ins. HELIOS set play picks the kicker by formation position, not by distance. Full's players stand near their formation spots, so its kicker is always close. Ours mark men all over the pitch, so the designated kicker can be 27 m away and tired: r1_ctl_full_001 c348, #3 at stamina ~2500 walked 0.55 m/cycle while #5 was 12 m away. After the drop the referee moves him to 9.45 m, and he stays the chaser ("intercept-tired": below `HARD_FLOOR` he walks), so their man takes the ball.
- **Stamina:** field-player mean 6500–7000 for us vs 7300–7600 for full; 5.3 % of our player-samples below 3000 (full 0.2 %).
- **Restart-started sequences (r1_ctl, 15 matches):** their kick-offs end in their goal 0.40 per sequence (10/25; 2 of them before we touched the ball), their other restarts 0.37 (13/35; 5 direct), our restarts 0.25 (our kick-offs 0.12, and 0.16 in our favour).

### v26 = v21 + restart phases (`dev/snapshots/v26/agent.py`, all switches off = v21)

The first PlayOn cycle after a stoppage opens a restart phase: kind (kickoff, kickin, corner, goalkick, freekick) from the kick spot (one step back along the ball velocity), taker = the side nearest that spot (the other side stands 9.15 m off). The phase closes when the other side controls the ball. Switches:
- `KO_FIX` (their kick-off, ≤ 80 cycles): a free ball they win is not "forward"; men within `KO_SWEEP` 62 m of our goal are marked (`KO_MAN_D` goal-side), so there are no zone spots.
- `FWD_FIX` (everywhere): a free ball rolling forward means attack only if we win it.
- `FAR_MARK` (everywhere): men within `FAR_SWEEP` 62 m are marked.
- `RS_MARK` (their kick-in / free kick / corner / goal kick, ball below x 0, ≤ 40 cycles): no chase of a ball their receiver wins by more than 2 cycles; the press task takes the receiver goal-side.
- `RS_KEEP` (our kick-in / free kick / corner / goal kick, ≤ 40 cycles): backward passes allowed, loss aversion × 1.4.
- `KO_PRESS` (their kick-off phase): the chaser also goes at a ball they hold.
- `RS_SUP` (our restart phase, as RS_KEEP): the link player takes a short option 7–10 m beside or behind the ball (open lane, room) instead of a spot 12 m upfield.
- `REST_KEEP` (owner's idea, "rest with the ball"): a carrier below `REST_ST` 5000 stamina with the ball below x 20 plays the RS_KEEP retention game (backward passes, losses × `REST_AV` 1.4), so the ball does the running. Team-mates' stamina is not in the world model (`Player` has no stamina field), so it keys on the carrier's own. Our carrier is below 5000 in 52 % of own-third, 26 % of midfield and 33 % of final-third possession cycles (15 v21 matches).
- After our set pieces in midfield / their third (32 matches): lost within 30 cycles → their goal ends the sequence 31 % (29/93); kept ≥ 30 cycles → 0–8 % (3/62). Retention after our restarts is the biggest restart lever (~0.9 GA a match follow quick losses).

**rs2 screen:** 8 arms × 30 vs full, interleaved (`dev/arena.py --prefix rs2`; the plain `r2_` prefix is taken by an older round): ctl (v26, all off), ko (KO_FIX), rsm (RS_MARK), keep (RS_KEEP 1.4 / 40 cycles), keep2 (RS_KEEP 2.0 / 60), rest (REST_KEEP), fwd (FWD_FIX), far (FAR_MARK).

### r1: v21 vs v23_sc (SHOT_CORNER), owner's question (20:00–20:32, 80 matches interleaved, `r1_ctl_full` / `r1_sc_full`)

| arm | N | GD | GF / GA | Δ vs v21 | their-KO GA/seq | their-SP GA/seq | our-SP kept30 / GA/seq |
|---|---|---|---|---|---|---|---|
| v21 | 39 | −2.56 ± 0.17 | 0.69 / 3.26 | | 0.41 (63) | 0.39 (85) | 0.46 / 0.24 (202) |
| v23_sc | 38 | −2.45 ± 0.23 | 0.61 / 3.05 | +0.12 ± 0.29 | 0.20 (60) | 0.41 (54) | 0.48 / 0.30 (207) |

Earlier interleaved round (s23): −0.56 ± 0.34. **Pooled (inverse variance): v23_sc − v21 = −0.17 ± 0.22. v21 stays**: no gain, fewer goals for, CPU p99 46 vs 37 ms. The 0.41 vs 0.20 gap on their-KO sequences (a defence metric SHOT_CORNER cannot touch) shows the noise of that column at ~60 sequences: ± 0.1 is chance.

### Where the goals come from: byline arrivals (r1_ctl_full, 39 v21 matches)

- Their carrier reached our byline zone (x < −40, |y| > 12) **171 times (4.4 a match); 100 (58 %) were followed by their goal before the next stoppage** (≈ 2.6 of our 3.3 GA a match).
- How he got there: 90 times a pass from a team-mate and then a **carry of 15 m or more** down the wing (61 goals, 68 %); 28 a pass with a short carry (12 goals); 37 after winning the ball from us (18 goals).
- 20 cycles before arriving he was at x −30…−15 (99) or below −30 (72). Our nearest player was a median 4.4 m away and **goal-side of him only 16 % of the time**: we chase from behind. The holder's presser jockeys toward the goal centre, i.e. inside, and the carrier goes down the line. On knock-ons their runner reaches the ball first anyway (replay probe r1_ctl_full_000 c66–c96).
- Earlier geometric fixes (BLOCK on the carrier's path everywhere, cut-back guard/screen, box-tight marking, DEF_BLOCK) were neutral. New candidates, wide-only:
  - `WIDE_JOCKEY`: with their holder (or the meeting point of a loose ball) at |y| ≥ 12 in our half, the presser's reference is our byline at y = ±16 instead of the goal centre.
  - `BOX_NOCHASE`: the RS_MARK rule in open play below x −28. v21 always chases a loose ball there, e.g. a pass to the cut-back receiver; replay c169: #2, 7 m from the reception point, chased the pass while #5 came from 11.7 m.
- **Bug: `_cutback_mark` during an incoming shot** marks their most central non-shooter wherever he is. Their #2 at halfway sent our #4 to (−1.8, 9.4) while the shot was on its way (r1_ctl_full_000 c176–c180). A scan of v21's decisions in the 40 cycles before 36 goals (12 matches, 5,960 decisions) found this target 179 times. `FIX_SCREEN` keeps only men within 30 m of goal.

### rs2 at halfway (N = 15 each, 21:38) and v27

| arm | GD | GF / GA | Δ vs ctl | their-KO GA/seq | their-SP GA/seq | our-SP kept30 / GA/seq |
|---|---|---|---|---|---|---|
| ctl | −2.27 ± 0.23 | 0.67 / 2.93 | | 0.29 | 0.41 | 0.43 / 0.25 |
| fwd | −1.73 ± 0.33 | 0.60 / 2.33 | +0.53 ± 0.40 | 0.19 | 0.32 | 0.39 / 0.21 |
| keep | −2.07 ± 0.34 | 0.60 / 2.67 | +0.20 ± 0.41 | 0.25 | 0.24 | **0.63** / 0.24 |
| rsm | −2.07 ± 0.32 | 0.73 / 2.80 | +0.20 ± 0.39 | 0.38 | 0.27 | 0.39 / 0.26 |
| keep2 | −2.33 ± 0.39 | 0.87 / 3.20 | −0.07 ± 0.45 | 0.39 | 0.63 | 0.54 / 0.25 |
| far | −2.36 ± 0.37 | 0.36 / 2.71 | −0.09 ± 0.44 | 0.20 | 0.33 | 0.43 / 0.29 |
| ko | −2.53 ± 0.38 | 0.47 / 3.00 | −0.27 ± 0.44 | 0.23 | 0.35 | 0.42 / 0.30 |
| rest | −2.73 ± 0.43 | 0.47 / 3.20 | −0.47 ± 0.49 | 0.36 | 0.46 | 0.47 / 0.27 |

All within noise (|z| ≤ 1.3). **Owner's decision (21:45): go forward with fwd + keep now.** `dev/snapshots/v27/agent.py` = v26 with `FWD_FIX` and `RS_KEEP` on by default (other switches off); copied to `src/student/agent.py`. bench 800: 0 failures; parses with the 3.11 grammar; `make_submission.py` all ok except the interpreter check (3.12 here). v21 stays in `dev/snapshots/v21/` as the fallback. Not yet significant: round rs3 (after rs2) runs v27 itself as an arm (40 matches each with ctl, fwd, pack, bnc, sup) to measure exactly what is submitted.

### v28: barycentric (Delaunay) formation (owner's request, 22:00)

HELIOS positions players by a Delaunay triangulation over sampled ball positions: for a ball inside a triangle, each player's target is the linear (barycentric) blend of the three samples' targets (Akiyama & Noda 2008; HELIOS team descriptions 2009/2010; the framework's `src/strategy/formation_file.py`). The framework's 5-a-side formation (`normal-formation.conf`, roles 2, 7, 8, 11 = `ROLE_MAP` for players 2–5) is such a formation: a 1-2-1 diamond (centre back, two halves, centre forward), 115 samples. Full plays from it; v21 never used it.
- The agent cannot read files, so `dev/formations.py` writes the samples and their Delaunay triangles (scipy, dev side) into `P` (`FORM_PTS`, `FORM_TRI`); the agent's `_formation` does the point location and barycentric blend in plain Python (≤ 220 triangles, once per cycle, cached).
- `FORM_ZONE`: defenders left over after the man marks take the formation slots (deepest first) instead of the sweep and the fixed zone spots (−40.5, ±6), the spots that pulled two players into our box at their kick-off and goal kicks (replay probe: now slots around the ball, e.g. their goal kick c894: #2 at (−1.5, −4.4) instead of (−40.5, 6)).
- `FORM_ATT`: while we attack, the players other than the runner take the CB slot (safety) and the half slots (link), capped at the offside line.
- Formations: `dia` (the framework's diamond), `compact` (3 m deeper, 20 % narrower around the ball), `deep` (6 m deeper with the ball in our half).
- **`dev/snapshots/v28/agent.py` = v27 + FORM_ZONE with `dia`** (table embedded as P defaults; same decisions as `dev/variants/f_zdia` on 600 synthetic worlds; bench 0 failures; rule checks ok except the 3.12 interpreter). Not installed: `src/student/agent.py` stays v27 until rs3 picks the best formation.
- **rs3** (queued after rs2, 40 matches each, interleaved): ctl (v21 behaviour), v27, pack (FWD_FIX + KO_FIX + RS_MARK + RS_KEEP + RS_FAR + FIX_SCREEN), zdia (v28), zcmp (v27 + FORM_ZONE compact), adia (v27 + FORM_ZONE + FORM_ATT, dia).

### HFO-style lab (owner's request, 22:30): `dev/hfo_lab.py`

HFO (LARG) itself cannot host our team: its episode rules are in a patched rcssserver (`stadium.patch`, referee events GOAL / OUT_OF_BOUNDS / CAPTURED_BY_DEFENSE / OUT_OF_TIME) and its teams are agent2d binaries; ours is proxy + gRPC brains on rcssserver 19. `dev/hfo_lab.py` reproduces HFO's episode rules with a trainer on the offline-coach port of an ordinary a3.py match (needs `server::coach=true`, `coach_w_referee=true`; coach mode turns auto kick-off off, so the trainer starts play): alternating ATTACK (we attack their half from 5–20 m in) and DEFEND (they attack ours) episodes, stamina restored each time; end on GOAL, OUT (incl. back over halfway), CAPTURED (defender / keeper controls the ball 2 cycles), STOP (referee stoppage: foul, kick-in, catch …) or TIME (200 cycles, 60 untouched). ~90 episodes per 5000-cycle match, ~3 min per match.

First session per bot (≈45 attack + 45 defend episodes each; SE ≈ ±5 points):

| bot | attack goal % | defend: their goal % | attack: passes/ep, lost on a dribble, shots/ep | defend: ball won in our box |
|---|---|---|---|---|
| v21 | 10.6 ± 4.5 | 23.9 ± 6.3 | 1.42, 51 %, 0.28 | 47 % |
| v27 | 6.8 ± 3.8 | 13.6 ± 5.2 | 2.26, 33 %, 0.30 | 54 % |
| v28 | 17.8 ± 5.7 | 25.0 ± 6.5 | 1.91, 29 %, 0.40 | 45 % |

Attack episodes end mostly CAPTURED (31–47 %: their field player takes it), then their tactical fouls (9–23 %), their keeper's catch and ball out; defend episodes end in their goal 14–25 %, our ball win 24–36 %, our fouls 9–17 %. More sessions running (4 more per bot + v29).

### v29 (22:45): v27 + the improvements the analysis points to

`dev/snapshots/v29/agent.py` = v26 with FWD_FIX, RS_KEEP (= v27) + RS_MARK (rs2 +0.26) + FIX_SCREEN (bug) + WIDE_JOCKEY (byline arrivals) + BOX_NOCHASE (cut-back chases) + **CROWD_KEEP** (new: the RS_KEEP retention game whenever the carrier has 2+ opponents within 4 m, outside their box; HFO lab: v21 lost 51 % of attack episodes on a dribble). FORM_ZONE and KO_FIX off. bench 600: 0 failures. Not installed; `src/student/agent.py` stays v27 until v29 beats it. Tests: 3 HFO sessions each for v29 and v27 (slot 4), then `rs3_v29_full` (full matches on slot 4, same period as rs3's ctl / v27 arms).

### More formations (22:55): futsal 2-2 box and 3-1

No published "best" 5v5 barycentric formation exists: Delaunay formations are hand-made per team (HELIOS's fedit); the framework's 1-2-1 diamond is the standard one. Futsal coaching sources name the 2-2 box (front two narrower than the back two, against passes through the middle) and the 3-1 (most solid) for defending. `dev/formations.py box | three1` builds them on the diamond's depths for the same 115 ball positions (box: backs at the CB's depth 14 m apart, front pair 4 m ahead of the halves, 9 m apart; 3-1: three backs at CB depth + 3 m, 20 m wide, forward as in the diamond; both shifted toward the ball). Variants `f_zbox`, `f_zthree1` = v27 + FORM_ZONE with them; round rs4 (10 each + ctl, after rs3).

### HFO lab, more sessions (23:12)

| bot | attack n | attack goal % | defend n | defend: their goal % |
|---|---|---|---|---|
| v21 | 229 | 11.4 ± 2.1 | 227 | 28.6 ± 3.0 |
| v27 | 176 | 11.9 ± 2.4 | 176 | **21.6 ± 3.1** |
| v29 | 128 | 7.0 ± 2.3 (0.22 shots/ep vs 0.30) | 128 | 27.3 ± 3.9 |

v27 defends better than v21 (−7.0 ± 4.3 points) with the same attack. v29 looks worse than v27 on both sides (attack −4.9 ± 3.3, defence +5.7 ± 5.0): not installed. Its full-match run was stopped after 1 match; instead the lab screens its parts on v27 (3 sessions each, interleaved): c_rsm (RS_MARK + FIX_SCREEN), c_def (WIDE_JOCKEY + BOX_NOCHASE), c_ck (CROWD_KEEP), plus v28 (diamond formation).

### rs3 final (full matches, 20 per arm, 3 in parallel, 22:27–00:05) and the component screens

| arm | N | GD | GF / GA | Δ vs ctl | Δ vs v27 |
|---|---|---|---|---|---|
| adia (v27 + FORM_ZONE + FORM_ATT, diamond) | 19 | **−1.84 ± 0.30** | 0.42 / 2.26 | +0.89 ± 0.52 | +0.92 ± 0.41 |
| zdia (v28: v27 + FORM_ZONE, diamond) | 17 | −2.00 ± 0.34 | 0.59 / 2.59 | +0.73 ± 0.54 | +0.76 ± 0.44 |
| pack | 15 | −2.73 ± 0.32 | 0.73 / 3.47 | 0.00 | |
| ctl (v21 behaviour) | 15 | −2.73 ± 0.42 | 0.47 / 3.20 | | |
| v27 | 17 | −2.76 ± 0.28 | 0.59 / 3.35 | −0.03 | |
| zcmp (compact diamond) | 18 | −2.94 ± 0.29 | 0.17 / 3.11 | −0.21 | |

(N < 20: one invalid start or matches still running at the read-out.) The formation arms lead: the diamond for spare defenders and support players conceded ~1 goal a match less than v27 in the same period. HFO lab (3 sessions each, ~135 episodes per side): v28 10.1 % / 27.3 %; v27 + RS_MARK + FIX_SCREEN 9.0 / 29.3; v27 + WIDE_JOCKEY + BOX_NOCHASE 8.5 / 24.6; v27 + CROWD_KEEP 9.6 / 30.1 (attack goal % / defend: their goal %). Every add-on looks worse than v27's 11.9 / 21.6, which suggests v27's lab defence was partly luck; none of them is adopted.

**v30 = v27 + FORM_ZONE + FORM_ATT (diamond)** (`dev/snapshots/v30/agent.py`; same decisions as `f_adia` on 600 synthetic worlds; bench 800: 0 failures; compiles under Python 3.11) — **installed in `src/student/agent.py` at 00:10 UTC (05:40 IST)** as the best measured version. v27 stays in `dev/snapshots/v27` as the fallback. Confirmation running: rs5 (v30 vs v27 against starter and :Agent2, 6 each), rs6 (v30, v27, zdia, ctl, 20 more each vs full, after rs4). Adopt for good only if v30 is still ahead at ~40 matches and not worse vs starter / Agent2; otherwise revert to v27 before 13:00 IST.

### rs4: futsal formations (10 each vs full, 00:05–00:28)

| arm (v27 + FORM_ZONE with …) | GD | GF / GA | Δ vs ctl |
|---|---|---|---|
| zbox (2-2 box) | −2.10 ± 0.57 | 0.40 / 2.50 | +0.70 ± 0.60 |
| zthree1 (3-1) | −2.40 ± 0.43 | 0.40 / 2.80 | +0.40 ± 0.47 |
| ctl | −2.80 ± 0.20 | 0.30 / 3.10 | |

Every formation for spare defenders beats the v21 zone spots so far (diamond +0.73, box +0.70, 3-1 +0.40, compact −0.21); none beats v30 (diamond in defence and attack, −1.84 in rs3). v30 stays. Starter (rs5): v30 +4.20 (5/0/0, GA 0), v27 +4.00 (4/0/0).

### v30 confirmed (rs5 + rs6, 00:30–01:35 UTC)

rs6, 20 more each vs full (interleaved, 3 in parallel): v30 −2.10 ± 0.23 (GF 0.40 / GA 2.50), v28 (zdia) −2.00 ± 0.27, v27 −2.40 ± 0.37, ctl −2.45 ± 0.29. Pooled with rs3:

| version | N | GD vs full | Δ vs v27 |
|---|---|---|---|
| **v30** (diamond in defence + attack) | 39 | **−1.97 ± 0.19** | **+0.59 ± 0.30 (z 2.0)** |
| v28 (diamond in defence only) | 38 | −2.03 ± 0.21 | +0.54 ± 0.31 |
| ctl (v21 behaviour) | 36 | −2.53 ± 0.24 | |
| v27 | 37 | −2.57 ± 0.23 | |

rs5 (6 each): starter v30 +4.50 (6/0/0, GA 0), v27 +4.67; :Agent2 v30 +9.00 (6/0/0, GA 0), v27 +9.17: the same. **v30 stays in `src/student/agent.py`.** v30 drew 10 yellows in rs6 (0.70 fouls a match vs 0.26 in rs3, tackles 4.8 vs 4.3 a match); no reds, and matches with a v30 yellow conceded no more than the rest: noise, not followed up. Pooled GF / GA: v30 0.41 / 2.38, v28 0.79 / 2.82: FORM_ATT buys defence with goals.

### rs7: formation in attack only in our half (v31 switches)

`dev/snapshots/v31/agent.py` = v30 + `FORM_ATT_X` (FORM_ATT only while the ball is behind this x; default 999 = v30) + `FORM_SAFE` (beyond it, the v27 jobs but the safety man takes the CB slot). Defaults: same decisions as v30 on 1800 synthetic decisions; bench 600: 0 failures. Arms (20 each vs full, 4 in parallel): v30, h0 (FORM_ATT_X 0), h0s (0 + FORM_SAFE), h20 (FORM_ATT_X 20).

rs7 (20 each vs full, 01:45–02:23 UTC):

| arm | GD | GF / GA | Δ vs v30 |
|---|---|---|---|
| v30 | −1.90 ± 0.29 | 0.45 / 2.35 | |
| h20 (FORM_ATT while ball x < 20) | −1.85 ± 0.29 | 0.60 / 2.45 | +0.05 ± 0.41 |
| h0s (x < 0, + FORM_SAFE) | −2.45 ± 0.31 | 0.30 / 2.75 | −0.55 ± 0.43 |
| h0 (x < 0) | −2.60 ± 0.31 | 0.55 / 3.15 | −0.70 ± 0.42 |

Dropping the attack formation in midfield costs goals against; v31 not adopted. v30 now 59 matches vs full: −1.95.

Where v30 concedes (restarts.py, 59 matches, the goal that ends each sequence): after our free kicks 0.69/m (4.2 sequences a match, 0.16 each: mostly open play), their kick-offs 0.41, our kick-ins 0.31, our kick-offs 0.25, their free kicks 0.25, their kick-ins 0.22, our goal kicks 0.17. Within 200 cycles of their keeper / free kick restart in their third: 11 of 27. No single restart dominates; the remaining switches (KO_FIX, FAR_MARK, RS_MARK, REST_KEEP) were within noise in rs2.

### rs8: formation tables on v30

Same 115 ball positions and triangles as dia, other slots: deep (−6 m while the ball is in our half), up (halves and forward +4 m while the ball is in their half; `dev/formations.py up`). 26 each vs full: v30, deep, up.

rs8, stopped at 52 of 78 matches (02:51 UTC) to make room for v32: v30 −2.18 ± 0.27 (N 17), up −2.28 ± 0.29 (Δ −0.10 ± 0.40), deep −2.71 ± 0.21 (Δ −0.53 ± 0.34). Neither table beats dia; v30 keeps it.

### v32: the owner's 29 Oct requests (on v30)

Set pieces themselves (the kick and everyone's position before it) are the framework's HELIOS set play, the same for every team (`src/student/interface.py`); our code starts once the ball is in play. `dev/snapshots/v32/agent.py` = v30 +
- **RS_SUP** on (existing switch, never match-tested): for 40 cycles after our kick-in / free kick / corner / goal kick the link player comes short, beside or behind the ball on an open lane, so the receiver has a pass (RS_KEEP already lets him pass backwards).
- **BACK_OUTLET** (new): with the ball in their half the safety man (formation CB slot) moves up to 6 m to the spot with the most open lane from the ball, and passes to him may go backwards (v21 bans backward passes above x = −22 except in the restart phase). The pass filter still keeps a no-gain pass only when the carrier is pressed (nearest < 4 m): he plays back instead of forcing it.
- **BOX_BLOCK** (new): their ball within 22 m of our goal: the press, then two men on the lines from the ball to (−52.5, ±5), 3.5 m from the ball (shot blocks); the other men are marked in order of danger (so one fewer man is marked).

Defaults off = v30 (0 of 1800 synthetic decisions differ); bench 800: 0 failures; Python 3.11 compiles. Replayed on a v30 match (replay_probe), block0/block1 fire around our box as intended. Round rs9 (25 each vs full, 02:52 UTC): v30, v32, v32nb (v32 without BOX_BLOCK).

rs9 at 21 matches each (03:24 UTC):

| arm | GD | GF / GA | Δ vs v30 | our-SP kept30 |
|---|---|---|---|---|
| v30 | −2.19 ± 0.29 | 0.57 / 2.76 | | 0.45 |
| v32nb (RS_SUP + BACK_OUTLET) | −2.43 ± 0.23 | 0.29 / 2.71 | −0.24 ± 0.37 | 0.58 |
| v32 (+ BOX_BLOCK) | −2.57 ± 0.21 | 0.29 / 2.86 | −0.38 ± 0.36 | 0.48 |

v32 keeps the ball longer after our restarts but scores half as often, and the shot block does not lower goals against. **Not adopted; v30 stays.** Component screen rs10 (20 each, after rs9): v30, sup (RS_SUP only), out (BACK_OUTLET only), blk (BOX_BLOCK only).

rs10 final (20 each vs full, 03:28–04:12 UTC, 4 in parallel):

| arm (on v30) | GD | GF / GA | Δ vs v30 |
|---|---|---|---|
| v30 | −2.20 ± 0.26 | 0.25 / 2.45 | |
| sup (RS_SUP) | −2.05 ± 0.26 | 0.40 / 2.45 | +0.15 ± 0.36 |
| blk (BOX_BLOCK) | −2.25 ± 0.35 | 0.60 / 2.85 | −0.05 ± 0.43 |
| out (BACK_OUTLET) | −2.30 ± 0.22 | 0.10 / 2.40 | −0.10 ± 0.34 |

None of v32's parts beats v30; BACK_OUTLET nearly stops our scoring (GF 0.10), BOX_BLOCK trades goals for goals. v30 stays.

### Where v30 concedes after restarts (29 Oct 04:05 UTC; `dev/restarts.py --json` on 81 v30 matches, rs7–rs10)

Base rate: v30 concedes ~2.4 per 6000 cycles, i.e. ~8 % per 200 cycles. GA200 = their goal within 200 cycles of play after the restart.

| restart | n (/m) | GA200 | how the ball is lost before those goals |
|---|---|---|---|
| our kick-in | 116 (1.4) | **46 (40 %)** | own third: at the touchline (x −5…0, \|y\| 32) ~7 cycles after the kick-in; their third: in their corner (x 46–51) |
| our keeper's restart (free kick, own third) | 78 (1.0) | **26 (33 %)** | 12 of 12 inspected: at (+3, ±26) ~37 cycles after the restart = the TA keeper's long ball (speed 3.0) after its 35-cycle wait, which full wins at the halfway touchline |
| our free kick in midfield / their third (mostly after their fouls) | 244 (3.0) | 44 (18 %) | spread out, 15–60 cycles later; 71 of the 244 sequences end in another foul (either side) |
| their goal kick | 16 (0.2) | **9 (56 %)** | they keep it ~80 cycles from the back |
| their keeper's restart (their third) | 41 (0.5) | 15 (37 %) | we win their long ball at (−3, ±27) and lose it again |
| their free kick in our third (our fouls) | 36 (0.4) | 13 (36 %) | |

Our code cannot change the keeper's choice: during its restart (FreeKick mode) our field players run the framework's set play, and the keeper passes only to a mate who reaches the ball within 8 cycles with a 10-cycle lead over every opponent (`goalie_decision_maker.py`, `PASS_BY`, `OPEN`), else goes long after `HOLD` = 35 cycles. What we control starts at the kick.

HFO lab (all bots, ~130–230 episodes each): attacks end CAPTURED 33–40 %, their foul 14–26 %, OUT/kick-in 20–30 %, keeper catch 5–11 %, GOAL 7–12 %, with only 0.22–0.36 shots per attack episode.

### Strategy research (29 Oct; HELIOS-base / agent2d source as shipped in `HFO-master/src`, team papers)

- Shot gate (`FieldAnalyzer::can_shoot_from`): within 17 m of goal, a free angle ≥ 20° between the posts (opponents within 20 m block asin(control radius / distance) each) → shoot. `ShootGenerator`: 25 aims, within 30 m, drop courses the keeper or a defender reaches first, prefer one-step kicks nobody can reach, aim away from the keeper (1 − exp(−Δθ²/200)).
- Chain evaluator (`sample_field_evaluator`): ball.x + max(0, 40 − distance to goal) + 1e6 if the end state can shoot: any chain that ends in a shootable spot beats every chain that does not.
- `Bhv_BasicOffensiveKick` (no chains): dribble only with the nearest opponent ≥ 5 m away, otherwise pass; hold > 2.5 m; else clear.
- `CrossGenerator`: passer within 35 m, receiver within 16 m of goal, onside, fast first ball (≥ 0.67 × max), widest angle gap to opponents.
- Defence: chase only if self_min ≤ 3 or (self_min ≤ mate_min and self_min < opp_min + 3); tackle at success p ≥ 0.8; block = the closest man on the holder–goal line (Hades2D 2021) or on the predicted dribble path (Cyrus2D base); marking as a global matching (CYRUS 2021). v30 already does these (press / cover / goal-side marks, cheapest assignment).
- Restarts: kick-in receivers step 3 m sideways away from a marker within 3 m (`Bhv_SetPlayKickIn`): before the kick, i.e. framework set play, not reachable from our code.

Sources: helios-base `shoot_generator.cpp`, `field_analyzer.cpp`, `sample_field_evaluator.cpp`, `cross_generator.cpp`; HELIOS2010 TDP; Cyrus2D base (arXiv 2211.08585); CYRUS 2021 (arXiv 2206.02310); Hades2D 2021 TDP; Hausknecht et al. 2016 (HFO).

### v33 and rs11 (29 Oct, 04:02 UTC)

`dev/snapshots/v33/agent.py` = v30 + `SHOT_SIGHT` (default off = v30; the only change is inside the switch): within `SIGHT_D` = 20 m of their goal, a shot with P(goal) ≥ `SIGHT_P` = 0.20 is taken even when a dribble or pass scores higher (the HELIOS shot gate; our `_xg` rates spots beside the post far above the shot model). bench 150: 0 failures; Python 3.11 parses. Arms (interleaved, vs full): v30, sight (SHOT_SIGHT), rsk (our restarts: RS_KT 80, RS_AV 2.0, a longer and stricter retention game after our kick-ins / free kicks), rsm (RS_MARK: their restarts below halfway, keep the marks). rs11 on 2 slots from 04:02, rs11b on 2 more after rs10.

rs9 final (25 each): v30 −2.16 ± 0.26 (GF 0.60), v32 −2.44 ± 0.19 (GF 0.28), v32nb −2.52 ± 0.21 (GF 0.28).

### rs10: v32's parts one at a time on v30 (20 each vs full, 03:30–04:12 UTC)

| arm | GD | GF / GA | Δ vs v30 |
|---|---|---|---|
| v30 | −2.20 ± 0.26 | 0.25 / 2.45 | |
| sup (RS_SUP) | −2.05 ± 0.26 | 0.40 / 2.45 | +0.15 ± 0.36 |
| blk (BOX_BLOCK) | −2.25 ± 0.35 | 0.60 / 2.85 | −0.05 ± 0.43 |
| out (BACK_OUTLET) | −2.30 ± 0.22 | **0.10** / 2.40 | −0.10 ± 0.34 |

All within noise. BACK_OUTLET is the part that cost goals in both rounds (GF 0.10 here, 0.28 in both v32 arms of rs9). Likely cause: `_score_pass` keeps a no-gain pass when the carrier is pressed *or* cuts inside, and a wide carrier's pass back to the central safety man always cuts inside, so it is played unpressed and attacks stall. `BO_PRESS` (v32, default off) allows the back pass only for a pressed carrier (nearest < PRESSED = 4 m). BOX_BLOCK did not lower goals against in either round (GA 2.85 vs 2.45 here); dropped.

v30 over every round so far (rs3 as adia, rs6–rs9): 101 matches, −2.04 ± 0.12 (per-match sd 1.21); rs3's −1.84 was its luckiest round.

### zz12 (another session's rounds use rs11 / rs11b on ports 7200 / 7300, 4 matches in parallel; load average ~40 on 8 cores, so this round runs 2 at a time)

24 each vs full: v30, sup (RS_SUP), supP (RS_SUP + BACK_OUTLET with BO_PRESS).

rs11 + rs11b at the 10:00 IST read-out (04:25 UTC). From 04:12 another round (`zz12`, 2 slots) shared the machine (6 matches in parallel), and 6 starts failed with NO_SHOW_DATA. rs11b was stopped at 04:24; rs11 keeps running to 10 per arm:

| arm (on v30) | N | GD | GF / GA | Δ vs v30 (interleaved, N 6) | Δ vs v30 pooled with rs10 (N 26, −2.35 ± 0.21) |
|---|---|---|---|---|---|
| v30 | 6 | −2.83 ± 0.31 | 0.17 / 3.00 | | |
| rsk (RS_KT 80, RS_AV 2.0) | 5 | −2.00 ± 0.55 | 0.80 / 2.80 | +0.83 ± 0.63 | +0.35 ± 0.59 |
| sight (SHOT_SIGHT) | 4 | −2.50 ± 0.65 | 1.00 / 3.50 | +0.33 ± 0.71 | −0.15 ± 0.68 |
| rsm (RS_MARK) | 5 | −3.00 ± 0.71 | 0.40 / 3.40 | −0.17 ± 0.77 | −0.65 ± 0.74 |

Too few matches to decide anything (SE ≈ 0.6 per Δ). sight scores more (GF 1.00 vs ~0.2) but concedes more (their keeper's restart after a caught shot is a 37 % GA200 restart); rsk has the best point estimate. **v30 stays in `src/student/agent.py`.** To confirm rsk or sight: `.venv/bin/python dev/arena.py --prefix rs12 --opp full -n 30 -j 4 v30=dev/snapshots/v30/agent.py rsk=dev/variants/r11_rsk/agent.py sight=dev/variants/r11_sight/agent.py` (~40 min on a free machine), then starter / :Agent2 checks before adopting.

zz12 (2 at a time, 04:15–05:21 UTC; 4 invalid starts under load average 15–40):

| arm | N | GD | GF / GA | Δ vs v30 |
|---|---|---|---|---|
| v30 | 22 | −2.00 ± 0.33 | 0.41 / 2.41 | |
| supP (RS_SUP + BACK_OUTLET + BO_PRESS) | 22 | −2.36 ± 0.23 | 0.36 / 2.73 | −0.36 ± 0.40 |
| sup (RS_SUP) | 24 | −2.58 ± 0.28 | 0.12 / 2.71 | −0.58 ± 0.43 |

RS_SUP pooled over rs10 + zz12: −2.34 ± 0.19 (N 44) vs v30 −2.10 ± 0.21 (N 42) in the same rounds, Δ −0.25 ± 0.28. The pressed-only back outlet restored most of the goals (GF 0.36 vs 0.10–0.28 without BO_PRESS) but is still behind v30. **None of v32's parts is adopted.**

**Final for the submission: `src/student/agent.py` == v30** (byte-identical to `dev/snapshots/v30/agent.py`). v30 over every round it played (rs3 as adia, rs6–rs10, zz12): 143 matches vs full, −2.06 ± 0.10. Since v30: v31 (FORM_ATT_X), the deep / up tables and v32 (RS_SUP, BACK_OUTLET ± BO_PRESS, BOX_BLOCK) were all tested against it in the same rounds and none was ahead.

### v34 switches and round s12 (29 Oct, 07:02–07:26 UTC; stopped at 1 PM IST by the owner's deadline)

Replay analysis of 20 v30 matches (rs10): our players were below 4000 stamina 23–30 % of the match (HELIOS 3.5 %) and sprinted (> 0.9 m/cycle) in 22 % of player-cycles (HELIOS 10 %), mostly with our own ball and far from it; in 21 of 47 conceded goals one of ours was below 3000 when they won the ball, and at their shot no field player of ours was goal-side in 20 of 49 goals. The formation table (v28–v30) came from the proxy's 11-player `formations-dt/normal-formation.conf`; the framework's 5-a-side `src/formations/4-3-3-5aside` has separate offense / defense files, and with the ball in our half the normal file put the halves ~6 m higher and ~3 m wider.

`dev/snapshots/v34/agent.py` = v30 + three switches, all off by default (= v30); bench 800 each: 0 failures; Python 3.11 parses:
- `ECO`: off-ball runs not defending in our half (> 20 m from the ball, attack with the ball in our half, defending in their half) capped at dash power 60.
- `FORM5`: the framework's 5-a-side offense table for attack jobs, defense table for spare defenders (exact barycentric; the framework's own Python blend is an approximation, median 0.37 m off), attack slots placed for the ball at the first reach.
- `REST2` (owner's idea; keepaway, Stone, Sutton & Kuhlmann 2005): with our ball below x 25 and own stamina < 4500, the carrier makes no knock-ons / pushes, dribbles ≤ 5.5 m, passes only with P ≥ 0.78 (backwards allowed), holds while nobody is within 7 m; tired mates jog at 45 × recovery to an open spot near their job.

s12 (interleaved, 4 slots, vs full; 10–11 valid each when stopped):

| arm | N | GD | GF / GA | Δ vs v30 (s12 only) | our stamina < 4000 (H1 / H2) | sprint share |
|---|---|---|---|---|---|---|
| v30 | 10 | −2.70 ± 0.37 | 0.20 / 2.90 | | 30.5 / 26.4 % | 22.9 % |
| rest2 | 10 | −2.00 ± 0.56 | 0.30 / 2.30 | +0.70 ± 0.67 | 26.8 / 20.6 % | 22.3 % |
| form5 | 11 | −2.18 ± 0.40 | 0.64 / 2.82 | +0.52 ± 0.54 | 18.9 / 29.3 % | 23.2 % |
| eco | 10 | −2.50 ± 0.50 | 0.30 / 2.80 | +0.20 ± 0.62 | 17.5 / 15.6 % | 20.1 % |

Pooled with the earlier eco1 matches: v30 −2.64 ± 0.31 (N 14), eco −2.62 ± 0.40 (N 13). ECO does what it was built for (time below 4000 nearly halved, 30 → 17 %) but shows no goal gain yet; REST2 conceded least (GA 2.30) and FORM5 scored most (GF 0.64). All three Δ are within 1.1 SE: screens only, none adopted. Next: confirm rest2 and form5 (and rest2 + form5 + eco together) at N ≥ 40 against v30.

s13 (07:33 UTC, owner's request): `dev/variants/all3/agent.py` = v34 with REST2 + FORM5 + ECO all on, 5 each vs full, interleaved: all3 −2.60 ± 0.60 (GF 0.20 / GA 2.80), v30 −2.80 ± 0.97 (0.20 / 3.00); Δ +0.20 ± 1.14. All 10 valid, 0 cut-offs, budget ≤ 6.3 %, p99 25 ms. Too few matches to decide; not adopted.

s14 (07:41–07:54 UTC): v34 all-on (`dev/variants/all3`) 13 vs full: −2.62 ± 0.24, GF 0.08 / GA 2.69 (1 goal in 13 matches), 0 cut-offs, budget ≤ 8.8 %. Pooled with s13: N 18, see the comparison with historical v30 (−2.07 ± 0.11, N 130), v27 (−2.57 ± 0.23), v21 (−2.16 ± 0.10): the all-on combination concedes about the same but scores far less. Not adopted.

s15 (07:54–08:04 UTC): FORM5 + REST2, ECO off (`dev/variants/fr2`), 12 vs full: −2.58 ± 0.34, GF 0.08 / GA 2.67 (1 goal in 12), 0 cut-offs. Same low scoring as all-on: REST2 (or its mix with FORM5) is the likely cause; FORM5 alone scored 0.64 a match in s12. Not adopted.

s16 (08:04–08:12 UTC): FORM5 alone (`dev/variants/f_form5`), 12 new vs full: −2.50 ± 0.26, GF 0.17 / GA 2.67, 0 cut-offs. Pooled with s12: N 23, −2.35 ± 0.23 (GF 0.39 / GA 2.74); vs historical v30 −0.28 ± 0.26; today's interleaved v30 ran about −2.7 (s12, s13). No evidence FORM5 beats v30; the s12 GF 0.64 did not repeat. v30 stays.
