# Shots

FULL 6, Agent1 1 (`2026-10-21_19-17-09_MINE_vs_FULL`). Agent1 scores once because the ball is almost never at a foot in a shooting position. The one time it is, the shot goes in.

MINE is the right team in that match, so team-frame is `(-x, -y)`. Own goal is `x = -52.5`. `pitch_half_length` is 52.5, `goal_width` is 14.02, `ball_decay` is 0.94, `ball_speed_max` is 3.0. `_shots` returns when `ball.x() < half - 36` (16.5). `_shot_late` returns None when the ball is more than 32 m from the target. The posts it aims at sit at `y = ±6.16`.

## Findings

**The finish that scored is in the same pocket Helios uses.** Stamp `2026-10-21_19-17-09_MINE_vs_FULL`, shot cycle 1095, goal cycle 1104. Shots-array ball is absolute `(-37.93, -2.15)`, team-frame `(37.93, 2.15)`, 14.7 m from the goal centre. The decision is cycle 1094, `#3`, `shoot` at team-frame `(35.58, 1.55)`, `q = 0.84`. The keeper is at team-frame `(49.45, -4.95)`, body facing the near side. `_shot_late` keeps `y = +6.16` with lateness 5 and rejects the near post because the keeper meets the ball in the box. The kick that appears at cycle 1095 has team-frame velocity `(2.21, 0.57)`, about 15° above `+x`. The goal line at cycle 1104 is team-frame `y ≈ 6.2`. That is the far post, and `kick_one_step` put it there. Conversion against Helios is 1/1.

**That pocket is where the other scored shots leave from.** There is no Helios source in this tree. The geometry is the shots array, left side, so absolute coordinates are already team-frame.

- `2026-10-21_19-17-10_HELIOS_vs_STILL`, Helios 9–0, 9 shots, 9 scored. Recorded balls: cycle 121 `(41.52, -4.99)`, 246 `(35.04, 3.29)`, 383 `(42.94, -10.80)`, 517 `(39.61, 5.70)`, 727 `(40.60, -13.87)`, 875 `(44.20, 0.52)`, 998 `(42.16, -18.90)`, 1269 `(39.17, 5.06)`, 1398 `(43.15, -10.29)`. All nine have `x` in `[35.0, 44.2]`, 8–22 m from the goal centre. The wide records are the first touch of a short burst. The touch that actually carries the speed into the goal is still in that `x` band and usually inside `|y| ≈ 12` (cycle 1006 leaves `(43.97, -11.22)` after the record at cycle 998; cycle 729 leaves `(43.03, -10.45)` after cycle 727).
- `2026-10-21_19-17-09_MINE_vs_FULL`, Helios 6 of 7. Scored balls: cycle 157 `(38.80, -7.67)` goal 164, 396 `(36.30, -10.38)` goal 407, 555 `(41.73, -0.68)` goal 562, 993 `(45.05, -10.12)` goal 999, 1306 `(36.87, 4.77)` goal 1315, 1491 `(37.52, 2.38)` goal 1498. The unscored record, cycle 374 `(49.38, -14.02)`, is on the byline; the ball is still being played there and the goal comes from the later strike at cycle 398, out of `(39.3, -7.6)`.
- `2026-10-21_19-17-09_MINE_vs_SIMPLE`, Agent1 5–0, 5 shots, 5 scored, all from the left, so the array is team-frame. Cycle 106 `(35.79, 0.11)` goal 117, 464 `(40.08, -2.53)` goal 471, 1103 `(44.27, 1.18)` goal 1110, 1418 `(36.49, -1.62)` goal 1426. Cycle 276 `(40.63, -23.37)` is the touch the summary ties to goal 294. The velocity that crosses the line is the kick at cycle 288 from `(42.13, -0.06)`, goal-line `y ≈ 5.9`. The summary’s cycle id is 276; the strike is the central one. Against a Helios keeper and a standing outfield, Agent1’s own `kick_one_step` finishes from `x ≈ 36–44`.

**Against Helios, Agent1 is on the ball in that pocket once.** Same FULL stamp. Possession cycles with the ball at team-frame `x ≥ 35` and `|y| ≤ 16`: 12 of 275. A field player is within 1.1 m of the ball there on 1 cycle, the shot at 1094. Helios, same match, has the ball in that box on 157 of 732 possession cycles and takes 7 shots (6 scored, 7/73 touches). Helios against the standing side takes 9 shots in 43 touches. Agent1 against the standing side is on the ball in the box on 11 cycles and takes 5 shots in 51 touches. Agent1 against Helios takes 1 shot in 29 touches.

