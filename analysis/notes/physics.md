# Physics

Helios 6, Agent1 1 (`2026-10-21_19-17-09_MINE_vs_FULL`). The same search is 5–0 against the standing side (`2026-10-21_19-17-09_MINE_vs_SIMPLE`). Helios against that side is 9–0.

Leave `_cycles` on decay 0.4, accel 0.62, vmax 1.05. The reach error is a fraction of a metre. The pass search treats `arrive` as the end of the ball, and a 3- or 4-cycle aim still has tens of metres of roll after the target.

## Findings

**The three movement numbers are the default type, with the acceleration 0.02 high.** `base.conf` sets `player_types = 1`, so there is one type and it is the server default. `Tools.update_dash_distance_table` steps `speed += max_dash_power * dash_power_rate * effort_max`, caps at `player_speed_max`, then `speed *= player_decay`. Those defaults are 100, 0.006, 1.0, 1.05, and 0.4. Full-effort acceleration is `100 * 0.006 * 1.0 = 0.6`. The cruise is `0.6 / (1 - 0.4) = 1.0`, which is `real_speed_max`. The 1.05 cap is never reached, and `player_accel_max` of 1.0 does not cut a 0.6 dash. The rcssserver 19 binary contains 0.4, 0.006, 1.05, and 0.6. It does not contain 0.62.

`_cycles` hardcodes `decay, accel, vmax = 0.4, 0.62, 1.05`. Decay matches `player_decay`. The 1.05 matches `player_speed_max`, the cap, while a dash on this type levels off at 1.0. The 0.62 does not match the 0.6 dash. The model’s own cruise would be `0.62 / 0.6 = 1.033`, still under 1.05, so the cap is idle in both.

From rest the hardcoded dash is 0.11 m long after 4 cycles and 0.38 m long after 12 (`0.62` against the table’s `0.6`). A player whose world-model speed is the decayed cruise 0.4, the speed after a 1.0 m step, is about 0.3 m short over the first few cycles, because `_cycles` does `v = v * decay + accel` on a velocity the server has already decayed. `_race_margin` buffers an opponent by 1.05 m and `_score_pass` buffers a teammate by 0.7 m. The miss sits inside that buffer. The turn, `180 / (1 + 5 * speed)`, is `Tools.effective_turn` at moment 180 and inertia 5, which is this type. Close enough. Not the edit.

**A pass aimed with `arrive_in` 3 or 4 still rolls tens of metres.** `_launch` is the same geometric first term as `Action.kick` and `Tools.first_ball_speed`:

```text
speed = dist * (1 - decay) / (1 - decay ** arrive)
```

With `ball_decay` 0.94 and `ball_speed_max` 3, that speed puts the ball on the target after `arrive` cycles and leaves `speed * decay ** arrive`. The coast after the target is

```text
dist * decay ** arrive / (1 - decay ** arrive)
```

which is `Tools.get_inertia_final_travel`, remaining velocity over `(1 - decay)`. The full coast of a max kick is `3 / (1 - 0.94) = 50` m.

For arrive 3, `0.94 ** 3 / (1 - 0.94 ** 3) = 4.90`. A 5 m pass, the `_score_pass` floor, still rolls 24.5 m. The fastest 3-cycle kick `_launch` will emit is 8.43 m (`speed` just under `0.995 * 3`), and that one rolls 41 m. For arrive 4 the factor is 3.56: an 8.2 m pass rolls 29 m, and the fastest legal 4-cycle kick, 10.9 m, rolls 39 m. Speed at the target on these kicks is about 1.5–2.4, above the kickable radius (`player_size + kickable_margin + ball_size = 0.3 + 0.7 + 0.085 = 1.085`).

`2026-10-21_19-17-09_MINE_vs_SIMPLE`, team frame, MINE 5–0. Cycle 52, `#4`, ball `(0.4, 4.0)`, pass to `x = 6.4` in 3 cycles, `q = 0.44`. The next teammate kick is cycle 94, 43.0 m and +32.0. Three cycles cover at most 8.4 m. About 39 m of that completion is after the aim. Fourteen passes on 51 touches, mean length 34.37 m.

`2026-10-21_19-17-09_MINE_vs_FULL`, team frame, MINE on the right so the frame is `(-x, -y)`. Helios 6, Agent1 1. Cycle 1052, `#4`, ball `(0.68, 4.27)`, pass to `x = 8.9` in 4 cycles, `q = 0.46`. The ball is on that x at cycle 1056. The next teammate kick is cycle 1088, 36.3 m and +33.4, and the shot at 1094 scores at 1104. Four cycles cover at most 10.9 m, so about 30 m of the 36.3 m is roll. Cycle 1379, `#5`, ball `(9.93, -1.2)`, pass to `x = 11.8` in 3 cycles, `q = 0.32`. Opponent `#4` kicks it at cycle 1405, 30.6 m away. The aimed gain in x is 1.9 m and the search will not emit a pass under 5 m, so the 3-cycle leg is at most 8.4 m and the rest of the 30.6 m is the same roll. Eleven passes on 29 touches, mean length 10.3 m, five turnovers. The standing side never meets the coast. Helios does.

`kick_rand` is 0.1 and `ball_rand` is 0. The noise is on the kick. After that the velocity is exact, and the coast follows it.

## Mechanism

`_arrive` returns the first `n` in 1..29 for which `_launch` returns a speed, and it allows the teammate to be two cycles later (`mate_c > earliest + 2`). `_launch` returns None above `0.995 * ball_speed_max` and below 0.25, so that first `n` is the fastest legal kick, which is the kick with the longest leftover coast.

`_race_margin` builds the velocity from `_launch` and steps `pos = pos + vel; vel *= ball_decay` only for `t` in `1 .. arrive`. `worst` is the opponent’s `_cycles` minus `t` on that prefix. `_score_pass` then uses `_v_have(target)` and `_p_margin(margin)`. The 25–40 m after the target is never a point in Q. A teammate who is two cycles late is not on the ball either: at arrive 3 the ball is still doing about 1.5–2.4 at the target, and one cycle later it is outside the 1.085 m kickable radius.

Round 1 already set `_lane_taken` to 1.2, the finish pocket in `_finish_from` / `_v_have`, the loose-ball attack in `_roles`, and the stamina cap in `_power`. Those are in `agent.py` now. `_launch`, `_cycles`, and `_race_margin` are unchanged.

## Proposal

In `_score_pass`, after `_launch`, keep the same step past `arrive` until the speed is under 1.1. Keep the pass only when some teammate’s `_cycles` to a point on that tail is strictly ahead of every opponent, and pass that point to `_v_have` and `_v_lose` instead of `target`. `_race_margin`’s `worst` is the minimum lateness on the same tail, still compared with `_margin_floor`. The command stays `Action.kick(target, arrive)`.

Failure mode: a teammate who will kick the ball dead on the aimed point is not in the model, so an opponent 20 m further along the ray drops the pass. The search keeps the dribble, and the opponent who was already inside 3 m takes it. Cycle 1052 is that tail. If Helios is nearer the coast than `#5`, the test refuses the only ball that scored.

## Helios

No Helios behaviour was opened. This note does not copy a first-speed table or a receive. The speed is the formula already in `_launch`.
