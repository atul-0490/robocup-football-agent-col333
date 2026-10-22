# Defence

FULL 6, Agent1 1 (`2026-10-21_19-17-09_MINE_vs_FULL`). The six goals come from the press standing on the wrong side of the carrier.

MINE is the right team. In `samples_team_frame`, key `r` is already team frame, own goal at −52.5. The ball in those rows is still absolute, so the MINE-frame ball is `(−x, −y)`. Helios (left) flipped into that frame is the same negation. `pitch_half_length` is 52.5.

## Findings

**The field player nearest the ball is upfield of it on every pre-goal sample.** Stamp `2026-10-21_19-17-09_MINE_vs_FULL`. Shot balls below are already MINE-frame.

- Goal 164, shot 157 by their 4 from `(−38.8, 7.67)`. Nearest row is c126, which is also the last sample of the attack. Ball `(−44.83, 26.59)`. Our 4 is at `(−41.9, 25.4)`, 3.2 m from the ball and 2.9 m upfield of it. Their 5 is on the ball at `(−44.4, 26.4)`.
- Goal 407, shot 396 by their 3 from `(−36.3, 10.38)`. The nearest row, c458, is 51 cycles after the goal: ball absolute `(0.5, −6.83)`, a kickoff. The last sample of the attack is c332. Our 4 is at `(−15.2, 17.5)`, 4.6 m from the ball and 4.2 m upfield. Our 5 is at `x = +8.5`.
- Goal 562, shot 555 by their 3 from `(−41.73, 0.68)`. Nearest row c538, 17 cycles before the shot. Our 3 is at `(−38.2, −17.4)`, 7.7 m from the ball and 1.7 m upfield.
- Goal 999, shot 993 by their 5 from `(−45.05, 10.12)`. Nearest row is c993, the shot cycle. Our 5 is at `(−39.5, 10.9)`, 5.6 m from the ball and 5.5 m upfield of their 5 at `(−43.5, 12.6)`.
- Goal 1315, shot 1306 by their 3 from `(−36.87, −4.77)`. The nearest row, c1371, is 56 cycles after the goal and our attack has the ball (team-frame `(4.9, −1.2)`). The last sample of the attack is c1245. Our 4 is at `(−2.9, −9.2)`, 8.0 m away and 4.7 m upfield.
- Goal 1498, shot 1491 by their 3 from `(−37.52, −2.38)`. Nearest row c1451. Our 4 is at `(−24.6, −16.5)`, 14.7 m away and 2.5 m upfield. Our 3 is at `x = −10.3` on the same wing, our 5 at `x = +1.6`.

**The press point is on that upfield side once the carrier is inside 10 m.** In the box branch, `press` is `max(raw.x(), -half + 10)`, and `-half + 10` is −42.5. At c126 the ball is at `x = −44.83`, so the point is `(−42.5, 23.5)`. Our 4 is 2.0 m from that point, upfield of their 5. At c993 the point is `(−42.5, 7.5)` while the ball is at `x = −45.05`. The other three are on the remaining task points: our 2 `(−46.1, 5.0)` on cover `(−46.5, 5)`, our 3 `(−51.4, −5.9)` on near `(−51.5, −6)`, our 4 `(−51.3, 6.0)` on far `(−51.5, 6)`.

**Five goals are a backward pass onto the shot.** Helios pass progress is in their team frame. Mean progress on 23 passes is 1.3. The scoring passes are c145 (5→4, progress −11.0, received 157), c383 (5→3, −11.9, received 396), c534 (5→3, −6.0, received 547), c1295 (5→3, −11.1, received 1306), c1480 (5→3, −11.6, received 1491). The receiver shoots on the receive cycle. Goal 999 is their 5 shooting the ball he already has, after 3→5 at c980 (progress +6.5).

**Once the other players arrive they share one x, and the shot is in front of that line.** At c538 our 2 and 5 are at `x = −46.2` and `−46.4`. Cover for that ball is `(−46.5, −5)`; our 2 is on it. Their 3, who shoots at c555, is unmarked at `(−33.6, −0.7)`. At c993 near and far are the same metre, `x ≈ −51.4`, goal-side of the ball and 5 m inside it in y. Cover’s y is clamped to ±5, so a ball at `y = 10.1` has nobody goal-side of it at that y.

**The chaser is assigned.** Intercept notes 793, intercept stacks 4, across 732 cycles Helios had the ball. Against SIMPLE (`2026-10-21_19-17-09_MINE_vs_SIMPLE`, Agent1 5–0) the notes are run 1131, safety 910, link 908, press 19, intercept stacks 1. We have the ball there (869 cycles). That match does not show this shape.