On-ball decisions in the FULL match, team-frame ball `x`, all 65 of them: 5 in `[-50, -40)`, 39 in `[-10, 0)`, 16 in `[0, 10)`, 1 at 12.7 (cycle 628), 4 at `x ≥ 30`. The four are cycle 722 and 723, both `(32.58, -34.0)` with `dribble` `q = 0.0`; cycle 1087, `(33.73, -12.55)`, pass to `x = 35.4`, `q = 0.67`; cycle 1094, the goal. Mean field players while Agent1 has the ball: `#4` at `x = 2.5`, `#3` at 8.0, `#5` at 8.8. The attack that produced the goal starts at cycle 1052 with a pass aimed at `x = 8.9` in 4 cycles (`q = 0.46`, ball `(0.68, 4.27)`). The ball is at `x = 8.9` on cycle 1056 and keeps rolling. `#5` arrives at cycle 1087.

**The x gate is not what stops a shot from this attack.** `half - 36` is 16.5. The goal is struck at 35.6. From a central ball at `x = 12.7`, the goal centre is 40 m away, and `_shot_late` already returns None past 32 m, so a shot from the other 61 decisions is past that cap as well. Helios’s scored strikes are all at `x ≥ 35`, about 18 m past the gate. The touchline touches at cycle 722 are past the gate and still not a shot: distance to the goal centre is 39 m, which is why the search is empty and the fallback dribble has `q = 0`.

**The keeper test refused one angle, and the pass that replaced it is the goal.** Cycle 1087, ball `(33.73, -12.55)`, 22.6 m from the goal centre, `#5` on the ball. Keeper `(49.45, -4.95)`. All seven `_shots` targets return None inside the penalty area (`pen_x = 36`), the first of them `gk_box` with the keeper arriving on the same cycle as the ball near `(45, -8)`. `#3` is at `(29.4, -0.4)`. The pass to `x = 35.4` is the action that is kept, and cycle 1094 is the shot. A catch is legal only inside the box, out to the catch distance on `server_params`. `_shot_late` treats a 1.45 m meeting anywhere on the path inside the box as a save. On this cycle that call is what leaves the far-post finish for `#3`.

## Mechanism

`_shots` builds no candidate unless `ball.x() ≥ 16.5`. In the Helios match that is 4 of 65 on-ball decisions, and only cycle 1094 is a central finish. `_shot_late` then integrates a `ball_speed_max` kick. It drops a target a teammate stands on, a path that leaves the pitch, a fielder who reaches the ball, a goal-line `y` outside `±6.66`, or a keeper who reaches the path inside the box or the goal line in time. At cycle 1094 the far post survives with lateness 5. `_p_shot` turns that into `p ≈ 0.84` (distance under 18, `|y| < 14`, aversion clamped at 0.55 while 0–4 down). `V(success)` for a shot is 1, so `q = 0.84`. The shoot branch of `_on_ball` clears the pass commit and calls `Action.kick_one_step` on that point. `kick_one_step` is one touch, immediate, and it does not refuse.

`_hope_shot` does not add the missing attempts. It runs only when `_shots` kept nothing, an opponent is inside 6 m, the ball is inside 16 m of the goal centre, and `|y| ≤ 10`. The only ball that close is the one `_shots` already accepted.

`_finish_from` is the other half of the same test, used as a 0.16 add in `_v_have`. It requires `origin.x() ≥ half - 24` (28.5), a post inside 22 m, and the keeper two cycles later than the ball (`need >= cycles + 2`). It looks at the goal line only. It does not walk the path through the box the way `_shot_late` does.

## Change

In `_finish_from`, accept an origin only in the pocket these matches actually score from: `origin.x() >= half - 18` (34.5) and `abs(origin.y()) <= 14`, post still inside 22 m, and `need >= cycles`. That is the same keeper lateness `_shot_late` already uses to keep a target. In `_v_have`, raise the finish add from 0.16 to 0.45.

A pass or dribble that lands there then outranks a short ball at `q ≈ 0.46` (cycle 1052) when the race margin is similar. Cycle 1087 already chose the pass to `x = 35.4` at `q = 0.67`; the larger add is that choice, made whenever a teammate can legally be the target. Lead passes still stop about 10 m ahead of the receiver, and `_score_pass` still drops a target past 26 m, so this does not create a runner who is standing at `x = 8`.

Failure mode: a pass into the keeper. `_finish_from` never walks the flight through the penalty area. At cycle 1087 the keeper at `(49.45, -4.95)` meets every shot path inside the box. A 0.45 bonus on `(36, 2)` can prefer that ball while he steps off the line and catches it. The following touch is then a shot into the keeper, which is the candidate `_shot_late` returned None for on that cycle.

## Not copied

Helios’s shooting is not in this repository. Nothing above is a `helios_*` action, a keeper policy, or a copy of the two- and three-touch approach that shows up before several of their goals. The recorded balls are only the geometry of where the strike leaves from: `x` about 35 to 45, inside roughly 20 m of the goal centre, at the post the keeper is late to.
