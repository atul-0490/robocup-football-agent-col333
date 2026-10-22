# Positioning

**Score.** Stamp `2026-10-21_19-17-09_MINE_vs_FULL`: Helios (FULL, left) 6, Agent1 (MINE, right) 1. Helios had 73 touches, 23 passes, 7 shots and 6 goals. The shots that scored left their team frame at x = 36.3, 38.8, 41.7, 45.1, 36.9 and 37.5. Ours was the one shot, unum 3 at team-frame (37.9, 2.2) on cycle 1095.

**Decision.** 4 is not wide enough. 5 is too deep for a centre-forward and stands in Helios's central lane. The rest defence is too deep, and it goes flat on the goal line once the ball is inside x = -18. Several field players leave the block on the same cycles. The change that matches the goals is in `_defense_tasks`: drop the goal-mouth candidates unless `_incoming` already sees a shot.

Player coordinates below are team frame (own goal x = -52.5). On samples, the printed ball is the rcg absolute ball, because MINE is the right side. MINE's team-frame ball is that point negated. Helios, on the left, already matches the absolute ball.

## Mean shape

With the ball:

| unum | MINE vs Helios, n=275 | Helios vs MINE, n=732 | Helios vs STILL, n=555 | MINE vs SIMPLE, n=869 |
| --- | --- | --- | --- | --- |
| 2 | -11.4, -2.0 | -9.3, -6.4 | -5.4, -11.1 | -5.3, -3.5 |
| 3 | 8.0, -7.4 | 11.5, -8.2 | 21.0, -16.3 | 26.4, -12.7 |
| 4 | 2.5, 1.6 | 11.1, 11.9 | 22.5, 3.7 | 25.9, 0.2 |
| 5 | 8.8, -2.8 | 21.1, 1.7 | 26.1, -9.7 | 25.2, -4.1 |
| span of 3 to 4 in y | 9.0 | 20.1 | 20.0 | 12.9 |

Without the ball:

| unum | MINE vs Helios, n=732 | Helios vs MINE, n=275 | Helios vs STILL, n=411 | MINE vs SIMPLE, n=262 |
| --- | --- | --- | --- | --- |
| 2 | -31.7, -0.4 | -16.9, -2.2 | -8.9, -10.7 | -10.6, -4.1 |
| 3 | -11.2, -9.5 | -8.7, -5.8 | 2.4, -14.3 | 1.6, -12.8 |
| 4 | -20.0, 1.4 | -9.6, 12.3 | 2.5, 4.7 | 6.9, -0.5 |
| 5 | -16.1, 2.8 | -4.3, 2.0 | 3.5, -2.6 | -2.9, -4.8 |
| span of 3 to 4 in y | 10.9 | 18.1 | 19.0 | 12.3 |

Bin-centre of the ball while that team has it: Helios +19.8 (so about -19.8 in our frame), MINE +11.7. Against STILL, Helios's ball-bin centre is +29.9 and the attack samples sit on the left (mean ball y -11.9). Against SIMPLE, our ball-bin centre is +28.8.

At the first sample, c46, both teams are still on the kick-off slots. Our 3 is at y = -7.8 and our 4 at y = 8.0 (span 15.8). Helios's 3 is at y = -6.7 and 4 at y = 6.7 (span 13.4). We start wider on the right than they do, and the means above are where the jobs take us.

## 4 is not wide enough. 3 is, against this Helios.

Stamp `2026-10-21_19-17-09_MINE_vs_FULL`. With the ball, our 3 averages y = -7.4, within a metre of Helios's 3 against us (y = -8.2). Our 4 averages y = 1.6 and x = 2.5. Helios's 4 averages y = 11.9 and x = 11.1. The pair spans 9.0m against their 20.1m.

Without the ball the same split holds. The mean of our 3, (-11.2, -9.5), is 2.4m from the mean of Helios's attacking 4 mirrored into our frame, (-11.1, -11.9). Those two averages share a pocket. The mean of our 4, (-20.0, 1.4), is 10.9m from the mean of their attacking 3 mirrored to (-11.5, 8.2), and 8.5m deeper. Their 3 scored four of the six goals (shots at cycles 396, 555, 1306, 1491).

Against a standing side the right mid still collapses. Stamp `2026-10-21_19-17-09_MINE_vs_SIMPLE`, our 4 with the ball averages y = 0.2 while 3 is at y = -12.7 (span 12.9). On c1283 the ball is at absolute (47.5, -25.7), 3 is on it at y = -27.7, and 4 is at (46.7, 0.2) with 5 at y = -1.3. Stamp `2026-10-21_19-17-10_HELIOS_vs_STILL`: their 4 also tucks (mean y = 3.7) because the ball stays on the left, but their 3 goes to y = -16.3 and the span stays 20.0. Ours does not.