**A tackle does fire on the first goal, from the same wrong side.** Tackle notes are 3, and the event list has no foul. Cycle 161, our 2, `p = 0.63`, `ev = 1.0`, ball `(−47.34, 2.29)`, player `(−46.39, 3.84)`. `ev = 1` is the shot branch of `_tackle`. The ball is already 1.0 m goal-side of him, and the goal is cycle 164. Cycle 948 (`p = 0.98`, ball `x = −41.0`) and cycle 1161 (ball `x = −1.4`) are not these shots. On the other five the nearest man is 5–15 m from the ball, outside the 1.8 m test.

**Mean shape while they have the ball, same stamp, our frame.** Ours: unum 2 at `x = −31.7`, unum 4 at −20.0, unum 5 at −16.1, unum 3 at −11.2 (`y = −9.5`). Theirs, flipped: unum 5 at `(−21.1, −1.7)`, unum 3 at `(−11.5, 8.2)`, unum 4 at `(−11.1, −11.9)`, unum 2 at `(9.3, 6.4)`. Our 4 is 1 m upfield of their furthest player. Our 3 and 5 are further upfield. Our 2 is the one who is goal-side of him.

## Mechanism

`_roles` keeps one chaser and, when Helios can kick and `ball.x() < 5`, sets `do_intercept`. The comment there expects a central strike by the carrier from about 10 m. Five of these goals are a pass with progress about −11.

`_defense_tasks`, when `ball.x() < -18` or `_incoming` is set, builds `near` and `far` on one x (`-half + 1`, `y = ±6`), `cover` at `-half + 6` with y clamped to ±5, and `press` 3.2 m toward goal then floored at `-half + 10`. The list order is cover, near, far, press. `_roles` slices `tasks[:n]` after removing the chaser, so press is the task that falls off. `_follow` sends that chaser to `Action.intercept`, which runs at the ball. Our 3, 4, and 5 start from mean `x = −11` to `−20`, so the arrival is from upfield. `_threat` is only applied on the other branch, and it ignores an opponent with `x >= ball.x() + 4`, which is where the cutback receiver stands.

`_tackle` is not what leaves these shots. The shot branch lunges at `p >= 0.18` inside 2 m and did so at cycle 161. The ordinary test wants `p >= 0.85` in the box, returns early when `ball.x() < -half + 9` (−43.5), and never sets `foul=True`. A foul would be an indirect free kick, never a penalty.

## Change

In the box branch of `_defense_tasks`, return this list and no second body on `x = -half + 1`:

- `cover` at `(-half + 6, 0)`, the middle of the mouth
- `screen`, 2 m toward our goal from the opponent who is not nearest the ball and whose `|y|` is smallest, and only when that point’s x is less than his x
- `press`, 1.5 m toward our goal from the ball, at `min(raw.x(), ball.x() - 1.5)`, with the `-half + 10` floor removed
- `near` last, one post, `y = ±6` on the ball’s side of the goal

`_roles` already keeps a single interceptor and slices `tasks[:n]`, so the three who remain take cover, the cutback, and a goal-side press. The post is the one that drops. `_follow` already turns a `press` job into `Action.intercept` when the ball is loose and `self_reach_steps <= opp + 3`. These two points stay `go_to_point` jobs. Only `plan["chaser"]` intercepts.

At c126 that screen is their 4, the player who receives at 157 and shoots. At c538 it is their 3 at `(−33.6, −0.7)`, the player who shoots at 555. At c993 the shooter is the carrier, so the screen lands on their 4 and the goal-side press is the task on the ball.

Failure mode: everyone chasing. If the screen opponent is within about 4 m of the carrier, screen, press, and the interceptor stand in one pocket and the post is empty. Leave `_tackle` where it is. Dropping `need` or setting `foul=True` so that pocket “wins the ball” is a foul, and this match has none.

## Not copied

`2026-10-21_19-17-10_HELIOS_vs_STILL`, Helios 9–0. At c126 their 3, 4, and 5 are at `x = 39.1`, `34.0`, and `36.1` with the ball at `(49.96, −3.78)`. At c252 those three are inside `x = 29` to `37`. The side that does not move is still on the kickoff marks. That is the arrival we fail to stop: three players in the box, then a pass with negative progress. Nothing here copies that run or a Helios action.

## Applied

Round 2 uses this box branch. The 0–5 match `2026-10-21_19-45-40_MINE_vs_FULL` still had unum 2 at `x` −31.5 and no shot of our own. The non-box cover, 16 m behind the ball and never higher than −12, is unchanged.