On c252 against Helios the ball in our frame is (28.4, -25.9). 3 is on it at (26.5, -23.4), 2.3m from their 4. 4 is at (14.5, -5.9), same side as the ball, 5.1m from their 5. On c1371 the ball is (4.9, -1.2), 3 is at y = -5.1 (nearest opponent 4.5m) and 4 is at y = 3.9 (nearest 2.7m). Span 9.0.

`_attack_jobs` ignores the unum. It gives safety to the smallest x, run to the largest x, and one shared `_link_point` to whoever is left. `_run_point` only tries y in {0, ±2, ±4, ±8} and adds `abs(y) * 0.08`, so the advanced player is pulled into the centre. `_link_point` returns y = 0 when `ball.x() > 26` and `abs(ball.y()) > 12`, which is exactly c252 and c1283. `_safety_point` clamps y to ±8. Nothing in those three points holds unum 4 on positive y.

**Change.** In `_attack_jobs`, if unum 4 is free and unum 5 is free, give 5 the run and 4 the link. In `_link_point`, take that unum. Drop the early return that places the spare player at y = 0. If the link player is 4 and `ball.y() < 4`, set the link y to at least +12 (clamp at the pitch). If the link player is 3 and `ball.y() > -4`, set it to at most -12. Leave the run's x at `offside_line_x - 1.15`.

**Failure mode.** A pass to y = +12 is longer than the passes we complete against Helios (mean length 10.3, four `pass-drop`s, five turnovers). 4 holds the right while their press is on the ball, the ball-side is a man short, and the link is the player their 3 can step onto. Against SIMPLE the same point is reachable (mean pass length 34.4), so the failure shows up against Helios, where the extra width is most needed.

## 5 is too deep, and the space he is allowed is Helios's 5

Same 275 cycles. Our 5 averages (8.8, -2.8). Helios's 5, attacking us, averages (21.1, 1.7), 12.3m higher. Against SIMPLE our 5 averages x = 25.2, and against STILL their 5 averages x = 26.1, so the role can play on the last line when the opponent lets it.

Helios's rest defence on those 275 cycles, mirrored into our frame: 2 at (16.9, 2.2), 4 at (9.6, -12.3), 3 at (8.7, 5.8), 5 at (4.3, -2.0). The last man is their 2. The next is about x = 9.6. `_run_point` sets the runner's x to `offside_line_x - 1.15`. The next line, `max` with `ball.x() + 8`, cannot clear that cap, so it does not move him. That cap lands on our 5's mean x of 8.8. The mean of their rest 5 and the mean of our 5 are 4.6m apart, in the same y. He is as high as their line allows, and that average spot is the same lane as their rest 5.

Cycles: c1371, our 5 is at (4.2, -1.5), level with the ball at x = 4.9, 6.5m from their 5 at (4.2, 5.0). c252, he reaches (23.7, 4.6) because their line has dropped, and the nearest opponent is still 5.8m (their 3 at (25.1, -1.0)). The shot we scored was 3's, not 5's.

**Change.** In `_run_point`, keep the offside cap. Add y = ±14 and ±18 to the search, and drop the `abs(y) * 0.08` term, so a central y that is inside 8m of an opponent loses to an open wider y. Do not set his x to 21. Against this rest defence that x is past the second defender.

**Failure mode.** The runner at |y| = 18 is outside a 10m pass. The carrier keeps the ball (29 touches, 5 turnovers) and the central lane their 5 already stands in is empty when the ball is lost. Doing this together with the wide link above empties the box the current y = 0 branch was written to fill.

## The rest defence is too deep, and flat only after x = -18

Stamp `2026-10-21_19-17-09_MINE_vs_FULL`, the 732 cycles Helios has the ball. Our 2 averages x = -31.7. The ball-bin centre on those cycles is about -19.8 in our frame, so 2 is about 12m goal-side of the ball. On the 275 cycles we have the ball, Helios's 2 averages x = -16.9 against a ball-bin centre of about -11.7 in their frame, about 5m goal-side. Our centre-back sits more than twice as far behind the ball.

The 732-cycle block is not one flat line. From 2 at x = -31.7 to 3 at x = -11.2 is 20.5m. Helios's four field players without the ball sit between x = -16.9 and x = -4.3. What is flat is the channel: our 2, 4 and 5 have y in [-0.4, 2.8], a 3.2m band, while their 4 without the ball holds y = 12.3.

The flat line is the other branch. `_defense_tasks`, when `_incoming` is set or `ball.x() < -18`, puts near and far on the same x, `-pitch_half_length + 1`, at y = ±6, and cover on `-pitch_half_length + 6` with y clamped to ±5. Otherwise `cover_x = min(ball.x() - 16, -12)`, so the line can never step above x = -12 even when the ball is in their half. `far` is only created on the goal-mouth branch, and it was noted 429 times. That is 429/732 of their possession, and near was noted 430 times, so the two posts are filled together.

Cycle 993 is their shot (unum 5, absolute ball (45.05, -10.12), our frame (-45.1, 10.1)), and it is a goal by cycle 999. Our 3 is at (-51.4, -5.9), our 4 at (-51.3, 6.0), our 2 at (-46.1, 5.0). Those are the near, far and cover points to a few tenths. 5 is at (-39.5, 10.9), 4.3m from their 5, not on the ball. The posts are manned and the shot, 7.5m from the goal line, still scores.

**Change.** In `_defense_tasks`, return near and far on the goal mouth only when `_incoming` is not None. Otherwise set `cover_x = ball.x() - 8` (goal-side, clamped to the pitch), not `min(ball.x() - 16, -12)`. Put screen on the ball's y and the spare player on the opposite sign with `|y| >= 12`, at that same `cover_x`, so 4's side is not pulled into `|y| <= 7`.

**Failure mode.** A ball played in behind that line is not seen by `_incoming` until it is already travelling at the posts (`vx` must be under -0.08 and the crossing y inside the posts). Their passes average 16.7m long and only 1.3m of forward progress, so the usual pass is square, but one of those long ones over a line at `ball.x() - 8` leaves the keeper as the only player on the line. The current mouth does not stop the shot either (cycle 993), which is the trade.

## Several players leave the block on the same cycles

The mouth branch is three jobs at once (cover, near, far), and press is the fourth when four players are free. `_roles` also peels the highest player onto `_run_point` whenever we are not attacking and `ball.x() >= -15`. Attacking is forced off when we do not have a kickable teammate and `ball.x() < 8`, so Helios can walk the ball and still draw the outlet. `_go` treats cover, press, run, screen, near and far as urgent, so whichever job is live, that player dashes. `_stick` only keeps a job for three cycles, so a 20m gap is the distance between the two targets, not a label that stayed on. Run was noted 556 times and safety 209 times. If each safety note is the attack pair, the other 347 run notes are the outlet. The outlet is assigned when the ball is above x = -15, and the mouth when it is below x = -18, so one player leaves toward their line and the others then dash to the goal.

Cycle 538, 17 cycles before their unum 3 shoots from absolute (41.73, -0.68) and scores (restart 562). Our ball is (-39.9, -9.9). 2 is on the cover point at (-46.2, -4.9). 5 is on the same x at (-46.4, 4.2). 4 is at (-22.9, -5.5), 17m ahead of the ball. Two players are on one metre of the box and one has not come back. Cycle 993, above, is the other shape of the same jobs: 2, 3 and 4 have all arrived on the mouth together.

Cycle 1451, ball in our frame (-27.2, -31.0), which is already below the outlet cutoff. 5 is still at x = 1.6, 29m ahead of the ball, 2 is at x = -38, and their 5 is on the ball. The outlet is off on this cycle. 5 is still in the other half from the run that was assigned while the ball was higher.

**Change.** In `_roles`, create the outlet only when `ball.x() >= 8`. Under that, the highest player stays in the `_defense_tasks` line instead of taking `_run_point`. One player may still press. The other three share the line from the previous finding.

**Failure mode.** A clearance then has no forward left upfield. The next pass out is into 4 at y = 1.6, which is the narrow shape above, and Helios's 5, who rests at our-frame x = 4.3, is the free man behind the clearance. We already play that pass: 11 passes, mean progress 3.9.

## Not taken from Helios

Helios writes no decision trace in `2026-10-21_19-17-10_HELIOS_vs_STILL`. Their positions are the measuring stick, not a template. I did not copy `src/formations/4-3-3-helios-base/`, and I did not hardcode their means (4 at y = 12.3, 5 at x = 21) as slots. `Tools.home_position` stays the error fallback in `off_ball`. Off-ball movement stays a job point plus `_go`. It does not enter `Q(a)`.
