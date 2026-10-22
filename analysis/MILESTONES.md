# Milestones

The loop stops only when the same `Agent1` beats Helios in more than 10 of 12 matches. A win is more goals for MINE. A draw is not a win. Everything else is a round, not an ending.

## Baseline, round 0

Replays `2026-10-21_19-17-09_MINE_vs_SIMPLE`, `2026-10-21_19-17-09_MINE_vs_FULL`, `2026-10-21_19-17-10_HELIOS_vs_STILL`.

| Match | Result |
|---|---|
| Agent1 vs Agent2 | 5–0 |
| Agent1 vs Helios | 1–6 |
| Helios vs Agent2 | 9–0 |

Helios block: empty. Wins in the last same-build block: 0 of 0.

What the summaries showed:

- Against Helios, our completed passes averaged 10.3 m and +3.9 m, with 5 turnovers. Against Agent2 the same search averaged 34 m. `_lane_taken` at 2.1 m drops the forward ball while Helios stands on it. Cycles 52 and 219.
- The one goal against Helios left at team-frame `(37.9, 2.2)`, cycle 1094, in the net at 1104. Helios scores from about `x` 35 to 45. We are on the ball in that pocket once.
- With the ball, our 3, 4, and 5 sat near `x` 2 to 9. Helios’s 5 sat near `x` 21, with 3 and 4 wide. Stamina of 3, 4, and 5 fell to 1105–2446 because almost every role dashed at power 100.
- `game-api.md` was corrected from the code. The note is `analysis/notes/api-audit.md`. Home slots for uniforms 3, 4, and 5 are the rectangle slots 7, 8, and 11. A ball behind the body is a missed tackle.

Positioning and defence analysts produced no file. Their questions are folded into the round 1 patch instead of holding the loop.

## Round 1 patch

`src/student/agent.py` only.

- `_lane_taken` gap 2.1 → 1.2, so a forward pass stays in the search. Failure mode: `kick_rand` 0.1 can put the ball on a body the race sampler skipped.
- `_finish_from` accepts only `x ≥ half - 18` and `|y| ≤ 14`, with keeper lateness `need ≥ cycles`. `_v_have` pays 0.45 instead of 0.16. Failure mode: a pass the keeper collects in the box.
- A loose ball we win by more than a cycle, above `x = -8`, stays an attack.
- The runner may choose `y` of ±12. Sprint power is for the press, the run, and a cover or line player only when the ball is already in our half. Other running is 70 or less once stamina is under 0.55.

Not in this patch: a new defensive line. Round 2 measures whether we still concede from their `x` 35–45, and whether stamina stays above about 3000.

## Round 1 result

Replays `2026-10-21_19-42-56_MINE_vs_SIMPLE` and `2026-10-21_19-42-56_MINE_vs_FULL`. MINE was the right side in both.

| Match | Before | After |
|---|---|---|
| Agent2 | 5–0 | 1–0 |
| Helios | 1–6 | 0–5 |

Still a win against Agent2, so the loop continues. Not a Helios win, so the block of 12 does not start. Helios wins of this build: 0.

Against Agent2 the front three did reach `x` ≈ 27, and stamina minima rose to 3320–4809. They then held 688 times. `_basics` treats a hold as value 0.9 once the nearest opponent is 7 m away and the ball is above `x` 0, so three players standing on the same spot never shot. Two offsides, cycles 1094 and 1365. One goal, cycle 1199.

Against Helios: 0 shots, 7 turnovers, a back-pass at cycle 418, a foul by us at 553. With the ball, 3, 4, and 5 were still at `x` ≈ 0. Without it, unum 2 was at −33. Unum 3’s stamina still fell to 1106. The rest line was not moved, and it still was not.

## Round 1 correction

Same file, before the next match.

- No hold once the ball is at `x ≥ 18`. A hold there was outscoring the shot.
- The link no longer prefers the centre when both sides are equally empty, and it is pushed to `|y| = 12` when it would stand on the runner. The clump at one point was blocking the shot lane.

## Round 1 correction result

Replays `2026-10-21_19-45-40_MINE_vs_SIMPLE` and `2026-10-21_19-45-40_MINE_vs_FULL`.

| Match | Result |
|---|---|
| Agent2 | 9–0, 9 shots, 0 turnovers |
| Helios | 0–5, 0 shots, 5 turnovers |

The stationary team is solved for now: passes averaged 32 m and +10 m, and 3 and 4 were 12 m apart in y. Helios is not. With the ball our 3, 4, and 5 still averaged `x` about 0. Without it, unum 2 was at −31. Helios scored five times from their usual pocket and turned the ball over twice. We fouled at cycles 876 and 1100. The block of 12 has not started. Helios wins of this build: 0 of 0.

Next patch is the rest line and the press, not another hold tweak. The shot pocket is still never reached against Helios.

## Round 2 patch

[Defence](0a18ef71-1cea-4646-9a21-96641c2598ed) restored in `analysis/notes/defence.md`. On the baseline goals the nearest field player was upfield of the carrier, because `press` was floored at `-half + 10` (−42.5). Cycles 126 and 993.

In the box branch of `_defense_tasks` only: cover stays in the centre of the mouth, one player stands 2 m goal-side of the free opponent nearest `y = 0`, and the press is 1.5 m goal-side of the ball with that floor removed. One interceptor. The post on the far side is the task that drops. Failure mode: screen, press, and the chaser all stand on a receiver who is already next to the ball.

## Round 2 result

Replays `2026-10-21_19-49-32_MINE_vs_SIMPLE` and `2026-10-21_19-49-32_MINE_vs_FULL`. MINE was the left side against Helios.

| Match | Result |
|---|---|
| Agent2 | 8–0 |
| Helios | 0–5, 0 shots, 4 turnovers |

Not a Helios win. The block of 12 stays empty. With the ball, 5 reached `x` 8.9, still short of the pocket. Without the ball, unum 2 was at −28.9, unum 4 at −15.4, unum 5 at −8.9, and unum 3 at +1.5. The outlet is standing in their half while the other three do not form a line in front of the shot. Helios still scored five, and fouled twice; we fouled once, at cycle 1059. The box press was not enough. The next round has to move the three who are not the outlet, before the ball reaches `x` −18.

## Round 3 patch

[Positioning](7d8ed3c0-ac6c-4fe8-ab46-f11d211eb334). Cycles 993 and 538 on the baseline. At 993 the cover and both posts are manned and the shot from 7.5 m still scores. At 538, 2 and 5 share `x` ≈ −46 while 4 is 17 m ahead of the ball.

`_defense_tasks` now puts a player on the goal mouth only when `_incoming` already sees a shot. Otherwise the line is `ball.x() - 8`, one x, screen on the ball’s y and the spare player on the other side at `|y| = 12`. The outlet in `_roles` is only created when `ball.x() >= 8`, so a walk into our half does not leave the highest player in theirs. Failure mode: a ball over that line, which `_incoming` does not see until it is already going in, leaves the keeper alone on the posts.

## Round 3 result

Replays `2026-10-21_19-53-20_MINE_vs_SIMPLE` and `2026-10-21_19-53-20_MINE_vs_FULL`. Helios was on the left.

| Match | Result |
|---|---|
| Agent2 | 8–0 |
| Helios | 0–4 |

One fewer goal than 0–5. Still not a win, so the block of 12 does not start. Without the ball the four are finally a group: unum 2 at −27.8, 3 at −19.8, 4 at −15.1, 5 at −14.3. Nobody is left at `x` +1. Their y span is about 3 m, not 12. With the ball, 3, 4, and 5 are back at `x` ≈ 0, and we still do not shoot. Helios scored 4 from 4 shots and turned the ball over twice. We fouled at cycle 355. The next patch has to move the ball into the shot pocket while this line stays.

## Round 4 patch

The 0–4 trace never leaves the halfway line. From team-frame `x` ≈ 0, #4 passes to `x` 6–11 and then drops it (`why=value` at cycles 504, 717, 1334). The runner was not ahead of the ball, and stamina of #4 fell to 1794 because cover sprinted whenever the ball was below `x` 5.

`_run_point` now stops 14 m in front of the ball, not on the offside line 40 m away. The outlet exists once the ball is above `x` −18, so someone is already there when we win it. `_outlet` still searches under pressure, down to 1.6 m. Cover, screen, and the line jog unless the ball is below `x` −28. Press and the runner still sprint. Failure mode: the outlet is 14 m upfield of a ball at `x` −18 and does not get back if the pass is over him.

## Round 4 result

`2026-10-21_19-58-41`. Agent2 0–4 MINE. Helios 7–0 MINE. Both worse than the line (8–0 and 4–0).

Against Helios the outlet is stranded: at cycle 126 the ball is in our box and #4 is at team-frame −34, and at cycle 682 #3 is at +7 while the ball is in our half. Seven shots, seven goals, nine of our turnovers, still zero shots. Passes from `x` ≈ 0 still aim at `x` 1–11 and drop on `why=value`. Stamina did recover (#4 3527, was 1794) because the line jogged, and that jog is part of why the goals went in.

`analysis/notes/physics.md` and `analysis/notes/search.md` are in. The dash constants are close enough. A 3- or 4-cycle aim still rolls 25–40 m after the point, and Helios takes that roll. The search note’s retreat-under-pressure change is not in this patch.

## Round 5 patch

The line sprints again when the ball is below `x` 5, and the outlet waits until the ball is above `x` 8. The runner stops 18 m ahead of the ball, inside a pass, and moves into the pocket once the ball does. `_arrive` no longer takes the earliest legal kick. It takes the fastest kick the receiver can meet whose speed at the point is at most 1.1. The command is still `Action.kick` to that point. Failure mode: a slower ball spends more cycles in the lane, the race rejects it, and the carrier dribbles into the same press.

## Round 5 result

`2026-10-21_20-05-02`. MINE 6–0 SIMPLE. MINE 0–6 FULL. Agent2 is fine: a pass to `x` 21 in 11 cycles becomes the shot at cycle 101. Helios still has zero turnovers. Our kickoff pass does arrive. At cycle 64, #5 is on the ball at `(9.7, 4.9)` and the search is empty, so the fallback is `clear`. The ball leaves at 2.8 m/s and their keeper catches it at `x` 40.8, cycle 80, which is `free_kick_r`.

## Round 6 patch

A clear above `x` −18 is that keeper catch. The empty search now holds a moving ball and dribbles a stopped one. With an opponent inside 2.2 m, a pass behind the carrier is allowed into Q. Dribbles are considered down to 1.15 m. Failure mode: the hold does not kill the ball, and the next cycle clears it anyway. The clear below `x` −18 is unchanged.

## Round 6 result

`2026-10-21_20-10-33`. SIMPLE 0–6 MINE. FULL 4–0 MINE. Back to the best Helios score, and Helios now turns the ball over twice. The new back-pass is the kickoff: #4 at `x` ≈ 0 passes to `x` −2 (cycles 242, 690, 802, 1056) and is tackled. #5’s pass to `x` 13 (cycles 245 and 805) runs away to `y` −9 with nobody on it. #3’s stamina ends at 628 because press sprints for the whole half.

## Round 7 patch

The behind-the-ball pass is out of Q again. Press sprints only inside 16 m and only with stamina above 0.40 of max. Cover still sprints while the ball is below `x` 5, until stamina is below 0.30. The hold on a moving ball above `x` −18 stays. Failure mode: the presser jogs until the ball is close, and Helios walks past them.

## Round 7 result

`2026-10-21_20-13-11`. SIMPLE 0–6 MINE. FULL 5–0 MINE. Stamina holds (#3 ends at 2355, not 628). We have the ball for 403 cycles and the passes gain 7.3 m. At cycle 1056 #4 is at `(27.8, −0.9)` and calls a shot, `q` 0.58, one step toward `(52.5, −6.2)`. The ball was already moving across the face at 1.4 m/s, so the one step leaves at 0.98 m/s and dies at `x` 34. Helios takes it.

## Round 8 patch

A shot with the nearest opponent outside 2 m uses `Action.kick` at arrive 1, which is maximum power and may take the extra touches to reach it. Inside 2 m it is still one step. Press stays on the round 7 rule. Failure mode: the three-cycle wind-up is tackled before the ball leaves.

## Round 8 result

`2026-10-21_20-16-30`. SIMPLE 0–7 MINE. FULL 5–0 MINE. No shot was taken. Stamina stays above 2000. Passes still gain about 8 m, and two of them are dropped on the next cycle for `why=value` (cycles 182 and 357) before the kick has left the foot. We also foul at 378 and 447.

## Round 9 patch

A committed pass that is still legal is kept for its three cycles. `_commit_problem` still drops it for the lane, the race, offside, or the keeper. It is no longer dropped because a different candidate looks better for one cycle. Failure mode: a shot that opens during those three cycles is ignored.

## Round 9 result

`2026-10-21_20-18-56`. SIMPLE 0–6 MINE. MINE 0–5 FULL. No `pass-drop`. One shot, cycle 105, #4 at `(34.0, 2.3)`, `q` 0.72, nearest opponent 0.7 m. The ball was already going back at 1.15 m/s, so the one step left it going back and Helios cleared it. #3 ends at stamina 754.

## Round 10 patch

If the nearest opponent is inside 2 m and the ball is not already moving toward the goal, the shot is dropped and the next candidate is played. A shot with room still uses the powered kick. Failure mode: the next candidate is a pass into the marker who was 0.7 m away.

## Round 10 result

`2026-10-21_20-21-51`. MINE 7–0 SIMPLE. FULL 6–0 MINE. No shot. At cycle 1358 #3, ball `(−29.7, −5.8)`, passes to `x` −37.8. That is a back-pass, Helios takes the indirect, and the goal is cycle 1364. Stamina stays above 2300.

## Round 11 patch

`_keeper_pass` rejects a backward ball into the penalty area, not only inside `x` −42.5. Failure mode: a clearance from `x` −30 that would have run out for a goal kick is now refused, and the carrier is tackled.

## Round 12 patch

`2026-10-21_20-23-59` is foul-charge on the tackle cycle, four times: 223 #4, 258 #3, 410 #4, 1287 #4. Each expected value is 0.11–0.13, and the player is upfield of the ball. Tackles that were not called had expected value 0.18 or more. Outside the box the tackle now needs expected value above 0.16. Inside the box the floor stays 0.02. Failure mode: a reachable ball just outside the box is left, and Helios walks it in.

## Round 12 result

`2026-10-21_20-30-22`. SIMPLE 0–5 MINE. MINE 0–5 FULL. One foul, at cycle 1046, and it becomes a goal kick rather than a goal. The five goals are not from those free kicks. Every kickoff is the same: #4 passes (cycles 57, 276, 580, 925, 1254, 1464) and, when the ball has left the kickable radius but is still inside 1.8 m, #4 tackles it. The ball then runs to about `x` 39. The 12-match block has not started.

## Round 13 patch

A tackle is refused while a pass commit is still live and the ball is moving upfield faster than 0.3 m/s. Failure mode: an opponent reaches that ball inside the commit window and we do not tackle them.

## Round 13 result

`2026-10-21_20-35-56`. SIMPLE 0–6 MINE. MINE 0–5 FULL. Passes 9, mean progress 6.6, stamina all above 2300, still no shot. The guard missed the kickoffs because the pass went sideways: cycles 52 and 561 target `x` −2.1, cycles 1175 and 1399 target `x` 0, and the next cycle is a tackle. The ball’s `vx` is about 0, so the 0.3 check does not fire. One foul, cycle 853, then a goal at 881. The 12-match block has not started.

## Round 14 patch

Any live pass commit blocks a tackle, whatever the ball’s `vx`. A ball already moving upfield, with us behind it, is not a tackle either. Above `x` −22 a pass target more than 0.5 m behind the ball is refused. Failure mode: the forward lane is closed and the carrier dribbles into the marker, and a ball won inside the commit window is not tackled by the passer.

## Round 14 result

`2026-10-21_20-38-37`. SIMPLE 0–7 MINE. FULL 3–0 MINE. Best Helios score of the loop. Pass progress 7.0, possession 338 cycles, and #4 reaches a shot at `(40.7, −4.1)` with `q` 0.89. The ball is coming back, the first touch only reaches `x` 44.7, and Helios clears it. #5 then tackles six times at `x` −37 and the keeper’s touch is a back-pass (cycle 1388). One foul by us, cycle 1180, and the goal is 1256. #3 ends at stamina 1167. The 12-match block has not started.

## Round 15 patch

A shot is dropped when the ball is not already going toward the goal and the first opponent reaches it within 3 cycles. A tackle inside the penalty area is refused, apart from a shot that is already going in. Failure mode: a slow ball in the box with a free angle is passed, and an attacker on the edge of the six-yard box is not tackled.

## Round 15 result

`2026-10-21_20-41-50`. MINE 5–0 SIMPLE. FULL 6–0 MINE. Helios scores 6 shots from 6. Tackle notes fall from 13 to 2. The penalty-area ban is the change that lines up with that. The shot filter stays: Agent2 still scores 5 from 7 shots. The 12-match block has not started.

## Round 16 patch

The tackle refuse goes back to the six-yard box, `x` under −43.5. The shot filter stays. Failure mode: a tackle at `x` −37 is collected by the keeper and called a back-pass.

## Round 16 result

`2026-10-21_20-46-51`. SIMPLE 0–5 MINE. FULL 5–0 MINE. No foul by us and no back-pass. Possession 330 cycles, and 102 of those are at `x` ≥ 40. One shot, cycle 470, #4 at `(43.7, −5.4)`, `q` 0.89. The ball is coming back and across; the kick leaves along `x` 44 and runs out at `y` 26. The 12-match block has not started.

## Round 17 patch

A shot is one touch at the angle `kick_rate` can actually put through the posts. The smart kick is only used when that touch cannot reach and the ball is not sliding across the face. Failure mode: the one touch that reaches is slow, and the keeper gathers it.

## Round 17 result

`2026-10-21_21-01-57`. MINE 4–0 SIMPLE. MINE 0–6 FULL. Against Agent2 the shot leaves at about 2.3 m/s toward the goal (cycle 102, angle 13, from `x` 35). Against Helios there is no shot. The ball never passes `x` 10, six passes average −1.2, and Helios score all six of their shots. The 12-match block has not started.

## Round 18 patch

The kickoff pass reaches `x` 10. The teammate in that lane is at `x` 3 because a link jogs, and at cycle 64 he is sent back to cover. A ball moving toward their goal, with nobody kickable, stays an attack. The link sprints when his point is more than 4 m ahead and stamina is above 0.40. Failure mode: he sprints onto a pass Helios has already read, and the cover is one cycle late when that ball is turned.

## Round 18 result

`2026-10-21_21-10-30`. MINE 4–0 SIMPLE. MINE 0–5 FULL. The kickoff pass is to `x` 14.5, and #3 dribbles it at `x` 16. Possession 397 cycles, pass progress 7.1, stamina all above 2300. No shot. At cycle 78 the dribble on the wing, `q` 0, sends the ball from `y` −12 out of play. The 12-match block has not started.

## Round 19 patch

On the wing, `|y| > 10`, a dribble is replaced by a 6-cycle kick 5 m forward and in toward `y` 0.6 times the current `y`. The dodge on `Action.dribble` is what put the ball out. Failure mode: that kick is straight at the marker who was forcing the dodge.

## Round 19 result

`2026-10-21_21-17-27` does not count. The edit deleted `_clamp`, so no player completed a decision: SIMPLE 0–0 MINE and FULL 8–0 MINE. Restored, then `2026-10-21_21-18-57`: SIMPLE 0–5 MINE, FULL 6–0 MINE. Pass progress 13.6 on 7 passes, possession 254 cycles, no shot. The kick-in at cycle 122 is a ball at `y` −28 in our half, not the wing dribble. #5 ends at stamina 1062. The 12-match block has not started.

## Round 20 patch

#5's stamina drop is an intercept, not the link sprint. From cycle 590 the opponent already has the ball (`opp` 0) and #5 still dashes from `x` −12 to `x` −44. Removing that intercept entirely was played once and Helios scored 7. The intercept stays. It stops when stamina is under 0.25, the ball is behind `x` −15, and the opponent reach is 0 or 1. The wing kick and the shot aim stay. Failure mode: a tired defender lets a ball in our half run to the keeper.

## Round 20 result

Removing the intercept was `2026-10-21_21-26-23`: MINE 5–0 SIMPLE, FULL 7–0 MINE. That version is not the one kept. With the stamina stop, `2026-10-21_21-28-02`: MINE 1–0 SIMPLE, FULL 2–0 MINE. Best Helios score of the loop. Helios took 3 shots and scored 2. Our stamina stays above 1600 (#5 at 2134). With the ball our outfield is at `x` −27, two passes, no shot. Against Agent2, four shots and one goal, with several offsides. The 12-match block has not started.

## Round 21 patch

One player stays on the run point whenever we are not attacking and the ball is outside the box, not only once the ball has crossed `x` 8. The run point is still at most 18 m ahead of the ball. The tired chase, the wing kick, and the shot aim stay. Failure mode: that player is the one who should have been on the six-yard line, and a shot from `x` −20 scores.

## Round 21 result

`2026-10-21_21-34-56`. MINE 3–0 SIMPLE. MINE 0–5 FULL. The outfield did come out: with the ball they sit at `x` −5 to −11 instead of −27, and pass progress is 4.4. Helios scores 5 from 7 shots. No shot from us, and the ball barely reaches `x` 20. The outlet line is back to `x` 8. The 2–0 block stays the best Helios result. The 12-match block has not started.

## Round 22 patch

When every pass has failed and the ball is behind `x` −18, kick to the furthest onside teammate who is at least 8 m ahead instead of clearing to the sideline. At cycle 894 of the 2–0 match that teammate is at `x` −25 while the ball is cleared from `x` −37. The tired chase, the wing kick, the shot aim, and the outlet at `x` 8 stay. Failure mode: the lane was empty in the search because an opponent is standing in it, and this kick goes to him.

## Round 22 result

`2026-10-21_21-42-48`. MINE 3–0 SIMPLE. MINE 0–6 FULL. The runner kick played once, at cycle 1250, after five of the six goals. It was dropped for a lost race and kicked again. That race check is now required. Helios scored 6 from 6 shots. Our kickoffs are the repeated loss: #4 receives at `x` −1 with the nearest opponent 9 m away, dribbles while that opponent closes to 4 m, and the ball moves about 2 m. #5's support point flips from `y` 13 to `y` −4 to `y` 12 over ten cycles, so he turns in place. The 2–0 block stays the best Helios result. The 12-match block has not started.

## Round 23 patch

The run point and the link point keep the side they already chose unless the other side is clearly more open. A settled ball above `x` −15 with the nearest opponent beyond 6 m no longer gets the carry bonus that made the kickoff dribble beat every pass. The tired chase, the wing kick, the shot aim, and the outlet at `x` 8 stay. Failure mode: the sticky side is the one Helios is standing on, and the kickoff pass is never played.

## Round 23 result

`2026-10-21_21-52-01`. MINE 5–0 SIMPLE. MINE 0–6 FULL. Pass progress against Helios is 2.75, up from negative, and the kickoff ball reaches `x` 22. The pass at cycle 55 goes to `y` −3.6 while #5 is running to `y` −12, and Helios takes it. The link point still flips side every cycle. Helios scores 6 from 6. No shot from us. The 2–0 block stays the best Helios result. The 12-match block has not started.

## Round 24 patch

Search can now kick to the run point and the link point the receiver is already running toward. The link side stays for 10 cycles once it is chosen. The tired chase, the wing kick, the shot aim, and the outlet at `x` 8 stay. Failure mode: that point is off the passing lane and the kick is the turnover at `x` 22.

## Round 24 result

`2026-10-21_21-55-59`. SIMPLE 0–2 MINE. FULL 5–0 MINE. Helios kicked off. Pass progress is 6.7, and our possession includes 21 cycles at `x` 40. One shot from `x` 36, angle −25, did not score. Kickoffs we do take still play a pass that gains about 3 m while cutting inside (`x` 2.6, `x` 0.0, `x` −0.5) with the opponent 7 m away. A pass to the run point at `y` −12 does happen, at cycle 1160, and is dropped for a lost race. There is a back-pass by us at cycle 177. The 2–0 block stays the best Helios result. The 12-match block has not started.

## Round 25 patch

A pass above `x` −18 with the nearest opponent beyond 4 m has to gain 4 m up the pitch. Cutting inside no longer saves a pass that stays beside the ball. The run-point pass, the link hold, the tired chase, the wing kick, the shot aim, and the outlet at `x` 8 stay. Failure mode: the square pass was the only one on, and the dribble that replaces it is tackled.

## Round 25 result

`2026-10-21_22-00-31`. SIMPLE 0–4 MINE. FULL 6–0 MINE. The kickoff pass goes to `x` 6 instead of `x` 2. Pass progress against Helios is −0.3, possession 271 cycles, no shot, four cycles with the ball at `x` 20. Helios scores 6 from 6. The 2–0 block stays the best Helios result. The 12-match block has not started.

## Round 26 patch

A one-touch shot has to cross the goal line within 10 cycles, and an outfield opponent must not be able to reach the ball on the way. The shot at cycle 1418 of `2026-10-21_21-55-59` was on target from `x` 36 at about 1.4 m/s, which is a 20-cycle roll, and the opponent 2 m away took it. The tired chase, the wing kick, the outlet at `x` 8, the run-point pass, and the 4 m forward gate stay. Failure mode: that slow roll was the only angle through the posts, and the pass we play instead is tackled.

## Round 26 result

`2026-10-21_22-07-12`. SIMPLE 0–3 MINE. FULL 8–0 MINE. We did not shoot. Pass progress is 3.1. Helios scored 8 from 8 shots. The slow-shot gate never came up, so this is not a reason to take it out. The 2–0 block stays the best Helios result. The 12-match block has not started.

## Round 27 patch

On a shot that will cross our goal line, the cover player goes to that crossing y on the line. In `2026-10-21_22-07-12` he stood at `x` −46, `y` 0, and all eight shots passed 3 to 5 m to his side. Nobody else is added to the line. The slow-shot gate, the tired chase, the wing kick, the outlet at `x` 8, the run-point pass, and the 4 m forward gate stay. Failure mode: the predicted y is the near post and the ball bends past him into the other side.

## Round 27 result

`2026-10-21_22-10-44`. MINE 2–0 SIMPLE. FULL 6–0 MINE. Helios took 7 shots and scored 6. The cover player does reach the line: at the first goal he is at `x` −51.5, but the ball’s `y` swings from 3.9 to −5.9 and he is still 3 m off when it crosses. The 2–0 block stays the best Helios result. The 12-match block has not started.

## Round 28 patch

The cover player meets the shot on the path, at the point the deepest teammate can reach before the ball, instead of running to the post after the `y` has already swung. Nobody else is added to the line. The line fallback, the slow-shot gate, the tired chase, the wing kick, the outlet at `x` 8, the run-point pass, and the 4 m forward gate stay. Failure mode: that point is in front of the ball and he is the one who steps into the shot.

## Round 28 result

`2026-10-21_22-14-29`. SIMPLE 0–1 MINE. FULL 4–1 MINE. Helios scored 4 from 5 shots. Our goal is the shot at cycle 1088 from `x` 32, angle 8, which crosses at cycle 1099. Pass progress is 8.0. This is the first goal against Helios in the recent block. They still scored four, so the 2–0 match stays the best result. The 12-match block has not started.

## Round 29 patch

A pass that crosses into the shooting zone, `x` past 16.5 and `|y|` under 14, is worth more than a pass that stops at `x` 11. At cycle 1054 the ball was at `x` 9 with the runner ahead, and the pass that won only reached `x` 11. The shot meet, the slow-shot gate, the tired chase, the wing kick, the outlet at `x` 8, the run-point pass, and the 4 m forward gate stay. Failure mode: that longer pass is the one Helios reads, and the short one was the ball that rolled through for the goal.

## Round 29 result

`2026-10-21_22-18-47`. MINE 4–0 SIMPLE. MINE 0–6 FULL. Pass progress against Helios is 5.2. No shot. Helios scored 6 from 6. The 4–1 match stays the one where we scored, and the 2–0 match stays the best result. The 12-match block has not started.

## Round 30 patch

When the ball is already rolling forward past the runner, above `x` 5, he intercepts it instead of running to a point the ball has passed. At cycle 1054 of the 4–1 match the pass aimed at `x` 11 and the runner was still behind the ball at `x` 25. The shot-zone bonus, the shot meet, the slow-shot gate, the tired chase, the wing kick, the outlet at `x` 8, and the 4 m forward gate stay. Failure mode: he leaves the run and the ball was going to a teammate who was already there.

## Round 30 result

`2026-10-21_22-21-46`. SIMPLE 0–2 MINE. FULL 7–0 MINE. No shot. Pass progress 2.9. Helios scored 7 from 7. The intercept did not put a receiver on the ball in the shooting zone. The 2–0 match stays the best result. The 12-match block has not started.

## Round 31 patch

A kick ahead of ourselves has to be stoppable where the kicker can meet it. The earliest legal speed still has about 2 m/s left and coasts through the shooting zone. That is the pass at cycle 1054, aimed at `x` 11. No extra chase. The shot-zone bonus, the shot meet, the slow-shot gate, the tired chase, the wing kick, the outlet at `x` 8, and the 4 m forward gate stay. Failure mode: the coast was the ball that reached `x` 32, and a stoppable kick never leaves our half.

## Round 31 result

`2026-10-21_22-24-42`. SIMPLE 0–0 MINE. FULL 4–0 MINE. Against Agent2 the pass progress is −3.3 and two shots do not score. Against Helios there is no shot. The stoppable self-kick is reverted. The 2–0 match stays the best result. The 12-match block has not started.

## Round 32 patch

The pass to the runner also tries the points 40% and 70% of the way from where he is to the run point. Those still go through the stoppable pass. The self-push is unchanged. The shot-zone bonus, the shot meet, the slow-shot gate, the tired chase, the wing kick, the outlet at `x` 8, and the 4 m forward gate stay. Failure mode: the shorter point is in a lane Helios is standing in, and the full run was the ball that scored.

## Round 32 result

`2026-10-21_22-27-08`. SIMPLE 0–0 MINE. FULL 5–0 MINE. Against Agent2 there are 7 shots and no goals, and pass progress is about 0. Against Helios pass progress is 6.0 and there is no shot. Helios scored 5 from 7. The 2–0 match stays the best result. The 12-match block has not started.

## Round 33 patch

A shot is timed at the speed this kick can actually give the ball, not at `ball_speed_max`. The shots from `x` 35 left at about 2.3 m/s and the keeper collected them around `x` 49. The self-push, the reachable runner points, the shot-zone bonus, the shot meet, the slow-shot gate, the tired chase, the wing kick, the outlet at `x` 8, and the 4 m forward gate stay. Failure mode: a shot the keeper cannot reach is now rejected because the speed estimate is low, and we dribble into him instead.

## Round 33 result

`2026-10-21_22-30-44`. SIMPLE 0–2 MINE. MINE 0–5 FULL. The two shots against Agent2 both scored. Against Helios there is no shot, pass progress is 5.8, and they scored 5 from 6. The 2–0 match stays the best result. The 12-match block has not started.

## Round 34 patch

On the wing past `x` 28, if every pass has failed, take the one-touch shot when that kick can reach the goal. Otherwise the kick back toward the middle is stoppable, so it does not coast to the keeper. At cycle 285 the ball was at `x` 33, `y` −12, and the old kick ran on to `x` 41 with nobody on it. The self-push is unchanged. Failure mode: the stopped ball sits for Helios, and the coast was the only way into the six-yard box.

## Round 34 result

`2026-10-21_22-34-28`. MINE 1–0 SIMPLE. FULL 5–0 MINE. Pass progress against Helios is 7.2. No shot. Helios scored 5 from 5. Against Agent2, four shots and one goal. The 2–0 match stays the best result. The 12-match block has not started.

## Round 35 patch

Past `x` 28, a moving ball is a one-touch shot when that kick can reach the goal, before it is held. A pass above `x` 22 with an opponent inside 2.5 m has to gain 3 m. At cycle 1312 the ball was at `x` 24 and the pass went to `x` 24. The self-push and the chases stay as they are. Failure mode: the square pass was the way out of the tackle, and the dribble that replaces it is lost.

## Round 35 result

`2026-10-21_22-37-38`. SIMPLE 0–8 MINE. FULL 6–0 MINE. Against Agent2, seven shots and eight goals. Against Helios, one shot, pass progress 8.7, no goal. Helios scored 6 from 6. The 2–0 match stays the best result. The 12-match block has not started.

## Round 36 patch

When the ball is already inside `x` −36 and it is not yet a shot, one player waits on the goal line at the ball’s `y`. The other three stay on the line eight metres behind the ball. A shot meet that is further than he can run before the ball arrives is not used. At cycle 206 he was sent 11 m to the line and moved 2 m. Failure mode: that player was marking the cutback, and the shot from the other side is open.

## Round 36 result

`2026-10-21_22-41-38`. SIMPLE 0–3 MINE. FULL 7–0 MINE. Helios scored 7 from 8 shots. We did not shoot. The player on the goal line before the shot is reverted. The meet point still has to be close enough to reach. The 2–0 match stays the best result. The 12-match block has not started.

## Round 37 patch

The cover player stays eight metres behind the ball. His `y` is on the line from the ball to the goal, not a fifth of the ball’s `y`. A shot from outside the box then meets him on the way. He does not move onto the goal line early, and nobody is pushed up. Failure mode: he steps across the screen and the near-post shot is the free one.

## Round 37 result

`2026-10-21_22-44-14`. MINE 4–0 SIMPLE. MINE 0–7 FULL. Helios took 6 shots and scored 7. We took one shot. Pass progress is 7.3. The 2–0 match stays the best result. The 12-match block has not started.

## Round 38 patch

On those seven goals the cover player was off the ball, by 3 m on one of them and by more than 7 m on the others. A shot no longer cancels the intercept for the player who is already within 5 cycles of the ball. Everyone else stays on their mark. The block is not moved. Failure mode: he steps in, misses, and the mark he left is the open goal.

## Round 38 result

`2026-10-21_22-48-43`. MINE 3–0 SIMPLE. MINE 0–6 FULL. Helios took 8 shots and scored 6. We took one shot. Pass progress is 5.9. Two of their shots did not score. The 2–0 match stays the best result. The 12-match block has not started.

## Round 39 patch

The shot at cycle 874 reached #2 and his clearance put the ball out. The first touch on a shot inside `x` −28 is now that clearance, not a pass. The block is not moved. Failure mode: the clearance is a back-pass to our keeper, and they score from the indirect kick.

## Round 39 result

`2026-10-21_22-54-25`. SIMPLE 0–2 MINE. FULL 6–0 MINE. Helios took 7 shots and scored 6. No back-pass. We did not shoot. The 2–0 match stays the best result. The 12-match block has not started.

## Round 40 patch

Between `x` 0 and `x` 20, a fast kick is aimed 16 m forward and toward the middle, the same coast that reached the shot at `x` 32 in `2026-10-21_22-14-29`. The self-push is not slowed. The block is not moved. Failure mode: Helios is standing on that coast and the short push was the ball we kept.

## Round 40 result

`2026-10-21_22-57-35`. SIMPLE 0–4 MINE. MINE 0–8 FULL. The through kick was played five times, from around `x` 5–12 toward `x` 20–28, and we did not shoot. Helios scored 8 from 8. That kick is reverted. The 2–0 match stays the best result. The 12-match block has not started.

## Round 41 patch

The other turnover in that match is cycle 400. The pass went to `x` 6 and #5, two metres from the ball, kept running to `x` 10. If he is the runner and the ball is within 6 m, he meets it. This is not a longer kick. Failure mode: he stops his run for a ball that was going past him to a teammate.

## Round 41 result

`2026-10-21_23-01-14`. MINE 5–0 SIMPLE. FULL 3–0 MINE. Helios took 3 shots and scored all 3. We did not shoot. Pass progress is 5.8. That is the fewest shots they have had since the 2–0 match, which was also 3 shots. The 2–0 match stays the best result because one of those was saved. The 12-match block has not started.

## Round 42 patch

On the saved shot in the 2–0 match, #2 stayed at `x` −48 until the ball reached his feet. On the three goals in `2026-10-21_23-01-14` the nearest player stepped in from about 5 m and the ball ran past him. A shot now pulls him off his mark only when he is within 2 cycles of the ball. The block is not moved. Failure mode: he stays on the mark and the ball passes 3 m to his side.

## Round 42 result

`2026-10-21_23-04-42`. MINE 1–0 SIMPLE. FULL 5–0 MINE. Helios took 5 shots and scored 5. Holding the step-in until 2 cycles is reverted. The 5-cycle step-in stays, because that version held them to 3 shots. The 2–0 match stays the best result. The 12-match block has not started.

## Round 43 patch

The saved shot at cycle 252 was a pass from `x` −48 to `x` −38, not a clearance. The first touch on a shot is no longer forced to clear, so that pass can be chosen again. The 5-cycle step-in stays. The block is not moved. Failure mode: the pass goes back into the shot and the clearance was what put the ball out.

## Round 43 result

`2026-10-21_23-07-37`. SIMPLE 0–3 MINE. `2026-10-21_23-07-38`. FULL 6–0 MINE. Helios took 6 shots and scored 6. The forced clearance is restored. The 2–0 match stays the best result. The 12-match block has not started.

## Round 44 patch

In the 3-shot match, #4 had the ball at `x` 21 with the nearest opponent 10 m away and dribbled until that opponent was at 2 m. Past `x` 18, with more than 5 m of space, the carry bonus is off, so a pass or a shot can win. The self-push is not slowed, and there is no new long coast. Failure mode: the dribble was the way through and the pass is the turnover.

## Round 44 result

`2026-10-21_23-10-42`. SIMPLE 0–5 MINE. MINE 0–5 FULL. Pass progress is 8.6 and we did not shoot. Helios took 5 shots and scored 5. The final-third carry bonus is restored. The 3-shot match stays the recent best. The 2–0 match stays the best result. The 12-match block has not started.

## Round 45 patch

A shot that the real kick speed has already accepted, taken past `x` 20 with the nearest opponent beyond 6 m, is worth 0.35 more. That is the spot where #4 dribbled at `x` 21 with 10 m of space. The carry bonus stays. There is no new coast. Failure mode: the shot is the one the keeper saves, and the dribble was the goal.

## Round 45 result

`2026-10-21_23-14-19`. SIMPLE 0–8 MINE, 11 shots. FULL 6–0 MINE. Against Helios we did not shoot, pass progress is 1.4, and they scored 6 from 6. The real-speed check still refused the shot from that spot. The 2–0 match stays the best result. The 12-match block has not started.

## Round 46 patch

A keeper standing on the far post no longer cancels a shot to the other post merely because he could run to an early point on the path. The check at the goal line stays, and so does the real kick speed. The carry bonus stays. Failure mode: he is on the near post, the early check is skipped, and the shot is the one he saves.

## Round 46 result

`2026-10-21_23-17-39`. MINE 5–0 SIMPLE. FULL 4–0 MINE. Helios took 6 shots and scored 4. We did not shoot. Pass progress is 5.2. The shot from `x` 21 is still not taken. The 2–0 match stays the best result. The 12-match block has not started.

## Round 47 patch

At cycle 407 of `2026-10-21_23-17-39`, #5 was already on the goal line and the shot arrived within a few metres of his `y`. He cleared it. A player already inside 4 m of the line does that when the ball is within 8 m and within 5 m in `y`. The block is not moved, and the keeper check is not loosened. Failure mode: he steps off the post and the shot goes through the spot he left.

## Round 47 result

`2026-10-21_23-20-50`. SIMPLE 0–2 MINE. FULL 7–0 MINE. Helios scored 7 from 7. Stepping off the line is reverted. The 4-from-6 match stays the recent one where two shots missed. The 2–0 match stays the best result. The 12-match block has not started.

## Round 48 patch

In `2026-10-21_23-17-39` the furthest attack was a pass at cycle 660 from `x` 13 that ran out to `y` −11 and was lost at `x` 21. A pass above `x` 5 may not move more than 4 m further from the centre once it is already outside `y` 8. No new coast, and the carry bonus stays. Failure mode: the wing was the open lane and the central pass is into a defender.

## Round 48 result

`2026-10-21_23-24-18`. SIMPLE 0–5 MINE. FULL 6–1 MINE. We scored at cycle 1276. The shot counter does not credit it to a shot path. Helios scored 6 from 6 shots. Pass progress is 3.2. The 2–0 match stays the best result. The 12-match block has not started.

## Round 49 patch

The goal was a ladder of stoppable passes, `x` 10 then 18, 26 and 34, and a shot from `x` 42. A pass of 6 to 14 m in that band, staying inside `y` 10, is worth a little more. The carry bonus stays, and this is not a coast. Failure mode: the short pass in the middle is the one Helios reads, and the dribble was the way through.

## Round 49 result

`2026-10-21_23-31-44`. SIMPLE 0–5 MINE. MINE 0–6 FULL. We did not shoot. Helios scored 6 from 6. The extra value on the ladder is reverted. The 6–1 match stays the one where we scored. The 2–0 match stays the best result. The 12-match block has not started.

## Round 50 patch

The goal at cycle 1276 was the second shot. The first, from `x` 42, was parried, and the ball came back. A ball already past `x` 36 that is no longer going forward is a one-touch shot when that kick can reach the goal. This is not another pass value. Failure mode: the parry was a catch and the second shot is a pass back to the keeper.

## Round 50 result

`2026-10-21_23-34-37`. MINE 2–0 SIMPLE. MINE 0–7 FULL. The second-shot touch did not happen. Helios scored 7 from 7. We did not shoot. The 6–1 match stays the one where we scored. The 2–0 match stays the best result. The 12-match block has not started.

## Round 51 patch

The ball in that match reached `x` 23 and no further. The dribble at `x` 11 aimed only 4 m ahead and the ball stayed there. Past `x` 8 that carry aims 12 m on. It is still a dribble at his feet, not a coast and not a pass value. Failure mode: the longer aim turns him into the defender and the 4 m dribble was the one that kept the ball.

## Round 51 result

`2026-10-21_23-38-07`. SIMPLE 0–4 MINE. FULL 6–0 MINE. Against Agent2 the 12 m carry reached the box and the rebound shot fired. Against Helios the ball reached `x` 25.5 at cycle 1421. #5 was dribbling toward `x` 37 with the opponent 1.7 m away, and the ball was gone on the next cycle. Helios scored 6 from 6. We did not shoot. Pass progress is 5.6. The 12 m carry stays. The 6–1 match stays the one where we scored. The 2–0 match stays the best result. The 12-match block has not started.

## Round 52 patch

At cycle 1421 the carry was still straight at the goal with the opponent 1.7 m away. While the ball is past `x` 20 and the opponent is still outside 2.5 m, a stoppable kick to `x` 36 inside `|y|` 8 is taken when a teammate can meet it. If nobody can, the dribble target steps 6 m away from that opponent. The 12 m carry stays, and this is not a coast. Failure mode: the side step walks him into the touchline and the stoppable kick is the one Helios reads.

## Round 52 result

`2026-10-21_23-45-25`. MINE 1–0 SIMPLE. FULL 5–1 MINE. We scored at cycle 889, a shot from `x` 43 after the ball came in from the corner. Helios scored 5 from 5. Pass progress is 8.4. The release never fired against Helios: at cycle 424 the ball was at `x` 19 with the opponent 4.1 m away, and the gate is `x` 20, so he dribbled. By `x` 20.1 the opponent was 2.2 m away. The 2–0 match stays the best result. The 12-match block has not started.

## Round 53 patch

The release starts at `x` 18 instead of `x` 20. At cycle 424 the opponent was still 4.1 m away, and the old gate waited until he was inside 2.5 m. The nearest check stays at 2.5 m. The kick is still the stoppable one to `x` 36, and the side step stays. Failure mode: releasing at `x` 18 gives the ball to the player already on that pass.

## Round 53 result

`2026-10-21_23-49-01`. SIMPLE 0–2 MINE. MINE 0–5 FULL. Helios scored 5 from 5. We took two shots, from `x` 38.7 at cycle 269 and from `x` 42.7 at cycle 272, and neither scored. The ball reached `x` 48.5 and came back with nobody on it: #5 had moved to `x` 38. Pass progress is 6.5. The release to `x` 36 still did not fire against Helios, because search already had a pass at `x` 18. The 2–0 match stays the best result. The 12-match block has not started.

## Round 54 patch

The player who just shot meets the ball when it is still past `x` 36 and coming back, for 15 cycles. He stays put if someone else is already the interceptor, if the opponent has the ball, or if he is on the goal line. Failure mode: he steps into the keeper and the second touch is a back-pass.

## Round 54 result

`2026-10-21_23-56-41`. MINE 2–0 SIMPLE. MINE 0–4 FULL. Helios scored 4 from 4. We took two shots and neither scored. #4 did stay with the ball as it came back from `x` 50 to `x` 38 and never got a touch. #5 shot from `x` 49.8 at angle 75, which became their free kick, and at cycle 1401 he was on that ball and ran because the plan already had an interceptor. Pass progress is 6.1. The 2–0 match stays the best result. The 12-match block has not started.

## Round 55 patch

Within 4 m of a ball past `x` 36 that is coming back, the shooter intercepts even when the plan already has a chaser. Farther away he still leaves that chaser alone. Failure mode: both of them step on the same ball and the keeper collects the loose touch.

## Round 55 result

`2026-10-21_23-59-47`. MINE 1–0 SIMPLE. MINE 0–5 FULL. Helios scored 5 from 5. We did not shoot, so the 4 m stay never fired. The furthest kickable ball was `x` 16.2 at cycle 1009, with the opponent 2.8 m away. The next cycle was a pass to `x` 21 and the ball was lost. Pass progress is 3.9. The 2–0 match stays the best result. The 12-match block has not started.

## Round 56 patch

The release starts at `x` 15 instead of `x` 18. Cycle 1009 was an empty dribble at `x` 16.2 with the opponent 2.8 m away, and the old gate waited until the short pass to `x` 21. The nearest check stays at 2.5 m, and the 4 m stay stays. Failure mode: the earlier kick is the one Helios is already standing on.

## Round 56 result

`2026-10-22_00-05-51`. MINE 0–0 SIMPLE. MINE 0–5 FULL. Helios scored 5 from 6. We did not shoot. Agent2 drew, with 5 shots and no goals. The release to `x` 36 did not fire. At cycle 311 the ball was at `x` 18.1 with the opponent 2.9 m away and the touch was still a dribble. Pass progress against Helios is 5.3. The gate goes back to `x` 18. The 2–0 match stays the best result. The 12-match block has not started.

## Round 57 patch

The release gate is back at `x` 18. Agent2 drew 0–0 with the gate at `x` 15, and that kick to `x` 36 never happened. The nearest check stays at 2.5 m, and the 4 m stay stays. Failure mode: this is the same gate that missed the ball at `x` 16.2.

## Round 57 result

`2026-10-22_00-09-00`. SIMPLE 0–2 MINE. FULL 6–0 MINE. Helios scored 6 from 6. We did not shoot. The ball reached `x` 21.5. The furthest touch was cycle 1224, a pass from `x` 15.2 toward `x` 23.4 with the opponent 0.6 m away. Pass progress is 8.3. The gate stays at `x` 18. The 2–0 match stays the best result. The 12-match block has not started.

## Round 58 patch

A pass is dropped when the opponent is inside 1.2 m and the target is more than 6 m away. The dribble that was already in the search is what remains. The release gate stays at `x` 18. Failure mode: the dribble under that pressure is a tackle, and the long pass was the one that got out.

## Round 58 result

`2026-10-22_00-14-58`. MINE 0–0 SIMPLE. FULL 5–0 MINE. Helios scored 5 from 6. We did not shoot against Helios. Pass progress is 4.9. Agent2 drew, and the trace has shots that did not score. The pressured-pass drop is reverted. The gate stays at `x` 18. The 2–0 match stays the best result. The 12-match block has not started.

## Round 59 patch

The pass drop for an opponent inside 1.2 m and a target more than 6 m away is gone. Agent2 drew with it in. The release gate stays at `x` 18. Failure mode: the pass at cycle 1224, from `x` 15.2 with the opponent 0.6 m away, is chosen again.

## Round 59 result

`2026-10-22_00-18-11`. SIMPLE 0–1 MINE. FULL 7–0 MINE. Helios scored 7 from 7. We did not shoot. The ball reached `x` 24.2. At cycle 253 #3 was dribbling from `x` 18.7 toward `x` 30 with the opponent 0.6 m away. Pass progress is 7.5. The gate stays at `x` 18. The 2–0 match stays the best result. The 12-match block has not started.

## Round 60 patch

When an empty dribble is past `x` 12 and the opponent is inside 1.5 m, the target steps 6 m aside. The release to `x` 36 still waits until he is outside 2.5 m and the ball is past `x` 18. Failure mode: the step runs him into the touchline and the straight dribble was the way through.

## Round 60 result

`2026-10-22_00-20-44`. MINE 4–0 SIMPLE. FULL 6–0 MINE. Helios scored 5 from 5 shots, and the match finished 6–0. We did not shoot. Pass progress is 4.7. At cycle 1413 the empty dribble was at `x` 18.2 with the opponent 2.2 m away, so neither the close step nor the release fired. The ball then ran out at `y` −29. The 2–0 match stays the best result. The 12-match block has not started.

## Round 61 patch

The side step now applies when the opponent is within 2.5 m, not only inside 1.5 m, once the ball is past `x` 12. Cycle 1413 was at 2.2 m and went straight. The release to `x` 36 still needs the opponent outside 2.5 m and the ball past `x` 18. Failure mode: every dribble in that band steps wide and the straight carry was the one that reached the box.

## Round 61 result

`2026-10-22_00-24-05`. SIMPLE 0–2 MINE. FULL 5–0 MINE. Helios scored 5 from 5. We did not shoot. Pass progress is 5.8. The ball reached `x` 39.2. The pass at cycle 516 from `x` 29.4 came inside to about `y` −2, and at cycle 530 #5 was still running at `x` 36 while the ball was at `x` 38.8. The 2–0 match stays the best result. The 12-match block has not started.

## Round 62 patch

Past `x` 30 the runner meets a ball in front of him when it is still moving faster than 0.3, not only faster than 0.8. Everywhere else the 0.8 check stays. This is the same intercept, not a new chase. Failure mode: he leaves the run and the ball was already theirs.

## Round 62 result

`2026-10-22_00-27-04`. MINE 1–0 SIMPLE. FULL 7–0 MINE. Helios scored 7 from 7. We did not shoot. The ball reached `x` 26.3, so the slower intercept never came up. Pass progress is 2.8. At cycle 825 the side step aimed the dribble at `y` −10.7 from a ball at `y` −7.5, with the opponent 0.9 m away. The 2–0 match stays the best result. The 12-match block has not started.

## Round 63 patch

If the 6 m side step would put the target outside `|y|` 10, it steps the other way, toward the centre. The opponent check stays at 2.5 m. Failure mode: the centre is where the defender is, and the wide step was the free lane.

## Round 63 result

`2026-10-22_00-30-04`. SIMPLE 0–4 MINE. MINE 0–6 FULL. Helios scored 6 from 6. We shot once, at cycle 1344 from `x` 38.0, angle 6. The ball reached `x` 49.5 and their free kick followed. The rebound came back and ran out to `y` −16 while #3 was intercepting near `y` −2. Pass progress is 3.0. The 2–0 match stays the best result. The 12-match block has not started.

## Round 64 patch

A one-touch from `x` greater than 36, with the ball inside `|y|` 3, aims at a post, `y` +4 or `y` −4, instead of the centre. The keeper check is unchanged. Failure mode: the post aim misses wide and the centre shot was the one the keeper could not hold.

## Round 64 result

`2026-10-22_00-33-50`. MINE 1–0 SIMPLE. FULL 6–0 MINE. Helios scored 6 from 6. We did not shoot, so the post aim never fired. Pass progress is 2.5. A pass at cycle 1160 from `x` 33.8 toward `x` 38.8 ran on to `x` 50.1. At cycle 1167 #5 was at `x` 38 and switched to cover while the ball was still going forward at `x` 45.9. The keeper collected it. The 2–0 match stays the best result. The 12-match block has not started.

## Round 65 patch

A player who was already intercepting keeps doing it for 6 cycles when the ball is past `x` 36 and still moving forward. He stops if the opponent is on the ball, and a player behind `x` 20 does not join. Failure mode: he follows the ball into the keeper and the touch is a back-pass.

## Round 65 result

`2026-10-22_00-37-06`. MINE 2–0 SIMPLE. FULL 6–0 MINE. Helios scored 6 from 7. We did not shoot. Pass progress is 5.6. The ball reached `x` 41.9 at cycle 1181. #3 was intercepting at `x` 34, 8 m behind it, and then the opponent played the ball. The 6-cycle hold did not reach it. The 2–0 match stays the best result. The 12-match block has not started.

## Round 66 patch

When the side step fires because the opponent is within 2.5 m, the dribble aims 4 m ahead instead of 12 m. The 12 m carry stays when he is further away. Failure mode: the short step is tackled where the longer one used to escape.

## Round 66 result

`2026-10-22_00-40-06`. SIMPLE 0–1 MINE. MINE 0–5 FULL. Helios scored 5 from 5. We did not shoot. Pass progress is 5.3. The ball that reached `x` 44.9 was already at `y` −31. The central attack was cycle 1394, #3 and #5 both passing from `x` 24.4 toward `x` 31.2. The 2–0 match stays the best result. The 12-match block has not started.

## Round 67 patch

If a teammate with a lower uniform number is also within 1.1 m of the ball, this player does not kick or dribble. He leaves it. Failure mode: the lower number is facing the wrong way and the higher number was the one who could shoot.

## Round 67 result

`2026-10-22_00-43-33`. SIMPLE 0–3 MINE. FULL 6–0 MINE. Helios scored 6 from 6. We did not shoot, and the leave never fired. Pass progress is 0.8. The last kickable touch was cycle 1223, a pass from `x` 16.6 toward `x` 21.2 with the opponent 1.9 m away. The ball reached `x` 23.8. The 2–0 match stays the best result. The 12-match block has not started.

## Round 68 patch

Past `x` 10, a pass that gains under 6 m is dropped when the opponent is more than 1.5 m away, not only more than 2.2 m. Closer than 1.5 m the short pass stays. Failure mode: the dribble that replaces it is the one that gets tackled.

## Round 68 result

`2026-10-22_00-46-26`. SIMPLE 0–3 MINE. MINE 0–7 FULL. Helios scored 7 from 7. We did not shoot. Pass progress is 3.2. The last kickable ball was `x` 10.5. At cycles 952 and 953 the dribble from `x` 10.4 aimed only at `x` 11.3, with the opponent more than 4 m away. The 2–0 match stays the best result. The 12-match block has not started.

## Round 69 patch

A chosen dribble that aims less than 3 m ahead is replaced by the 12 m carry when the ball is past `x` 0 and the opponent is more than 2.5 m away. Failure mode: the long aim runs into the man the short dribble was steering around.

## Round 69 result

`2026-10-22_00-50-36` and `2026-10-22_00-50-37`. SIMPLE 0–2 MINE. MINE 0–5 FULL. Helios scored 5 from 5. We shot once, at cycle 1443 from `x` 33.8, `y` −3.9, angle 2. The ball reached `x` 47.5 and came back without a second touch. Pass progress is 5.0. The 2–0 match stays the best result. The 12-match block has not started.

## Round 70 patch

The post aim now applies past `x` 30 and inside `|y|` 5, not only past `x` 36 and inside `|y|` 3. The keeper check is unchanged. Failure mode: the wider aim misses the goal and the centre shot was the save the rebound could have scored from.

## Round 70 result

`2026-10-22_00-53-28`. MINE 0–0 SIMPLE. FULL 7–0 MINE. Helios scored 7 from 7. We did not shoot against Helios. The ball reached `x` 27.4. Against Agent2 the trace has 12 shots and no goals, including angles of −51 and −15. Pass progress against Helios is 5.7. The wider post aim is reverted. The 2–0 match stays the best result. The 12-match block has not started.

## Round 71 patch

The post aim is back to past `x` 36 and inside `|y|` 3. Agent2 drew when it started at `x` 30 and `|y|` 5. The 12 m carry for a short dribble stays. Failure mode: the shot from `x` 33.8 is at the centre again and the keeper saves it.

## Round 71 result

`2026-10-22_00-55-59`. SIMPLE 0–0 MINE. MINE 0–5 FULL. Helios scored 5 from 5. We did not shoot. Pass progress is 2.6, with 11 turnovers. Against Agent2 there were 6 shots on the path counter and no goals. The post aim stays at `x` 36. The furthest dribble was cycle 588, from `x` 15.8 toward `x` 27.8, then the next cycles aimed only at `x` 20.6. The 2–0 match stays the best result. The 12-match block has not started.

## Round 72 patch

Once a 12 m carry is chosen, the 4 m side step does not replace it for 3 cycles. The short step still applies when no carry is in progress. Failure mode: he keeps the long aim into the defender who closed during those 3 cycles.

## Round 72 result

`2026-10-22_00-59-18`. SIMPLE 0–2 MINE. FULL 6–0 MINE. Helios scored 6 from 7. We did not shoot. Pass progress is 3.3. The ball reached `x` 21.7. At cycle 1210 the carry still aimed at `x` 33 while the opponent was 0.7 m away, and the ball stayed at his feet. The 2–0 match stays the best result. The 12-match block has not started.

## Round 73 patch

The 3-cycle hold on a 12 m carry ends when the opponent is inside 1.2 m, and the 4 m side step is used. While he is at least 1.2 m away the hold stays. Failure mode: the short step is tackled and the long aim was about to get free.

## Round 73 result

`2026-10-22_01-02-04`. MINE 3–0 SIMPLE. MINE 1–5 FULL. We scored at cycle 367. The shot was cycle 361, #4 from `x` 40.5, `y` 1.7, angle −6. A shot by #5 at cycle 351 from `x` 49.2, `y` −14.7, angle 72, came first. Helios scored 5. Pass progress is 3.9. This is not a win. The 2–0 match stays the best result on goals conceded. The 12-match block has not started.

## Round 74 patch

A teammate within 8 m of a ball past `x` 36 that is coming back intercepts, not only the player who shot. He stays put if he is behind `x` 20 or the opponent is on the ball. Failure mode: two of them arrive together and the second touch is a back-pass.

## Round 74 result

`2026-10-22_01-05-33`. MINE 3–0 SIMPLE. MINE 0–6 FULL. Helios scored 6 from 6. We did not shoot, so the nearby rebound had no shot to meet. Pass progress is 6.4. The ball that reached `x` 52 was at `y` −31. The last forward dribble was cycle 585, from `x` 18.8, `y` −8.7, toward `x` 30.4. The 1–5 match stays the one where we scored. The 2–0 match stays the best result on goals conceded. The 12-match block has not started.

## Round 75 patch

An empty dribble past `x` 15, with `|y|` greater than 6 and the opponent more than 2.5 m away, aims at half that `y`. The goal was scored from `y` 1.7. Failure mode: the inside aim runs into the defender who was leaving the wing open.

## Round 75 result

`2026-10-22_01-09-51`. MINE 1–0 SIMPLE. FULL 5–0 MINE. Helios scored 5 from 5. We shot once, at cycle 505 from `x` 34.2, `y` −1.8, angle 1. The ball reached `x` 48 and came back. #5 was within 8 m and intercepted, and did not get a touch. Pass progress is 5.2. The 1–5 match stays the one where we scored. The 2–0 match stays the best result on goals conceded. The 12-match block has not started.

## Round 76 patch

The post aim also applies past `x` 32 when `|y|` is under 2. The existing band, past `x` 36 and inside `|y|` 3, stays. `|y|` 5 is not used. Failure mode: the post from `x` 34 misses wide and the centre shot was the one that scored at cycle 367.

## Round 76 result

`2026-10-22_01-16-00`. MINE 4–0 SIMPLE. FULL 6–0 MINE. Helios scored 6 from 7 shots. Our path counter has 1 shot and no goal. The trace shots are cycle 1042 from (`x` 30.4, `y` −1.8), angle −5, and cycle 1058 from (`x` 35.0, `y` 5.1), angle −1. The second moved the ball about 0.3 m. Neither is inside the new post band. Pass progress is 3.9. The 1–5 match stays the one where we scored. The 2–0 match stays the best result on goals conceded. The 12-match block has not started.

## Round 77 patch

An empty one-touch is not taken when `|y|` is over 3 and the ball is short of `x` 36. The dribble stays. A one-touch past `x` 36, including the byline, stays. The goal shot at `y` 1.7 still qualifies. Failure mode: the dribble on that wing is tackled and the weak one-touch was enough to draw the keeper.

## Round 77 result

`2026-10-22_01-19-31`. SIMPLE 0–0 MINE. MINE 0–7 FULL. Helios scored 7 from 8 shots. We shot once, at cycle 998 from (`x` 40.0, `y` −9.4), angle 17, and it did not score. Pass progress is 4.2. Against Agent2 there were 2 path shots and no goals. The skip of the wide one-touch is reverted. The 1–5 match stays the one where we scored. The 2–0 match stays the best result on goals conceded. The 12-match block has not started.

## Round 78 patch

The empty one-touch short of `x` 36 is taken again when `|y|` is over 3. Agent2 drew when it was skipped. A one-touch past `x` 36 stays. Failure mode: the touch at `y` 5 that only moved the ball 0.3 m is chosen again.

## Round 78 result

`2026-10-22_01-23-07`. MINE 3–0 SIMPLE. MINE 1–4 FULL. We scored at cycle 1242. #5 shot at cycle 1238 from `x` 44.1, `y` −0.9, angle 0. The path also has a shot by #3 at cycle 1237 that did not score. Helios scored 4 from 5 shots. Pass progress is 6.3. This is the best score, and it is not a win. The 2–0 match stays the best result on goals conceded. The 12-match block has not started.

## Round 79 patch

Past `x` 44 and inside `|y|` 2, the original centre target is tried before the post. The post is used only if that one-touch returns nothing. Failure mode: the centre is what the keeper was waiting for, and the post was the open side.

## Round 79 result

`2026-10-22_01-26-34`. SIMPLE 0–2 MINE. MINE 0–7 FULL. Helios scored 7 from 7. We did not shoot, so the centre-first finish did not apply. Pass progress is 2.4. The reading at `x` 40.5 was a ball at `y` −31. The furthest central dribble was cycle 93, from `x` 29.4 toward `x` 41.1, with the opponent 2.4 m away. The 1–4 match stays the best score. The 2–0 match stays the best result on goals conceded. The 12-match block has not started.

## Round 80 patch

Before a chosen dribble, a one-touch is tried when the ball is past `x` 28 and inside `|y|` 6. If that kick is not available, the dribble stays. Failure mode: the one-touch from `x` 29 is the save, and the dribble was the way to `x` 44.

## Round 80 result

`2026-10-22_01-29-48`. SIMPLE 0–1 MINE. MINE 1–5 FULL. We scored at cycle 1403. #4 shot at cycle 1394 from `x` 32.3, `y` 2.4, angle −4. That is the one-touch before the dribble. Helios scored 5 from 5. Pass progress is 3.2. The 1–4 match stays the best score. The 2–0 match stays the best result on goals conceded. This is not a win. The 12-match block has not started.

## Round 81 patch

Before a chosen pass, the same one-touch is tried when the ball is past `x` 28 and inside `|y|` 6. If it is not available, the pass stays. The dribble one-touch that scored is unchanged. Failure mode: the pass was the one that reached `x` 44, and the early shot is saved.

## Round 81 result

`2026-10-22_01-33-41`. SIMPLE 0–3 MINE. MINE 0–6 FULL. Helios scored 6 from 6. We did not shoot. The one-touch before a pass did not apply: the ball was never kickable past `x` 28. Pass progress is 2.2. The last kickable dribble was cycle 710, from `x` 17.2 toward `x` 29. The 1–4 match stays the best score. The 1–5 match stays the latest goal. The 2–0 match stays the best result on goals conceded. The 12-match block has not started.

## Round 82 patch

The one-touch before a dribble and before a pass now starts at `x` 24, still only inside `|y|` 6. If it is not available, the dribble or pass stays. The shot from `x` 32 that scored is still inside this gate. Failure mode: the earlier shot is saved and the carry to `x` 32 was the goal.

## Round 82 result

`2026-10-22_01-37-15`. SIMPLE 0–0 MINE. MINE 0–6 FULL. Helios scored 6 from 6. We shot once in the trace, at cycle 392 from (`x` 29.5, `y` −5.5), angle 3, and it did not score. The path counter has no shot for us. Against Agent2 there were no shots. Pass progress against Helios is 4.4. The gate goes back to `x` 28. The 1–4 match stays the best score. The 1–5 match stays the latest goal. The 2–0 match stays the best result on goals conceded. The 12-match block has not started.

## Round 83 patch

The one-touch before a dribble and before a pass is back at `x` 28, still only inside `|y|` 6. Agent2 drew with no shots when it started at `x` 24. The shot from `x` 32 that scored is still inside the gate. Failure mode: the dribble from `x` 17 toward `x` 29 never becomes a shot again.

## Round 83 result

`2026-10-22_01-41-07`. MINE 1–0 SIMPLE. MINE 0–6 FULL. Helios scored 6 from 6. We did not shoot. Pass progress is 3.6. The ball reached `x` 26.3. The last dribble was cycle 1403, from `x` 20.5, `y` −8.0, aimed at `x` 24.3, after the cycle before had aimed at `x` 31.7. The 1–4 match stays the best score. The 1–5 match stays the latest goal. The 2–0 match stays the best result on goals conceded. The 12-match block has not started.

## Round 84 patch

After the 4 m side step, when the ball is past `x` 15 and outside `|y|` 6, the target `y` is half the ball’s `y`. The 12 m carry when the opponent is outside 2.5 m is unchanged. The one-touch gate stays at `x` 28. Failure mode: the short step that stayed at `y` −8 was the one that reached the shot zone, and pulling it inside loses the ball.

## Round 84 result

`2026-10-22_01-44-51`. SIMPLE 0–3 MINE. FULL 6–0 MINE. Helios scored 6 from 6. We did not shoot. Pass progress is 5.2. The ball reached `x` 27.6. At cycle 226, #3 kicked inside from (`x` 20.8, `y` −12.5) toward `x` 25.7 on a 6-cycle kick. The stoppable arrival only starts at `x` 24, so the ball ran to (`x` 27.6, `y` −6.1) and came back. The 1–4 match stays the best score. The 1–5 match stays the latest goal. The 2–0 match stays the best result on goals conceded. The 12-match block has not started.

## Round 85 patch

The empty inside kick, when `|y|` is over 10, now uses the stoppable arrival from `x` 15. It used to wait until `x` 24, so the kick from `x` 20.8 coasted and came back. The 4 m side step that comes inside stays. Failure mode: the ball that rolled through to `x` 27 was the one a teammate met, and stopping it at `x` 25 loses that run.

## Round 85 result

`2026-10-22_01-49-36`. MINE 3–0 SIMPLE. MINE 0–4 FULL. Helios scored 4 from 5. We did not shoot. Pass progress is 7.2. The ball reached their goal line at `y` −21.8 and went out. At cycle 413, #3 was on the ball at (`x` 24.1, `y` −4.4) with the opponent 0.9 m away and dribbled toward `x` 28. The dodge sent that ball out. The stoppable inside kick did not come up. The 1–4 match stays the best score. The 1–5 match stays the latest goal. The 2–0 match stays the best result on goals conceded. The 12-match block has not started.

## Round 86 patch

On the empty dribble, when the opponent is inside 1.2 m and the ball is past `x` 18, the same 4 m point is a stoppable kick instead of a dribble. The dodge at cycle 413 sent that ball out at `y` −21.8. The 4 m side step stays a dribble when the opponent is between 1.2 m and 2.5 m. Failure mode: the dodge was what beat the man, and the stoppable kick is taken off him.

## Round 86 result

`2026-10-22_01-54-42`. SIMPLE 0–0 MINE. MINE 0–6 FULL. Helios scored 6 from 6. The close kick did not come up. Against Agent2 the path has one shot and no goal, so the kick is removed. At cycle 281, #5 passed from (`x` 23.3, `y` −2.8) with the opponent 0.6 m away, toward `x` 31.3. The ball ran out to `y` −20. #5 then shot from (`x` 49.1, `y` −19.1) at angle 80 and it did not score. The 1–4 match stays the best score. The 1–5 match stays the latest goal. The 2–0 match stays the best result on goals conceded. The 12-match block has not started.

## Round 87 patch

A pass is dropped when the opponent is inside 1.2 m, the ball is past `x` 18 and inside `|y|` 6, and the target is more than 4 m wider than the ball. The older drop, for a target outside `|y|` 8, stays. The close 4 m kick stays removed. Failure mode: that wider pass was the one that reached the byline, and dropping it leaves the ball with the opponent.

## Round 87 result

`2026-10-22_02-01-24` and `2026-10-22_02-01-25`. SIMPLE 0–0 MINE. MINE 0–6 FULL. Helios scored 6. The path counts 5 of 7 of their shots as goals. We did not shoot. Pass progress is 9.1. The ball reached `x` 26. Against Agent2 the path has one shot and no goal, so the wider-pass drop is removed. At cycle 90, #5 dribbled from (`x` 26.0, `y` −9.1) with the opponent 1.0 m away, and the ball ran out to `y` −31. The 1–4 match stays the best score. The 1–5 match stays the latest goal. The 2–0 match stays the best result on goals conceded. The 12-match block has not started.

## Round 88 patch

On an empty search, a ball past `x` 18 and outside `|y|` 8 is kicked inside, with the same stoppable arrival as the `|y|` 10 kick. The `|y|` 10 kick is unchanged everywhere else. The wider-pass drop and the close 4 m kick stay removed. Failure mode: the dribble at `y` −9 was the one that reached the shot, and the inside kick is cut out.

## Round 88 result

`2026-10-22_02-07-01`. SIMPLE 0–1 MINE. FULL 7–0 MINE. Helios scored 7 from 7. We shot once, at cycle 743, from (`x` 32.4, `y` −4.0), angle 1. The ball reached (`x` 46.8, `y` −3.9) and the keeper was on that line. It did not score. The new inside kick did fire, at cycle 1379, from (`x` 26.8, `y` −8.5). Pass progress is 2.7. The 1–4 match stays the best score. The 1–5 match stays the latest goal. The 2–0 match stays the best result on goals conceded. The 12-match block has not started.

## Round 89 patch

Outside the existing post bands, when the ball is past `x` 30 and inside `|y|` 6 and the keeper’s `y` is within 2 m of the ball, the shot tries the far post first. That post is `y` −4 when the ball’s `y` is positive and `y` +4 otherwise. If that shot is unavailable, the search target stays. The post bands are unchanged. Failure mode: the angle-1 shot was the one that beat the keeper, and the far post is the save.

## Round 89 result

`2026-10-22_02-14-00`. SIMPLE 0–3 MINE. FULL 6–0 MINE. Helios scored 6 from 6. We shot once, at cycle 1024, from (`x` 31.3, `y` −8.9), angle 8. The ball reached `x` 48.3 and came back. Pass progress is 3.3. At cycle 1416 the ball was at (`x` 33.3, `y` 1.5) and still going forward. #4 and #5 had been intercepting it. The 6-cycle hold starts only past `x` 36, so #4 ran to `x` 41 and #5 dropped to the screen. The opponent took the ball. The 1–4 match stays the best score. The 1–5 match stays the latest goal. The 2–0 match stays the best result on goals conceded. The 12-match block has not started.

## Round 90 patch

The 6-cycle intercept hold now arms and continues from `x` 30, not only from `x` 36. At cycle 1416 the ball was at `x` 33 and the two interceptors left. The rebound rules past `x` 36 are unchanged. Failure mode: staying on a ball at `x` 30 pulls the last defender out, and Helios walk the shot in.

## Round 90 result

`2026-10-22_02-19-22`. SIMPLE 0–2 MINE. FULL 4–0 MINE. Helios scored 4 from 5. We did not shoot. Pass progress is 10.8. The furthest kick was cycle 214, a dribble from (`x` 16.5, `y` 6.2) toward `x` 28, with the opponent 2.6 m away. The next cycle was a hold at (`x` 16.0, `y` 7.2), and the ball ran out to `y` 33. The 1–4 match stays the best score. The 1–5 match stays the latest goal. The 2–0 match stays the best result on goals conceded. The 12-match block has not started.

## Round 91 patch

In an empty search, a ball faster than 0.8 that is going backward past `x` 0 is kicked inside with the stoppable arrival, instead of being held. The hold at cycle 215 let that ball run out to `y` 33. A fast ball still going forward is held as before. The 12 m carry when the opponent is outside 2.5 m is unchanged. Failure mode: the hold was what killed the speed, and the inside kick gives the ball away.

## Round 91 result

`2026-10-22_02-23-36`. MINE 4–0 SIMPLE. MINE 0–3 FULL. Helios scored 3 from 4. We shot once, at cycle 967, from (`x` 32.9, `y` −4.1), angle 2. That is the empty one-touch, not the search shot. The ball reached (`x` 47.3, `y` −3.5) and came back. Pass progress is 8.3. The 1–4 match stays the best score. The 1–5 match stays the latest goal. The 2–0 match stays the best result on goals conceded. The 12-match block has not started.

## Round 92 patch

The empty one-touch past `x` 28, when the keeper’s `y` is within 2 m of the ball and the ball is past `x` 30 and inside `|y|` 6 and outside the post bands, tries the far post first. That post is `y` −4 when the ball’s `y` is positive and `y` +4 otherwise. If it is unavailable, the old aim stays. The post bands are unchanged. Failure mode: the angle-2 shot was the one that beat the keeper, and the far post is the save.

## Round 92 result

`2026-10-22_02-27-12`. MINE 0–0 SIMPLE. MINE 0–5 FULL. Helios scored 5 from 5. We did not shoot. Pass progress is 7.3. The ball reached `x` 23.6. Against Agent2 the path has no goal, so the empty far post is removed. At cycle 623, #5 dribbled from (`x` 23.6, `y` −5.5) toward `x` 35.4 with the opponent 1.5 m away. The 12 m hold was still live. The ball then ran out to `y` −30. The 1–4 match stays the best score. The 1–5 match stays the latest goal. The 2–0 match stays the best result on goals conceded. The 12-match block has not started.

## Round 93 patch

While a 12 m carry is being held, and the opponent is within 1.5 m and the ball is past `x` 18, the ball is kicked inside with the stoppable arrival instead of dribbled. The hold still ends below 1.2 m and uses the 4 m step. The 12 m carry when the opponent is outside 2.5 m is unchanged. Failure mode: the dribble at 1.5 m was what beat the man, and the inside kick is taken off him.

## Round 93 result

`2026-10-22_02-31-16`. MINE 1–0 SIMPLE. MINE 0–5 FULL. Helios scored 5 from 6. We did not shoot. Pass progress is 5.0. The ball reached `x` 35.0. At cycle 380, #5 was at (`x` 30.2, `y` 2.7) and the ball was at (`x` 31.9, `y` −3.0), still going forward. He kept running. The run intercept only applies in attack. The 1–4 match stays the best score. The 1–5 match stays the latest goal. The 2–0 match stays the best result on goals conceded. The 12-match block has not started.

## Round 94 patch

A player whose job is already a run also intercepts when the plan is defence, if the ball is past `x` 30, still going forward faster than 0.3, he is within 8 m, and the opponent is not on the ball. At cycle 380 that runner stayed on his point while the ball went past. No other defender is sent up. Failure mode: he leaves the mark and the shot he was covering goes in.

## Round 94 result

`2026-10-22_02-35-13`. SIMPLE 0–1 MINE. FULL 7–0 MINE. Helios scored 7 from 7. We did not shoot. Pass progress is 3.0. The ball reached `x` 38.5 at `y` 19 and ran out. The furthest kick on the ball was cycle 559, a dribble from (`x` 25.4, `y` −5.8) toward `x` 37.2 with the opponent 1.8 m away. The held-carry kick only starts at 1.5 m, so this one stayed a dribble. The 1–4 match stays the best score. The 1–5 match stays the latest goal. The 2–0 match stays the best result on goals conceded. The 12-match block has not started.

## Round 95 patch

The inside kick on a held 12 m carry now starts when the opponent is within 2.0 m, not only 1.5 m. It still requires the hold and a ball past `x` 18. The dribble at cycle 559 had the opponent at 1.8 m, so the old gate missed it. The 12 m carry when the opponent is outside 2.5 m stays a dribble. The 4 m step below 1.2 m stays. Failure mode: the dribble at 1.8 m was what reached the box, and the inside kick is cut out.

## Round 95 result

`2026-10-22_02-39-09`. MINE 2–0 SIMPLE. FULL 6–0 MINE. Helios scored 6 from 7. We did not shoot. Pass progress is 7.2. The ball reached the goal line at `y` −22. At cycle 259, #3 was on the ball at (`x` 31.8, `y` −4.2) with the opponent 1.5 m away. The one-touch returned nothing, so he dribbled toward `x` 35.7. The dodge sent the ball out. The 1–4 match stays the best score. The 1–5 match stays the latest goal. The 2–0 match stays the best result on goals conceded. The 12-match block has not started.

## Round 96 patch

In the empty dribble, once the ball is past `x` 28 and inside `|y|` 6, the same point is a stoppable kick instead of a dribble. The one-touch is still tried first. Below `x` 28 the dribble stays. At cycle 259 that dribble sent the ball out to `y` −22 after the one-touch returned nothing. Failure mode: the dodge was what beat the man, and the stoppable kick is taken off him.

## Round 96 result

`2026-10-22_02-42-46`. SIMPLE 0–1 MINE. FULL 6–0 MINE. Helios scored 6 from 6. We did not shoot. Pass progress is 4.7. The ball reached the goal line at `y` −18. The furthest kick on the ball was cycle 1155, a dribble from (`x` 20.2, `y` −5.7) toward `x` 32.1 with the opponent 2.0 m away. The held-carry kick did not replace it, so the dodge sent the ball out. The 1–4 match stays the best score. The 1–5 match stays the latest goal. The 2–0 match stays the best result on goals conceded. The 12-match block has not started.

## Round 97 patch

When a held 12 m carry has the opponent within 2 m and no stoppable arrival, the inside kick still goes, on arrival 6, instead of falling through to the dribble. At cycle 1155 that dribble sent the ball out to `y` −18. The 12 m carry when the opponent is outside 2.5 m stays a dribble. Failure mode: arrival 6 is the coast that the stoppable kick was added to avoid.

## Round 97 result

`2026-10-22_02-46-34`. SIMPLE 0–0 MINE. MINE 0–6 FULL. Helios scored 6 from 6. We did not shoot. Pass progress is 3.0. The ball reached `x` 31.8. Against Agent2 the path has four shots and no goal, so arrival 6 is removed. At cycle 1358, #3 was at (`x` 33.4, `y` −5.1) running toward `x` 38, and the ball was at (`x` 30.7, `y` 2.0). He was already past it. The 1–4 match stays the best score. The 1–5 match stays the latest goal. The 2–0 match stays the best result on goals conceded. The 12-match block has not started.

## Round 98 patch

In attack, a runner who is already past the ball comes back for it when the ball is past `x` 30, still going forward faster than 0.3, and he is within 8 m. At cycle 1358 he kept running toward `x` 38. No other defender is sent up. Failure mode: he leaves the run that was going to be the shot, and the ball is lost behind him.

## Round 98 result

`2026-10-22_02-50-48`. SIMPLE 0–5 MINE. FULL 6–0 MINE. Helios scored 6 from 6. We did not shoot. Pass progress is 6.9. The ball reached `x` 27.4. At cycle 680, #5 passed from (`x` 25.3, `y` −4.0) toward `x` 34 with the opponent 0.7 m away. The ball reached `x` 26.6 and came back. The 1–4 match stays the best score. The 1–5 match stays the latest goal. The 2–0 match stays the best result on goals conceded. The 12-match block has not started.

## Round 99 patch

Before a chosen pass, when the opponent is inside 1.2 m and the ball is past `x` 20 and inside `|y|` 6, the one-touch is tried. If it is unavailable, the ball is dribbled 4 m to the side instead of passed. The one-touch for every pass still starts at `x` 28. At cycle 680 the pass with the opponent 0.7 m away came back from `x` 26.6. Failure mode: the pass was the one that reached `x` 34, and the side step is tackled.

## Round 99 result

`2026-10-22_02-54-40`. SIMPLE 0–0 MINE. MINE 0–7 FULL. Helios scored 7 from 8. We did not shoot. Pass progress is 4.2. The ball reached (`x` 27.5, `y` 3.3). Against Agent2 the path has four shots and no goal, so the close-pass step is removed. At cycle 609 the nearest teammate was on a cover, about 7 m from that ball. The runner return starts only past `x` 30. The 1–4 match stays the best score. The 1–5 match stays the latest goal. The 2–0 match stays the best result on goals conceded. The 12-match block has not started.

## Round 100 patch

The runner who comes back for a ball he is already past, and the defence run intercept, now start at `x` 24 instead of `x` 30. Only a player whose job is already a run. A cover player is not sent. At cycle 609 the ball was at (`x` 27.5, `y` 3.3) and the return had not started. Failure mode: the runner leaves his point at `x` 24 and the shot he was balancing goes in.

## Round 100 result

`2026-10-22_02-58-56`. SIMPLE 0–1 MINE. MINE 0–7 FULL. Helios scored 7 from 8. We did not shoot. Pass progress is 3.3. The ball reached `x` 20.6. At cycle 643, #5 dribbled from (`x` 16.4, `y` −4.1) toward `x` 20.4 with the opponent 1.1 m away. The ball then ran out to `y` −20. The halfway-in on that 4 m step only starts outside `|y|` 6. The 1–4 match stays the best score. The 1–5 match stays the latest goal. The 2–0 match stays the best result on goals conceded. The 12-match block has not started.

## Round 101 patch

On the 4 m side step, when the opponent is inside 1.2 m and the ball is past `x` 12, the target `y` is half the ball’s `y`, even if `|y|` is under 6. The step stays a dribble. The wider halfway-in, outside `|y|` 6 and past `x` 15, stays. At cycle 643 the step from `y` −4 ran out to `y` −20. Failure mode: the wider step was what beat the man, and pulling it inside loses the ball.

## Round 101 result

`2026-10-22_03-03-15`. MINE 2–0 SIMPLE. MINE 0–6 FULL. Helios scored 6 from 6. We did not shoot. Pass progress is 4.6. The ball reached `x` 22.0. At cycle 74, #3 kicked inside from (`x` 17.5, `y` −10.5) toward `x` 22.5. The ball reached (`x` 21.4, `y` −4.9) and came back. At cycle 84 he switched from the ball to a run. The 1–4 match stays the best score. The 1–5 match stays the latest goal. The 2–0 match stays the best result on goals conceded. The 12-match block has not started.

## Round 102 patch

The player who just played the empty inside kick keeps intercepting for 4 cycles if he is within 8 m of the ball, including below `x` 24. The 6-cycle hold that starts at `x` 30 is unchanged. At cycle 84 he left the ball he had kicked from (`x` 17.5, `y` −10.5). Failure mode: he stays on a ball the opponent already has, and the run he left was the shot.

## Round 102 result

`2026-10-22_03-07-36`. SIMPLE 0–0 MINE. FULL 6–0 MINE. Helios scored 6 from 7. We did not shoot. Pass progress is 4.7. The ball reached the goal line at `y` −22. Against Agent2 the path has two shots and no goal, so the 4-cycle stay is removed. At cycle 615, #3 passed from (`x` 43.2, `y` −18.3) toward `x` 42.5 with the opponent 1.2 m away. The 1–4 match stays the best score. The 1–5 match stays the latest goal. The 2–0 match stays the best result on goals conceded. The 12-match block has not started.

## Round 103 patch

Before a chosen pass, when the ball is past `x` 36 and outside `|y|` 10, the kick goes inside with the stoppable arrival instead. The byline one-touch is unchanged. At cycle 615 the pass from (`x` 43.2, `y` −18.3) stayed wide. Failure mode: that wide pass was the one that found a teammate, and the inside kick is cut out.

## Round 103 result

`2026-10-22_03-11-19`. MINE 0–0 SIMPLE. FULL 6–0 MINE. Helios scored 6 from 6. We shot once, at cycle 859, from (`x` 38.3, `y` −5.3). The ball reached (`x` 48.2, `y` −3.7) and did not score. Pass progress is 4.6. Against Agent2 the path has one shot and no goal, so the wide inside pass is removed. The 1–4 match stays the best score. The 1–5 match stays the latest goal. The 2–0 match stays the best result on goals conceded. The 12-match block has not started.

## Round 104 patch

In `_release_shot`, when the ball is past `x` 36 and outside `|y|` 3 and the far-post one-touch returns nothing, the straight search target is not used. The ball is kicked inside with the stoppable arrival. The post bands are unchanged. At cycle 859 the shot from (`x` 38.3, `y` −5.3) reached the keeper. Failure mode: that straight shot was the one that scored, and the inside kick gives the ball away.

## Round 104 result

`2026-10-22_03-15-42`. MINE 1–0 SIMPLE. FULL 5–1 MINE. Helios scored 5. We scored at cycle 1422. #5 shot at cycle 1418 from (`x` 43.4, `y` −7.0), angle 5. The ball crossed at `y` −6.1. Pass progress is 5.2. This is not better than the 1–4 match. The 1–4 match stays the best score. The 2–0 match stays the best result on goals conceded. This is not a win. The 12-match block has not started.

## Round 105 patch

The far-post-or-inside fallback also applies when the ball is between `x` 32 and `x` 36 and outside `|y|` 6. It does not apply past `x` 40 as a new band. The goal from `x` 43 stays on the existing rule, which is unchanged. At cycle 350 the shot from (`x` 33.1, `y` −7.7), angle 9, did not score. Failure mode: that angle-9 shot was the one that scored, and the inside kick gives it away.

## Round 105 result

`2026-10-22_03-20-19`. MINE 2–0 SIMPLE. FULL 7–0 MINE. Helios scored 7 from 7. We did not shoot. Pass progress is 5.3. The ball reached (`x` 46.6, `y` 22.2) and ran out. The pass that started that run was cycle 1046, from (`x` 1.3, `y` 4.1) toward `x` 13.3. The no-wider drop starts only past `x` 5. The 1–4 match stays the best score. The goal at cycle 1422 stays the latest goal. The 2–0 match stays the best result on goals conceded. The 12-match block has not started.

## Round 106 patch

The no-wider pass drop now starts at `x` −5, not only at `x` 5. A pass is still dropped only when the target is more than 4 m wider than the ball and outside `|y|` 8. The goal shot from `x` 43 is unchanged. At cycle 1046 the pass from the centre ran out to `y` 22. Failure mode: that wide pass from the centre was the one that found a free teammate, and dropping it leaves the ball with the opponent.

## Round 106 result

`2026-10-22_03-24-32`. MINE 1–0 SIMPLE. FULL 5–0 MINE. Helios scored 5 from 5. We did not shoot. Pass progress is 6.1. The ball reached (`x` 42.8, `y` −3.5). The pass at cycle 1254, from (`x` 10.8, `y` −0.8) toward `x` 18.8, rolled there. Our players were still back at `x` 21. The 1–4 match stays the best score. The goal at cycle 1422 stays the latest goal. The 2–0 match stays the best result on goals conceded. The 12-match block has not started.

## Round 107 patch

A chosen pass that gains under 12 m, when the ball is past `x` 8 and the nearest opponent is outside 2.5 m, is retargeted to `x` = min(ball `x` + 18, 36) at the ball’s `y`, with the stoppable arrival. If that arrival does not exist, the original pass stays. The goal shot from `x` 43 is unchanged. At cycle 1254 the short pass rolled to `x` 42 with nobody on it. Failure mode: the short pass was the one a teammate could reach, and the longer one is cut out.

## Round 107 result

`2026-10-22_03-28-49`. SIMPLE 0–1 MINE. MINE 0–5 FULL. Helios scored 5 from 5. We did not shoot. Pass progress is 8.4. The ball reached (`x` 50.6, `y` −28). At cycle 1468, #5 passed from there toward `x` 50.5. The 1–4 match stays the best score. The goal at cycle 1422 stays the latest goal. The 2–0 match stays the best result on goals conceded. The 12-match block has not started.

## Round 108 patch

A chosen pass past `x` 36 and outside `|y|` 14 that gains under 3 m is kicked inside with the stoppable arrival. If that arrival does not exist, the original pass stays. The byline one-touch stays. The 18 m retarget stays. At cycle 1468 the pass from (`x` 50.6, `y` −28) toward `x` 50.5 stayed on the goal line. Failure mode: that sideways pass was the one that found a teammate, and the inside kick is cut out.

## Round 108 result

`2026-10-22_03-33-21`. SIMPLE 0–2 MINE. MINE 0–6 FULL. Helios scored 6 from 6. We shot once, at cycle 1334, from (`x` 39.0, `y` 6.2), angle −2. The ball came back through (`x` 33.8, `y` 0.6) and ran out to `y` −20. #4, who had taken the shot, was 5.5 m from that ball and ran toward `x` 41.8. Pass progress is 3.9. The wide inside kick did not come up. Against Agent2 the same build won 2–0, so it stays. The 1–4 match stays the best score. The goal at cycle 1422 stays the latest goal. The 2–0 match stays the best result on goals conceded. The 12-match block has not started.

## Round 109 patch

A player within 8 m of a ball coming back stays on it once the ball is past `x` 28, not only past `x` 36. He still has to be past `x` 20, and an opponent must not already be on the ball. The shooter-only stay still starts at `x` 36. The 6-cycle hold on a ball going forward is unchanged. At cycle 1338, #4 ran toward `x` 41.8 while the save was at (`x` 33.8, `y` 0.6). Failure mode: that run was the one that met the next pass, and staying on the rebound leaves it.

## Round 109 result

`2026-10-22_03-38-30` and `2026-10-22_03-38-31`. MINE 2–0 SIMPLE. MINE 0–4 FULL. Helios scored 4 from 6. We did not shoot. Pass progress is 5.5. The ball reached (`x` 39.4, `y` −10.9) at cycle 983. #3 was at (`x` 37.3, `y` −10.9), 2 m from it, and covered toward `x` 31.4. The keeper was 2.4 m from him. The pass that started the run was cycle 960, from (`x` 17.8, `y` −10.4) toward `x` 35.8. Against Agent2 the same build won 2–0, so the earlier rebound stay stays. The 1–4 match stays the best score. The goal at cycle 1422 stays the latest goal. The 2–0 match stays the best result on goals conceded. The 12-match block has not started.

## Round 110 patch

A cover player within 3 m of the ball, once the ball is past `x` 36 and an opponent is not already on it, intercepts instead of covering. A cover player further away still covers. The shooter-only stay, the 6-cycle forward hold, and the nearby rebound from `x` 28 are unchanged. At cycle 983, #3 was 2 m from the ball at (`x` 39.4, `y` −10.9) and covered toward `x` 31.4. Failure mode: that cover was the one that stopped the next shot, and going to the ball leaves the goal open.

## Round 110 result

`2026-10-22_03-42-41`. SIMPLE 0–1 MINE. MINE 0–6 FULL. Helios scored 6 from 6. We did not shoot. Pass progress is 2.9. The ball reached (`x` 42.2, `y` −6.8). The pass at cycle 725, from (`x` 16.4, `y` −9.1) toward `x` 24.7, rolled there. The nearest opponent was 0.6 m away. Our players were still at `x` 21. The close cover intercept did not come up. Against Agent2 the same build won 1–0, so it stays. The 1–4 match stays the best score. The goal at cycle 1422 stays the latest goal. The 2–0 match stays the best result on goals conceded. The 12-match block has not started.

## Round 111 patch

A chosen pass with the nearest opponent inside 1.2 m, the ball past `x` 15 and outside `|y|` 8, and a target that gains under 12 m, is kicked inside with the stoppable arrival. If that arrival does not exist, the original pass stays. This sits before the 18 m retarget. At cycle 725 the pass from (`x` 16.4, `y` −9.1) toward `x` 24.7 rolled to (`x` 42.2, `y` −6.8). Failure mode: that pass was the one a teammate could reach, and the inside kick is cut out.

## Round 111 result

`2026-10-22_03-47-03`. MINE 0–0 SIMPLE. MINE 0–4 FULL. Helios scored 4 from 4. We shot once, at cycle 1429, from (`x` 35.8, `y` −4.8), angle 1. The ball reached (`x` 49.0, `y` −4.6) and did not score. Pass progress is 11.5. Against Agent2 the path has eight shots and no goal, so the pressured inside kick is removed. The 1–4 match stays the best score. The goal at cycle 1422 stays the latest goal. The 2–0 match stays the best result on goals conceded. The 12-match block has not started.

## Round 112 patch

Between `x` 32 and `x` 36, the far-post-or-inside fallback now applies outside `|y|` 4, not only outside `|y|` 6. The wide rule past `x` 36 is unchanged. The post bands are unchanged. At cycle 1429 the shot from (`x` 35.8, `y` −4.8), angle 1, reached (`x` 49.0, `y` −4.6) and did not score. Failure mode: that straight shot was the one that scored, and the far post or the inside kick gives it away.

## Round 112 result

`2026-10-22_03-51-11`. MINE 4–0 SIMPLE. FULL 7–1 MINE. Helios scored 7 from 7. We scored at cycle 303. #5 shot at cycle 297 from (`x` 40.7, `y` −9.1), angle 18. The ball crossed at (`x` 51.8, `y` −5.3). Pass progress is 4.6. This is not better than the 1–4 match, because Helios scored 7. The new band did not come up. Against Agent2 the same build won 4–0, so it stays. The 1–4 match stays the best score. This goal is the latest goal. The 2–0 match stays the best result on goals conceded. This is not a win. The 12-match block has not started.

## Round 113 patch

A runner in attack who is within 3 m of the ball, once the ball is past `x` 30 and neither side can already kick it, intercepts even when the ball’s `x` speed is under 0.3. A cover player is not sent. At cycle 996, #5 was at (`x` 34.4, `y` −8.4), 1.8 m from the ball at (`x` 36.1, `y` −7.7), and ran toward `x` 44. Failure mode: that run was the one that met the next pass, and staying on the stopped ball leaves it.

## Round 113 result

`2026-10-22_03-55-36`. SIMPLE 0–1 MINE. FULL 6–0 MINE. Helios scored 6 from 6. We shot once, at cycle 1391, from (`x` 37.8, `y` −4.4), angle 5. The ball reached (`x` 47.7, `y` −3.5) and did not score. Pass progress is 1.6. At cycle 1404, #3, who had taken that shot, ran toward `x` 42.5 while the ball came back through (`x` 34.5, `y` 6.6). Against Agent2 the same build won 1–0, so the slow-ball intercept stays. The 1–4 match stays the best score. The goal at cycle 303 stays the latest goal. The 2–0 match stays the best result on goals conceded. The 12-match block has not started.

## Round 114 patch

The player who just shot stays on the rebound once the ball is past `x` 28, not only past `x` 36. The stay is still 15 cycles, the ball still has to be coming back, and he still has to be within 4 m or be the only one going for it. He still does not chase from his own goal line. The nearby rebound stays at 8 m. At cycle 1404, #3 ran toward `x` 42.5 while the ball came back through (`x` 34.5, `y` 6.6). Failure mode: that run was the one that met the next pass, and staying on the rebound leaves it.

## Round 114 result

`2026-10-22_04-00-06`. SIMPLE 0–4 MINE. FULL 6–0 MINE. Helios scored 6 from 6. We shot once, at cycle 645, from (`x` 37.2, `y` −4.1), angle 3. The ball reached (`x` 49.2, `y` −3.5) and did not score. Pass progress is 4.0. Against Agent2 the same build won 4–0, so the deeper shooter stay stays. The 1–4 match stays the best score. The goal at cycle 303 stays the latest goal. The 2–0 match stays the best result on goals conceded. The 12-match block has not started.

## Round 115 patch

In the wide band only, a far-post one-touch that comes back within 10 degrees of straight is kicked inside with the stoppable arrival. If that arrival does not exist, the one-touch is still shot. The mid band is unchanged. An angle of 10 degrees or more is still a shot, so the goal from (`x` 40.7, `y` −9.1) at angle 18 stays. At cycle 645 the shot from (`x` 37.2, `y` −4.1), angle 3, reached (`x` 49.2, `y` −3.5) and did not score. Failure mode: that straight ray was the one that scored, and the inside kick gives it away.

## Round 115 result

`2026-10-22_04-04-01`. MINE 2–0 SIMPLE. FULL 5–0 MINE. Helios scored 5 from 6. We did not shoot. Pass progress is 6.5. The ball reached (`x` 44.8, `y` 1.0) at cycle 551. #3 was at (`x` 42.1, `y` −1.3), 3.6 m from it, and ran toward `x` 51. Against Agent2 the same build won 2–0, so the straight wide kick stays. The 1–4 match stays the best score. The goal at cycle 303 stays the latest goal. The 2–0 match stays the best result on goals conceded. The 12-match block has not started.

## Round 116 patch

A runner in attack stays on a ball past `x` 30 when he is within 4 m, not only within 3 m. Neither side can already kick it. There is still no test on the ball’s `x` speed. A cover player is not sent. At cycle 551, #3 was 3.6 m from the ball at (`x` 44.8, `y` 1.0) and ran toward `x` 51. Failure mode: that run was the one that met the next pass, and staying on the ball leaves it.

## Round 116 result

`2026-10-22_04-07-51`. MINE 1–0 SIMPLE. FULL 6–0 MINE. Helios scored 6 from 6. We did not shoot. Pass progress is 4.3. The ball reached (`x` 34.6, `y` 31.3). The pass at cycle 1179, from (`x` 3.0, `y` 2.8) toward `x` 13, rolled there. The nearest opponent was 2.2 m away. Against Agent2 the same build won 1–0, so the 4 m stay stays. The 1–4 match stays the best score. The goal at cycle 303 stays the latest goal. The 2–0 match stays the best result on goals conceded. The 12-match block has not started.

## Round 117 patch

A chosen pass that gains under 12 m is aimed 18 m further on, at the ball’s `y`, once the ball is past `x` 0 and the nearest opponent is outside 2 m. It no longer waits for `x` 8 and a 2.5 m gap. If the stoppable arrival does not exist, the original pass stays. At cycle 1179 the pass from (`x` 3.0, `y` 2.8) toward `x` 13 rolled to (`x` 34.6, `y` 31.3). Failure mode: that short pass was the one a teammate could reach, and the longer one is cut out.

## Round 117 result

`2026-10-22_04-12-12`. MINE 2–0 SIMPLE. FULL 5–0 MINE. Helios scored 5 from 5. We shot once, at cycle 596, from (`x` 34.1, `y` 3.0), angle −5. The ball reached (`x` 39.7, `y` 5.5) and came back. Pass progress is 4.5. The ball had already been at (`x` 45.5, `y` 3.8). Against Agent2 the same build won 2–0, so the earlier 18 m aim stays. The 1–4 match stays the best score. The goal at cycle 303 stays the latest goal. The 2–0 match stays the best result on goals conceded. The 12-match block has not started.

## Round 118 patch

Between `x` 32 and `x` 36, the far-post-or-inside fallback now applies outside `|y|` 2.5, not only outside `|y|` 4. The wide rule past `x` 36 is unchanged. The post bands are unchanged. At cycle 596 the shot from (`x` 34.1, `y` 3.0), angle −5, reached (`x` 39.7, `y` 5.5) and came back. Failure mode: that straight shot was the one that scored, and the far post or the inside kick gives it away.

## Round 118 result

`2026-10-22_04-15-56`. MINE 4–0 SIMPLE. MINE 0–6 FULL. Helios scored 6 from 6. We shot once, at cycle 449, from (`x` 37.5, `y` −8.8), angle 10. The ball reached (`x` 50.0, `y` −6.7) and came back. Pass progress is 6.0. At cycle 462, #5 was 10.6 m from that ball at (`x` 37.5, `y` 3.0) and ran toward `x` 45.5. Against Agent2 the same build won 4–0, so the lower mid band stays. The 1–4 match stays the best score. The goal at cycle 303 stays the latest goal. The 2–0 match stays the best result on goals conceded. The 12-match block has not started.

## Round 119 patch

A player coming back with the ball stays on it from 11 m, not only from 8 m, once the ball is past `x` 28. He still has to be past `x` 20, and an opponent must not already be on the ball. The shooter-only stay is still 4 m. The slow-ball stay is still 4 m. At cycle 462, #5 was 10.6 m from the ball at (`x` 37.5, `y` 3.0) and ran toward `x` 45.5. Failure mode: that run was the one that met the next pass, and staying on the rebound leaves it.

## Round 119 result

`2026-10-22_04-19-59`. MINE 2–0 SIMPLE. FULL 6–0 MINE. Helios scored 6 from 6. We did not shoot. Pass progress is 10.1. The ball reached (`x` 39.3, `y` −2.7) at cycle 852. #4 was at (`x` 36.8, `y` −2.9), 2.5 m from it, and ran toward `x` 47.3. Against Agent2 the same build won 2–0, so the 11 m rebound stays. The 1–4 match stays the best score. The goal at cycle 303 stays the latest goal. The 2–0 match stays the best result on goals conceded. The 12-match block has not started.

## Round 120 patch

A runner within 4 m of a ball past `x` 30 stays on it even when the move is not an attack. Neither side can already kick it. There is still no test on the ball’s `x` speed. A cover player is not sent. The loose-ball run from 8 m still requires the ball to be moving forward. At cycle 852, #4 was 2.5 m from the ball at (`x` 39.3, `y` −2.7) and ran toward `x` 47.3. Failure mode: that run was the one that met the next pass, and staying on the ball leaves it.

## Round 120 result

`2026-10-22_04-23-39`. SIMPLE 0–4 MINE. FULL 6–0 MINE. Helios scored 6 from 6. We did not shoot. Pass progress is 3.7. The ball reached (`x` 44.8, `y` 2.5) at cycle 1361. The pass at cycle 1328, from (`x` 18.2, `y` −7.3) toward `x` 23.2, rolled there. The nearest opponent was 1.9 m away, and the nearest teammate at the peak was 12.6 m away. Against Agent2 the same build won 4–0, so the off-attack stay stays. The 1–4 match stays the best score. The goal at cycle 303 stays the latest goal. The 2–0 match stays the best result on goals conceded. The 12-match block has not started.

## Round 121 patch

A chosen pass that gains under 12 m is aimed 18 m further on once the nearest opponent is outside 1.5 m, not only outside 2 m. The ball still has to be past `x` 0. If the stoppable arrival does not exist, the original pass stays. At cycle 1328 the pass from (`x` 18.2, `y` −7.3) toward `x` 23.2 rolled to (`x` 44.8, `y` 2.5), and the nearest teammate was 12.6 m away. Failure mode: that short pass was the one a teammate could reach, and the longer one is cut out.

## Round 121 result

`2026-10-22_04-27-48`. SIMPLE 0–5 MINE. MINE 0–6 FULL. Helios scored 6 from 8. We did not shoot. Pass progress is 2.9. The ball reached (`x` 24.8, `y` −3.6) at cycle 957. #5 was at (`x` 16.4, `y` −4.4), 8.4 m behind it, and ran toward `x` 32.8. Against Agent2 the same build won 5–0, so the 1.5 m aim stays. The 1–4 match stays the best score. The goal at cycle 303 stays the latest goal. The 2–0 match stays the best result on goals conceded. The 12-match block has not started.

## Round 122 patch

A runner in attack who is behind the ball meets it once the ball is past `x` 20 and its `x` speed is over 0.3. That slower test used to wait for `x` 30. Below `x` 20 the test stays 0.8. The 6-cycle hold on a ball already being chased still starts at `x` 30. At cycle 957, #5 was 8.4 m behind the ball at (`x` 24.8, `y` −3.6) and ran toward `x` 32.8. Failure mode: that run was the one that met the next pass, and going to the ball leaves it.

## Round 122 result

`2026-10-22_04-31-38`. MINE 3–0 SIMPLE. MINE 0–6 FULL. Helios scored 5 from 6. The path records one shot for us and no goal. Pass progress is 8.4. The ball reached (`x` 26.9, `y` −6.9). At cycle 255, #3 was at (`x` 24.4, `y` −7.0), 6.7 m from the ball at (`x` 21.6, `y` −0.9), and ran toward `x` 29.6 while the ball came back. Against Agent2 the same build won 3–0, so the earlier meet stays. The 1–4 match stays the best score. The goal at cycle 303 stays the latest goal. The 2–0 match stays the best result on goals conceded. The 12-match block has not started.

## Round 123 patch

A runner in attack who is already past the ball stays on it when the ball is coming back, once the ball is past `x` 20 and he is within 8 m. The forward version still requires the ball’s `x` speed to be over 0.3 and the ball to be past `x` 24. At cycle 255, #3 was 6.7 m from the ball at (`x` 21.6, `y` −0.9) and ran toward `x` 29.6. Failure mode: that run was the one that met the next pass, and staying on the ball leaves it.

## Round 123 result

`2026-10-22_04-35-36`. MINE 1–0 SIMPLE. FULL 7–0 MINE. Helios scored 7 from 7. We shot once, at cycle 239, from (`x` 31.5, `y` 0.8), angle 3. The ball reached (`x` 46.9, `y` 1.8) and came back. Pass progress is 6.7. At cycle 252, #5 was 4.8 m from that ball at (`x` 36.0, `y` −4.9) and ran toward `x` 43.9. Against Agent2 the same build won 1–0, so the backward stay stays. The 1–4 match stays the best score. The goal at cycle 303 stays the latest goal. The 2–0 match stays the best result on goals conceded. The 12-match block has not started.

## Round 124 patch

A runner stays on a ball past `x` 30 when he is within 5 m, not only within 4 m. Neither side can already kick it. There is still no test on the ball’s `x` speed, and the stay still applies when the move is not an attack. A cover player is not sent. At cycle 252, #5 was 4.8 m from the ball at (`x` 36.0, `y` −4.9) and ran toward `x` 43.9. Failure mode: that run was the one that met the next pass, and staying on the ball leaves it.

## Round 124 result

`2026-10-22_04-39-16`. MINE 2–0 SIMPLE. FULL 7–0 MINE. Helios scored 7. The path has 6 shots, all scored. We did not shoot. Pass progress is 8.1. The ball reached (`x` 43.0, `y` −17.4). The pass at cycle 239, from (`x` 39.2, `y` −25.2) toward `x` 44.2, rolled there. Against Agent2 the same build won 2–0, so the 5 m stay stays. The 1–4 match stays the best score. The goal at cycle 303 stays the latest goal. The 2–0 match stays the best result on goals conceded. The 12-match block has not started.

## Round 125 patch

A chosen pass past `x` 36 and outside `|y|` 14 is kicked inside when it gains under 12 m, not only under 3 m. If the stoppable arrival does not exist, the original pass stays. The `|y|` 14 test is unchanged. At cycle 239 the pass from (`x` 39.2, `y` −25.2) toward `x` 44.2 rolled to (`x` 43.0, `y` −17.4). Failure mode: that wide pass was the one that found a teammate, and the inside kick is cut out.

## Round 125 result

`2026-10-22_04-42-59`. SIMPLE 0–2 MINE. MINE 0–5 FULL. Helios scored 5 from 6. We shot once, at cycle 1360, from (`x` 39.3, `y` −7.9), angle 12. The ball reached (`x` 50.0, `y` −5.7) and came back. Pass progress is 6.4. At cycle 1378, #5 was at (`x` 34.8, `y` −1.8), 11.3 m past the ball at (`x` 24.7, `y` 3.2), and ran toward `x` 37 while the ball came back. Against Agent2 the same build won 2–0, so the wider inside kick stays. The 1–4 match stays the best score. The goal at cycle 303 stays the latest goal. The 2–0 match stays the best result on goals conceded. The 12-match block has not started.

## Round 126 patch

A runner in attack who is already past a ball that is coming back stays on it from 12 m, not only from 8 m, once the ball is past `x` 20. The forward version still stops at 8 m, still requires the ball’s `x` speed to be over 0.3, and still starts at `x` 24. At cycle 1378, #5 was 11.3 m past the ball at (`x` 24.7, `y` 3.2) and ran toward `x` 37. Failure mode: that run was the one that met the next pass, and staying on the ball leaves it.

## Round 126 result

`2026-10-22_04-47-00`. SIMPLE 0–0 MINE. MINE 0–7 FULL. Helios scored 7 from 7. We did not shoot. Pass progress is 9.2. The ball reached (`x` 36.6, `y` −28.6). At cycle 1451, #3 passed from there toward `x` 41.6 with the nearest opponent 0.6 m away. Against Agent2 the path has one shot and no goal, so the 12 m backward stay is removed and the stay is 8 m again. The 1–4 match stays the best score. The goal at cycle 303 stays the latest goal. The 2–0 match stays the best result on goals conceded. The 12-match block has not started.

## Round 127 patch

When a chosen pass past `x` 36 and outside `|y|` 14 has no stoppable inside kick, and the nearest opponent is inside 1.2 m, the ball is dribbled 4 m to `y` = ball `y` × 0.5. The original pass is not played. There is no arrival-6 kick. The `|y|` 14 test is unchanged. At cycle 1451 the pass from (`x` 36.6, `y` −28.6) toward `x` 41.6 stayed on the goal line. Failure mode: that pass was the one that found a teammate, and the dribble is cut out.

## Round 127 result

`2026-10-22_04-50-56`. MINE 1–0 SIMPLE. MINE 0–6 FULL. Helios scored 6 from 6. We did not shoot. Pass progress is 4.0. The ball reached (`x` 25.8, `y` −8.1) at cycle 446. #4 was at (`x` 26.4, `y` −4.6), 3.5 m from it, and ran toward `x` 33.8. Against Agent2 the same build won 1–0, so the corner dribble stays. The 1–4 match stays the best score. The goal at cycle 303 stays the latest goal. The 2–0 match stays the best result on goals conceded. The 12-match block has not started.

## Round 128 patch

A runner within 5 m of the ball stays on it once the ball is past `x` 20, not only past `x` 30. Neither side can already kick it. There is still no test on the ball’s `x` speed, and the stay still applies when the move is not an attack. A cover player is not sent. At cycle 446, #4 was 3.5 m from the ball at (`x` 25.8, `y` −8.1) and ran toward `x` 33.8. Failure mode: that run was the one that met the next pass, and staying on the ball leaves it.

## Round 128 result

`2026-10-22_04-54-32`. SIMPLE 0–2 MINE. MINE 0–7 FULL. Helios scored 7 from 9. We did not shoot. Pass progress is 4.7. The ball reached (`x` 26.5, `y` −4.2) at cycle 627. #5 was at (`x` 20.4, `y` −0.3), 7.2 m from it, and ran toward `x` 34.5. Against Agent2 the same build won 2–0, so the stay from `x` 20 stays. The 1–4 match stays the best score. The goal at cycle 303 stays the latest goal. The 2–0 match stays the best result on goals conceded. The 12-match block has not started.

## Round 129 patch

A runner stays on a ball past `x` 20 when he is within 8 m, not only within 5 m. Neither side can already kick it. There is still no test on the ball’s `x` speed, and the stay still applies when the move is not an attack. A cover player is not sent. At cycle 627, #5 was 7.2 m from the ball at (`x` 26.5, `y` −4.2) and ran toward `x` 34.5. Failure mode: that run was the one that met the next pass, and staying on the ball leaves it.

## Round 129 result

`2026-10-22_04-58-20`. MINE 2–0 SIMPLE. FULL 7–0 MINE. Helios scored 7 from 8. We did not shoot. Pass progress is 3.7. The ball reached (`x` 33.5, `y` −5.4) at cycle 1195. At cycle 1185, #3 and #5 were intercepting it at (`x` 28.6, `y` −5.2). Ten cycles later #5 ran toward `x` 41.5 and #3 covered, with the ball 6 m and 7.5 m ahead. Against Agent2 the same build won 2–0, so the 8 m stay stays. The 1–4 match stays the best score. The goal at cycle 303 stays the latest goal. The 2–0 match stays the best result on goals conceded. The 12-match block has not started.

## Round 130 patch

The 6-cycle intercept hold is set and kept once the ball is past `x` 20, not only past `x` 30. The ball’s `x` speed still has to be over 0.2, the player still has to be past `x` 20, and an opponent must not already be on the ball. At cycle 1185, #3 and #5 were intercepting the ball at (`x` 28.6, `y` −5.2), and by cycle 1195 they had left it. Failure mode: that continued chase was the one that left the goal open, and dropping it lets the ball through.

## Round 130 result

`2026-10-22_05-02-41`. SIMPLE 0–1 MINE. FULL 6–0 MINE. Helios scored 6 from 8. We did not shoot. Pass progress is 1.4. The ball reached (`x` 39.0, `y` −6.9) at cycle 1292. #5 was at (`x` 36.5, `y` −7.0), 2.5 m from it, and screened toward `x` 31. He had been intercepting that pass. Against Agent2 the same build won 1–0, so the hold from `x` 20 stays. The 1–4 match stays the best score. The goal at cycle 303 stays the latest goal. The 2–0 match stays the best result on goals conceded. The 12-match block has not started.

## Round 131 patch

When a runner stays on a slowed ball, that also starts the 6-cycle intercept hold, the same way the designated chaser does. The hold’s tests are unchanged. At cycle 1292, #5 was 2.5 m from the ball at (`x` 39.0, `y` −6.9) and screened toward `x` 31 after intercepting the pass. Failure mode: that continued chase was the one that left the goal open, and dropping it lets the ball through.

## Round 131 result

`2026-10-22_05-06-46`. MINE 2–0 SIMPLE. MINE 0–7 FULL. Helios scored 7 from 7. We did not shoot. Pass progress is 6.5. The ball reached (`x` 23.4, `y` −4.8). The pass at cycle 73, from (`x` 16.7, `y` −12.3) toward `x` 21.7, stayed short because the 18 m arrival did not exist. Against Agent2 the same build won 2–0, so the slowed-ball hold stays. The 1–4 match stays the best score. The goal at cycle 303 stays the latest goal. The 2–0 match stays the best result on goals conceded. The 12-match block has not started.

## Round 132 patch

When the 18 m aim has no stoppable arrival and the ball is outside `|y|` 10, the ball is dribbled 4 m to `y` = ball `y` × 0.5. The original short pass is not played. There is no arrival-6 kick. The 1.5 m gap test is unchanged. At cycle 73 the pass from (`x` 16.7, `y` −12.3) toward `x` 21.7 stayed short, and the ball came back from (`x` 23.4, `y` −4.8). Failure mode: that short pass was the one a teammate could reach, and the dribble is cut out.

## Round 132 result

`2026-10-22_05-11-09`. MINE 2–0 SIMPLE. FULL 7–0 MINE. Helios scored 7 from 7. We did not shoot. Pass progress is 2.2. The ball reached (`x` 36.4, `y` −33.1). The dribble at cycle 717, from (`x` 16.9, `y` −9.6) toward `x` 20.8, with the nearest opponent 0.8 m away, started that run. Against Agent2 the same build won 2–0, so the wide dribble stays. The 1–4 match stays the best score. The goal at cycle 303 stays the latest goal. The 2–0 match stays the best result on goals conceded. The 12-match block has not started.

## Round 133 patch

In the empty search, a ball outside `|y|` 8 is kicked inside once it is past `x` 15, not only past `x` 18. A ball outside `|y|` 10 is still kicked inside at any x. The 4 m side step stays for balls closer to the middle. At cycle 717 the dribble from (`x` 16.9, `y` −9.6) ran out to `y` −33. Failure mode: that dribble was the one that found a teammate, and the inside kick is cut out.

## Round 133 result

`2026-10-22_05-15-47`. SIMPLE 0–0 MINE. MINE 0–6 FULL. Helios scored 6 from 8. We shot once, at cycle 689, from (`x` 39.3, `y` −11.2), angle 24. The ball came back at once, through (`x` 36.0, `y` −7.2). Pass progress is 3.5. Against Agent2 the path has seven shots and no goal, so the inside kick from `x` 15 is removed and it starts at `x` 18 again. The 1–4 match stays the best score. The goal at cycle 303 stays the latest goal. The 2–0 match stays the best result on goals conceded. The 12-match block has not started.

## Round 134 patch

In the wide band only, a far-post one-touch of 20 degrees or more is kicked inside with the stoppable arrival. If that arrival does not exist, the one-touch is still shot. An angle under 20 degrees is still a shot, so the goal at angle 18 stays. The under-10-degree inside kick is unchanged. At cycle 689 the shot from (`x` 39.3, `y` −11.2), angle 24, came back at once. Failure mode: that wide angle was the one that scored, and the inside kick gives it away.

## Round 134 result

`2026-10-22_05-20-42`. SIMPLE 0–1 MINE. MINE 0–6 FULL. Helios scored 6 from 6. We did not shoot. Pass progress is 8.6. The ball reached (`x` 31.0, `y` 13.2). At cycle 328, #5 was at (`x` 22.8, `y` 16.5), 2.8 m from the ball at (`x` 23.7, `y` 19.2), and covered toward `x` 15.7. Against Agent2 the same build won 1–0, so the wide-angle inside kick stays. The 1–4 match stays the best score. The goal at cycle 303 stays the latest goal. The 2–0 match stays the best result on goals conceded. The 12-match block has not started.

## Round 135 patch

A cover player within 3 m of the ball intercepts once the ball is past `x` 20, not only past `x` 36. A cover player further away still covers. An opponent must not already be on the ball. At cycle 328, #5 was 2.8 m from the ball at (`x` 23.7, `y` 19.2) and covered toward `x` 15.7. Failure mode: that cover was the one that stopped the next shot, and going to the ball leaves the goal open.

## Round 135 result

`2026-10-22_05-25-09` and `2026-10-22_05-25-10`. MINE 1–0 SIMPLE. MINE 0–6 FULL. Helios scored 6 from 6. We did not shoot. Pass progress is −0.5. The ball reached (`x` 19.9, `y` −7.7) at cycle 1409. #5 was at (`x` 15.9, `y` −6.6), 4.2 m from it, and ran toward `x` 27.9. Against Agent2 the same build won 1–0, so the cover stay from `x` 20 stays. The 1–4 match stays the best score. The goal at cycle 303 stays the latest goal. The 2–0 match stays the best result on goals conceded. The 12-match block has not started.

## Round 136 patch

A runner within 8 m of the ball stays on it once the ball is past `x` 15, not only past `x` 20. Neither side can already kick it. There is still no test on the ball’s `x` speed, and the stay still applies when the move is not an attack. A cover player is not sent. At cycle 1409, #5 was 4.2 m from the ball at (`x` 19.9, `y` −7.7) and ran toward `x` 27.9. Failure mode: that run was the one that met the next pass, and staying on the ball leaves it.

## Round 136 result

`2026-10-22_05-29-24`. SIMPLE 0–2 MINE. MINE 0–6 FULL. Helios scored 6 from 6. We shot once, at cycle 316, from (`x` 36.7, `y` −6.5), angle 3. The ball reached (`x` 49.9, `y` −6.1) and came back. Pass progress is 3.7. At cycle 321, #5, who had taken the shot, was 10.3 m from that ball and covered toward `x` 41.9 while it was still going forward. Against Agent2 the same build won 2–0, so the stay from `x` 15 stays. The 1–4 match stays the best score. The goal at cycle 303 stays the latest goal. The 2–0 match stays the best result on goals conceded. This is not a win. The 12-match block has not started.

## Round 137 patch

For the first 6 cycles after a shot, the shooter stays on the ball when it is past `x` 36, even if it is still going forward, when he is within 11 m and no opponent is on the ball. After those 6 cycles the older stay remains: the ball coming back, and he is within 4 m or the only one going for it. The shot from (`x` 36.7, `y` −6.5), angle 3, is unchanged. At cycle 321, #5 was 10.3 m from (`x` 49.9, `y` −6.1) and covered. Failure mode: that cover was the one that met the rebound, and chasing the shot leaves it.

## Round 137 result

`2026-10-22_05-33-47`. SIMPLE 0–2 MINE. MINE 0–5 FULL. Helios scored 5 from 5. We did not shoot. Pass progress is 9.1. The ball reached (`x` 52.6, `y` 22.6). At cycle 652, #5 passed from (`x` 49.4, `y` 20.1) toward `x` 50.5, with the nearest opponent 6.3 m away. Against Agent2 the same build won 2–0, so the shooter follow-up stays. The 1–4 match stays the best score. The goal at cycle 303 stays the latest goal. The 2–0 match stays the best result on goals conceded. This is not a win. The 12-match block has not started.

## Round 138 patch

When a pass is past `x` 36 and outside `|y|` 14 and gains under 12 m, and the stoppable inside kick does not exist, the ball is dribbled 4 m forward to `y = ball.y() * 0.5` even if the nearest opponent is outside 1.2 m. The `|y|` 14 test is unchanged. At cycle 652, #5 passed from (`x` 49.4, `y` 20.1) toward `x` 50.5 with the nearest opponent 6.3 m away. Failure mode: that pass was the one that found a teammate, and the dribble sends the ball into the nearest opponent.

## Round 138 result

`2026-10-22_05-38-23`. MINE 1–0 SIMPLE. MINE 0–5 FULL. Helios scored 5 from 5. Pass progress is 1.4. We shot once, at cycle 664, from (`x` 35.3, `y` −2.9), angle 4. The ball reached (`x` 48.2, `y` −1.6) and the keeper saved it. At cycle 961 a pass already in progress, aimed at `x` 7.7, was replaced by one aimed at `x` 19.1. The ball went back to (`x` −25, `y` −20). Against Agent2 the same build won 1–0, so the byline inward dribble stays. The 1–4 match stays the best score. The goal at cycle 303 stays the latest goal. The 2–0 match stays the best result on goals conceded. This is not a win. The 12-match block has not started.

## Round 139 patch

The 18 m retarget does not replace a pass that is already in progress. The `x` 0 gate, the 1.5 m test, and the gain under 12 m stay. At cycle 961 a pass aimed at `x` 7.7 became one aimed at `x` 19.1 and the ball went back to (`x` −25, `y` −20). Failure mode: the held pass was the one that reached the shot, and finishing it leaves the longer pass unplayed.

## Round 139 result

`2026-10-22_05-45-25`. MINE 1–0 SIMPLE. MINE 0–7 FULL. Helios scored 7 from 7. Pass progress is 8.6. We shot once, at cycle 1367, from (`x` 36.4, `y` −1.2), angle 3. The ball reached (`x` 48.1, `y` −0.6) and the keeper saved it. At cycle 265, #3 kicked from (`x` 18.9, `y` −11.8) toward `x` 23.9, with the nearest opponent 6.3 m away. Helios took that ball at cycle 271 and played it out to `y` 17. Against Agent2 the same build won 1–0, so the held pass stays on its target. The 1–4 match stays the best score. The goal at cycle 303 stays the latest goal. The 2–0 match stays the best result on goals conceded. This is not a win. The 12-match block has not started.

## Round 140 patch

In the empty search, when the ball is past `x` 18 and outside `|y|` 10 and the nearest opponent is outside 2.5 m, the kick goes to `min(x + 18, 36)` at `y = ball.y() * 0.5` if that stoppable arrival exists. Otherwise the 5 m inside kick stays. `_inside` is unchanged. At cycle 265 the kick from (`x` 18.9, `y` −11.8) toward `x` 23.9 was taken by Helios. Failure mode: the 5 m kick was the one a teammate met, and the longer one runs to the keeper.

## Round 140 result

`2026-10-22_05-52-40`. SIMPLE 0–1 MINE. MINE 0–5 FULL. Helios scored 5 from 7. We did not shoot. Pass progress is 6.3. The ball reached (`x` 24.6, `y` −6.7). At cycle 695, #5 kicked from (`x` 24.4, `y` −6.4) toward `x` 29.4, with the nearest opponent 2.0 m away. The ball ran out to `y` −21. Against Agent2 the same build won 1–0, so the longer empty-search kick stays. The 1–4 match stays the best score. The goal at cycle 303 stays the latest goal. The 2–0 match stays the best result on goals conceded. This is not a win. The 12-match block has not started.

## Round 141 patch

When a held 12 m carry is turned into an inside kick past `x` 18 and the nearest opponent is at most 2 m, a ball still inside `|y|` 8 is dribbled 4 m forward to `y = ball.y() * 0.5` instead of the 5 m kick. Outside `|y|` 8 the 5 m kick stays. At cycle 695, #5 kicked from (`x` 24.4, `y` −6.4) toward `x` 29.4 and the ball ran out to `y` −21. Failure mode: that kick was the one that found a teammate, and the dribble leaves the ball with the nearest opponent.

## Round 141 result

`2026-10-22_05-57-44`. MINE 2–0 SIMPLE. FULL 5–0 MINE. Helios scored 5 from 5. We did not shoot. Pass progress is 5.2. The ball reached (`x` 32.0, `y` −4.6). At cycle 842, #4 was 3.5 m from that ball and ran toward `x` 40 while it was still going forward. The opponent 1.0 m away took it. Against Agent2 the same build won 2–0, so the inward dribble stays. The 1–4 match stays the best score. The goal at cycle 303 stays the latest goal. The 2–0 match stays the best result on goals conceded. This is not a win. The 12-match block has not started.

## Round 142 patch

A runner within 4 m of a ball that is still in front of him and past `x` 28 stays on it even when an opponent can kick it. A player further away is not sent. The 8 m stay is unchanged. At cycle 842, #4 was 3.5 m from (`x` 32.0, `y` −4.6) and ran toward `x` 40. Failure mode: that run was the one that met the clearance, and staying on the ball runs him into the opponent.

## Round 142 result

`2026-10-22_06-03-21`. MINE 2–0 SIMPLE. FULL 6–0 MINE. Helios scored 6 from 6. We did not shoot. Pass progress is 4.3. The ball reached (`x` 38.4, `y` −3.9). At cycle 1020, #3 passed from (`x` 12.2, `y` −3.5) toward `x` 30.2. The ball rolled on to (`x` 38.4, `y` −3.9), and at cycle 1056 Helios was on it. Our nearest player was 7.6 m behind. Against Agent2 the same build won 2–0, so the close stay stays. The 1–4 match stays the best score. The goal at cycle 303 stays the latest goal. The 2–0 match stays the best result on goals conceded. This is not a win. The 12-match block has not started.

## Round 143 patch

The 18 m retarget is used only when a teammate, not the kicker, can reach that point in the arrival time. Otherwise the original pass stays. The `x` 0 gate, the 1.5 m test, and the gain under 12 m stay. At cycle 1020 the pass from (`x` 12.2, `y` −3.5) toward `x` 30.2 rolled to (`x` 38.4, `y` −3.9). Failure mode: the original pass was the one that found a teammate, and waiting for someone at the longer point leaves the ball short.

## Round 143 result

`2026-10-22_06-09-24`. MINE 3–0 SIMPLE. FULL 6–0 MINE. Helios scored 6 from 6. We did not shoot. Pass progress is 5.5. The ball reached (`x` 38.7, `y` 24.9). At cycle 1446, #3 was 4.3 m from the ball at (`x` 17.9, `y` −5.1) and pressed toward `x` 15.5. The opponent 0.7 m away took it and played it out to `y` 25. Against Agent2 the same build won 3–0, so the teammate check stays. The 1–4 match stays the best score. The goal at cycle 303 stays the latest goal. The 2–0 match stays the best result on goals conceded. This is not a win. The 12-match block has not started.

## Round 144 patch

A press player within 5 m of a ball that is still in front of him and past `x` 15 stays on it even when an opponent can kick it. A player further away is not sent. The runner’s 4 m stay is unchanged. At cycle 1446, #3 was 4.3 m from (`x` 17.9, `y` −5.1) and pressed toward `x` 15.5. Failure mode: that press was the one that met the next ball, and staying on this one runs him into the opponent.

## Round 144 result

`2026-10-22_06-14-41`. MINE 1–0 SIMPLE. FULL 6–0 MINE. Helios scored 6 from 6. We did not shoot. Pass progress is 4.0. The ball reached (`x` 28.0, `y` −1.1) and Helios took it. At cycle 1286, #5 was 3.1 m from the ball at (`x` 22.8, `y` −14.7), already past it in `x`, and pressed toward `x` 20.5. Helios kicked it two cycles later. Against Agent2 the same build won 1–0, so the press stay stays. The 1–4 match stays the best score. The goal at cycle 303 stays the latest goal. The 2–0 match stays the best result on goals conceded. This is not a win. The 12-match block has not started.

## Round 145 patch

A press player within 4 m of a ball past `x` 20 stays on it even when his own `x` is already past the ball. The 5 m stay that requires the ball to be in front is unchanged. At cycle 1286, #5 was 3.1 m from (`x` 22.8, `y` −14.7) and pressed toward `x` 20.5. Failure mode: that press was the one that recovered the ball, and staying on it runs him into the opponent.

## Round 145 result

`2026-10-22_06-22-37`. SIMPLE 0–2 MINE. MINE 0–4 FULL. Helios scored 4 from 5. We did not shoot. Pass progress is 5.9. The ball reached (`x` 52.2, `y` −21.1) and went out. At cycle 519, #3 dribbled from (`x` 9.8, `y` −2.7) toward `x` 21.8, with the nearest opponent 0.9 m away. Against Agent2 the same build won 2–0, so the press stay past the ball stays. The 1–4 match stays the best score. The goal at cycle 303 stays the latest goal. The 2–0 match stays the best result on goals conceded. This is not a win. The 12-match block has not started.

## Round 146 patch

In the empty search, when the nearest opponent is inside 1.2 m and the ball is past `x` 8, the carry is 4 m forward to `y = ball.y() * 0.5`, not 12 m. The 12 m carry stays when the opponent is outside 2.5 m. At cycle 519, #3 dribbled from (`x` 9.8, `y` −2.7) toward `x` 21.8 with the opponent 0.9 m away. Failure mode: the 12 m dribble was the one that beat the opponent, and the short step leaves the ball with him.

## Round 146 result

`2026-10-22_06-30-56`. MINE 1–0 SIMPLE. MINE 0–6 FULL. Helios scored 6 from 7. We did not shoot. Pass progress is 0.8. The ball reached (`x` 17.7, `y` −5.5). At cycle 527, #3 passed from (`x` 9.8, `y` −4.1) toward `x` 9.4, with the nearest opponent 0.6 m away. The ball slid sideways and Helios played it back to `x` 2. Against Agent2 the same build won 1–0, so the 4 m carry stays. The 1–4 match stays the best score. The goal at cycle 303 stays the latest goal. The 2–0 match stays the best result on goals conceded. This is not a win. The 12-match block has not started.

## Round 147 patch

A chosen pass that gains under 2 m, with the ball past `x` 8 and the nearest opponent inside 1.2 m, is a 4 m dribble to `y = ball.y() * 0.5` instead. A pass already in progress stays. The 18 m retarget is unchanged. At cycle 527, #3 passed from (`x` 9.8, `y` −4.1) toward `x` 9.4 with the opponent 0.6 m away. Failure mode: that pass was the one that found a teammate, and the dribble leaves the ball with the opponent.

## Round 147 result

`2026-10-22_06-35-59` and `2026-10-22_06-36-00`. SIMPLE 0–1 MINE. FULL 6–0 MINE. Helios scored 6 from 6. We did not shoot. Pass progress is 5.2. The ball reached (`x` 33.6, `y` 1.3). At cycle 1237, #5 passed from (`x` 28.8, `y` −5.1) toward `x` 35.9, with the nearest opponent 1.3 m away. Helios took it and played it back. #5 then ran toward `x` 40.7. Against Agent2 the same build won 1–0, so the short-pass dribble stays. The 1–4 match stays the best score. The goal at cycle 303 stays the latest goal. The 2–0 match stays the best result on goals conceded. This is not a win. The 12-match block has not started.

## Round 148 patch

A chosen pass past `x` 24 and outside `|y|` 4, with the nearest opponent inside 1.5 m, is a 4 m dribble to `y = ball.y() * 0.5` instead. The under-2 m dribble is unchanged. At cycle 1237, #5 passed from (`x` 28.8, `y` −5.1) toward `x` 35.9 with the opponent 1.3 m away. Failure mode: that pass was the one that reached a teammate, and the dribble stays wide.

## Round 148 result

`2026-10-22_06-40-43`. MINE 1–0 SIMPLE. FULL 7–0 MINE. Helios scored 7 from 7. We did not shoot. Pass progress is 0.0. The ball reached (`x` 43.6, `y` −31.1). At cycle 1127, #5 dribbled from (`x` 24.4, `y` −5.1) toward `x` 28.4, with the nearest opponent 1.5 m away. The ball ran out to `y` −34. Against Agent2 the same build won 1–0, so the wide close-pass dribble stays. The 1–4 match stays the best score. The goal at cycle 303 stays the latest goal. The 2–0 match stays the best result on goals conceded. This is not a win. The 12-match block has not started.

## Round 149 patch

In the empty search, when the ball is past `x` 18 and outside `|y|` 4 and the nearest opponent is at most 2.5 m, the dribble’s `y` is `ball.y() * 0.5`. The chosen-pass dribble past `x` 24 is unchanged. At cycle 1127, #5 dribbled from (`x` 24.4, `y` −5.1) toward `x` 28.4 and the ball ran out to `y` −34. Failure mode: the straight dribble was the one that beat the opponent, and pulling `y` in leaves the ball with him.

## Round 149 result

`2026-10-22_06-45-08`. SIMPLE 0–3 MINE. MINE 0–5 FULL. Helios scored 5 from 5. We shot once, at cycle 393, from (`x` 37.3, `y` −2.2), angle 2. The ball reached (`x` 45.8, `y` 1.4) and came back. Earlier the ball had reached (`x` 45.8, `y` −10.7) and the keeper had it. Pass progress is 4.8. At cycle 1275, #3 passed from (`x` 20.3, `y` −10.1) toward `x` 20.8, with the nearest opponent 2.4 m away. Against Agent2 the same build won 3–0, so the inward dribble stays. The 1–4 match stays the best score. The goal at cycle 303 stays the latest goal. The 2–0 match stays the best result on goals conceded. This is not a win. The 12-match block has not started.

## Round 150 patch

When the 18 m retarget is refused because no teammate can meet it, and the pass that remains gains under 3 m and the ball is outside `|y|` 8, the ball is dribbled 4 m forward to `y = ball.y() * 0.5`. The teammate check stays. At cycle 1275, #3 passed from (`x` 20.3, `y` −10.1) toward `x` 20.8. Failure mode: that pass was the one that found a teammate, and the dribble leaves the ball with the opponent.

## Round 150 result

`2026-10-22_06-49-50`. SIMPLE 0–1 MINE. MINE 0–4 FULL. Helios scored 4 from 4. We did not shoot. Pass progress is 7.6. The ball reached (`x` 44.2, `y` 1.1) and the keeper had it. At cycle 187, #5 passed from (`x` 37.9, `y` −3.9) toward `x` 42.9. At cycle 204 he ran toward `x` 37.8 while the ball came back through (`x` 27.6, `y` 0.5), 8.6 m away. Against Agent2 the same build won 1–0, so the refused-retarget dribble stays. The 1–4 match stays the best score. The goal at cycle 303 stays the latest goal. The 2–0 match stays the best result on goals conceded. This is not a win. The 12-match block has not started.

## Round 151 patch

For 6 cycles after a pass past `x` 36, the passer stays on the ball when he is within 9 m, the ball is still past `x` 24, and no opponent can kick it. Nobody else is sent. At cycle 204, #5 ran toward `x` 37.8 while the ball came back through (`x` 27.6, `y` 0.5), 8.6 m away. Failure mode: that run was the one that met the next pass, and staying on the rebound runs him into the opponent.

## Round 151 result

`2026-10-22_06-56-44`. SIMPLE 0–0 MINE. MINE 0–5 FULL. Against Agent2 the same build drew 0–0, with one path shot and no goal, so the passer stay is removed. Helios scored 5 from 5. We did not shoot against Helios. The 1–4 match stays the best score. The goal at cycle 303 stays the latest goal. The 2–0 match stays the best result on goals conceded. This is not a win. The 12-match block has not started. The passer stay is not put back.

## Round 152 patch

When a wide one-touch is under 10 degrees, the inside arrival does not exist, and the ball is outside `|y|` 6, the ball is dribbled 4 m forward to `y = ball.y() * 0.5` instead of being shot. The inside kick that already has an arrival stays. At cycle 941, #5 shot from (`x` 36.8, `y` 8.3), angle −8, and the ball reached (`x` 51.3, `y` 26.8). Failure mode: that shot was the one that scored, and the dribble leaves it short.

## Round 152 result

`2026-10-22_07-02-48`. SIMPLE 0–4 MINE. FULL 4–0 MINE. Helios scored 4 from 5. We did not shoot. Pass progress is 5.2. The ball reached (`x` 52.2, `y` −31.2) and went out. At cycle 338, #5 dribbled from (`x` 20.9, `y` −7.6) toward `x` 24.8, with the nearest opponent 1.4 m away. The ball was at (`x` 18.1, `y` −20.6) eight cycles later. Against Agent2 the same build won 4–0, so the wide-shot dribble stays. The 1–4 match stays the best score. The goal at cycle 303 stays the latest goal. The 2–0 match stays the best result on goals conceded. This is not a win. The 12-match block has not started.

## Round 153 patch

In the empty search, when the ball is past `x` 18 and outside `|y|` 6 and the nearest opponent is at most 2.5 m, the ball is kicked inside if that stoppable arrival exists. Otherwise the dribble stays. At cycle 338, #5 dribbled from (`x` 20.9, `y` −7.6) and the ball was at (`x` 18.1, `y` −20.6) eight cycles later. Failure mode: that dribble was the one that beat the opponent, and the kick runs to the keeper.

## Round 153 result

`2026-10-22_07-07-13` and `2026-10-22_07-07-14`. MINE 0–0 SIMPLE. FULL 6–0 MINE. Against Agent2 the same build drew 0–0, with two path shots and no goal, so the inside kick is removed. Helios scored 6 from 6. We shot once against Helios, at cycle 275, from (`x` 46.1, `y` −7.4), angle 14. The ball reached (`x` 50.9, `y` −6.1) and the keeper had it. The 1–4 match stays the best score. The goal at cycle 303 stays the latest goal. The 2–0 match stays the best result on goals conceded. This is not a win. The 12-match block has not started. The inside kick is not put back.

## Round 154 patch

A chosen pass past `x` 18, with the nearest opponent inside 1.2 m and a gain under 12 m, is a 4 m dribble to `y = ball.y() * 0.5`. The under-2 m dribble is unchanged. At cycle 251, #5 passed from (`x` 21.9, `y` −5.0) toward `x` 30.4 with the opponent 0.8 m away. Failure mode: that pass was the one that found a teammate, and the dribble leaves the ball with the opponent.

## Round 154 result

`2026-10-22_07-11-40`. MINE 0–0 SIMPLE. MINE 0–7 FULL. Against Agent2 the same build drew 0–0, with two path shots and no goal, so that dribble is removed. Helios scored 7 from 7. We did not shoot. The ball reached (`x` 43.5, `y` 3.4) and the keeper had it. The 1–4 match stays the best score. The goal at cycle 303 stays the latest goal. The 2–0 match stays the best result on goals conceded. This is not a win. The 12-match block has not started. That dribble is not put back.

## Round 155 patch

For 6 cycles after a dribble past `x` 18, the dribbler stays on the ball when it is past `x` 24, he is within 11 m, and no opponent can kick it. Nobody else is sent. At cycle 611, #5 was 2.0 m from (`x` 27.1, `y` −2.1). By cycle 617 the ball was at (`x` 36.7, `y` 1.2). Failure mode: that chase was the one that met the keeper’s clearance, and staying on the dribble leaves the goal open.

## Round 155 result

`2026-10-22_07-17-23`. MINE 1–0 SIMPLE. FULL 8–0 MINE. Helios scored 8 from 9. We shot once, at cycle 1165, from (`x` 46.9, `y` −7.6), angle 39. The ball reached (`x` 50.6, `y` −4.4) and did not score. Pass progress is 4.1. Against Agent2 the same build won 1–0, so the dribbler stay stays. The 1–4 match stays the best score. The goal at cycle 303 stays the latest goal. The 2–0 match stays the best result on goals conceded. This is not a win. The 12-match block has not started.

## Round 156 patch

When a wide one-touch is 20 degrees or more, the inside arrival does not exist, and the ball is outside `|y|` 6, the ball is dribbled 4 m forward to `y = ball.y() * 0.5` instead of being shot. The inside kick that already has an arrival stays. The angle-18 goal still shoots. At cycle 1165, #5 shot from (`x` 46.9, `y` −7.6), angle 39, and the ball reached (`x` 50.6, `y` −4.4). Failure mode: that shot was the one that scored, and the dribble leaves it short.

## Round 156 result

`2026-10-22_07-21-34`. SIMPLE 0–4 MINE. MINE 0–6 FULL. Helios scored 6 from 6. We did not shoot. Pass progress is 4.5. The ball reached (`x` 25.0, `y` −9.4). At cycle 1317, #5 dribbled from (`x` 24.0, `y` 4.2) toward `x` 28.0, with the nearest opponent 1.8 m away. Three cycles later the ball was at (`x` 24.7, `y` −3.3) and Helios took it. Against Agent2 the same build won 4–0, so the wide-angle dribble stays. The 1–4 match stays the best score. The goal at cycle 303 stays the latest goal. The 2–0 match stays the best result on goals conceded. This is not a win. The 12-match block has not started.

## Round 157 patch

In the empty search, when the ball is past `x` 20 and the nearest opponent is at most 2 m, the ball is kicked 4 m forward to `y = ball.y() * 0.5` if that stoppable arrival exists. Otherwise the dribble stays. At cycle 1317, #5 dribbled from (`x` 24.0, `y` 4.2) and the ball was at (`x` 24.7, `y` −3.3) three cycles later. Failure mode: that dribble was the one that beat the opponent, and the kick runs to him.

## Round 157 result

`2026-10-22_07-25-54`. MINE 1–0 SIMPLE. MINE 0–5 FULL. Helios scored 5 from 5. We did not shoot. Pass progress is 3.1. The ball reached (`x` 40.3, `y` 6.0) and the keeper had it. At cycle 293, #4 passed from (`x` 28.1, `y` −6.4) toward `x` 28.7, with the nearest opponent 2.6 m away. Against Agent2 the same build won 1–0, so the 4 m kick stays. The 1–4 match stays the best score. The goal at cycle 303 stays the latest goal. The 2–0 match stays the best result on goals conceded. This is not a win. The 12-match block has not started.

## Round 158 patch

A chosen pass past `x` 24 that gains under 2 m, with the nearest opponent inside 3 m, is a 4 m dribble to `y = ball.y() * 0.5` instead. The dribble that already requires the opponent inside 1.2 m stays. The dribble past `x` 24 that already requires the opponent inside 1.5 m and `|y|` 4 stays. At cycle 293, #4 passed from (`x` 28.1, `y` −6.4) toward `x` 28.7, with the nearest opponent 2.6 m away. Failure mode: that pass was the one that reached a teammate, and the dribble runs into the opponent.

## Round 158 result

`2026-10-22_07-30-28`. SIMPLE 0–0 MINE. FULL 6–0 MINE. Against Agent2 there were two path shots and no goal, so the short-pass dribble is removed. Helios scored 6 from 6. We shot once, at cycle 844, from (`x` 32.2, `y` −1.3), angle 0. The ball reached (`x` 46.5, `y` −1.4) and the keeper had it. Pass progress is 8.5. The 1–4 match stays the best score. The goal at cycle 303 stays the latest goal. The 2–0 match stays the best result on goals conceded. This is not a win. The 12-match block has not started.

## Round 159 patch

In the post band, when the ball is at most `x` 36 and the post one-touch returns nothing, the ball is dribbled 4 m forward to `y = ball.y() * 0.5` instead of being shot at the center. The center shot past `x` 44 stays. The post fallback past `x` 36 stays. At cycle 844, #5 shot from (`x` 32.2, `y` −1.3), angle 0, and the ball reached (`x` 46.5, `y` −1.4). Failure mode: that shot was the one that beat the keeper, and the dribble leaves it short.

## Round 159 result

`2026-10-22_07-36-21`. MINE 2–0 SIMPLE. MINE 0–7 FULL. Helios scored 7 from 7. We did not shoot. Pass progress is 3.9. The ball reached (`x` 41.0, `y` 19.2). At cycle 302, #5 passed from (`x` 13.7, `y` −4.0) toward `x` 22.4, with the nearest opponent 1.1 m away. Helios played it out to `y` 19. Against Agent2 the same build won 2–0, so the post-band dribble stays. The 1–4 match stays the best score. The goal at cycle 303 stays the latest goal. The 2–0 match stays the best result on goals conceded. This is not a win. The 12-match block has not started.

## Round 160 patch

A chosen pass with the ball between `x` 12 and `x` 18, the nearest opponent inside 1.2 m, and a gain of 2 m or more, is a 4 m dribble to `y = ball.y() * 0.5`. Past `x` 18 the pass stays. The dribble for a gain under 2 m stays. At cycle 302, #5 passed from (`x` 13.7, `y` −4.0) toward `x` 22.4, with the nearest opponent 1.1 m away, and Helios played it out to `y` 19. Failure mode: that pass was the one that reached a teammate, and the dribble runs into the opponent.

## Round 160 result

`2026-10-22_07-41-00`. MINE 2–0 SIMPLE. MINE 0–6 FULL. Helios scored 6 from 6. Pass progress is 7.3. The ball reached (`x` 52.6, `y` −5.4). At cycle 1041, #5 shot from (`x` 50.8, `y` −13.7), angle 78, and the keeper caught it. Against Agent2 the same build won 2–0, so the midfield dribble stays. The 1–4 match stays the best score. The goal at cycle 303 stays the latest goal. The 2–0 match stays the best result on goals conceded. This is not a win. The 12-match block has not started.

## Round 161 patch

In the empty search, when the one-touch past `x` 28 is 20 degrees or more and the ball is outside `|y|` 6, the ball is dribbled 4 m forward to `y = ball.y() * 0.5` instead of being shot. The wide-angle dribble inside the shot release stays. The shot from (`x` 39.1, `y` 3.8) at angle −1 stays. The goal at angle 18 still shoots. At cycle 1041, #5 shot from (`x` 50.8, `y` −13.7), angle 78, and the keeper caught the ball at (`x` 52.6, `y` −5.4). Failure mode: that shot was the one that beat the keeper, and the dribble leaves it short.

## Round 161 result

`2026-10-22_07-46-55`. MINE 1–0 SIMPLE. MINE 0–6 FULL. Helios scored 6 from 6. We did not shoot. Pass progress is 7.1. The ball reached (`x` 47.0, `y` 26.2). At cycle 1350, #5 passed from (`x` 29.5, `y` −19.6) toward `x` 35.1, with the nearest opponent 2.3 m away. Helios took it at (`x` 36.7, `y` −10.5). Against Agent2 the same build won 1–0, so the empty-search wide dribble stays. The 1–4 match stays the best score. The goal at cycle 303 stays the latest goal. The 2–0 match stays the best result on goals conceded. This is not a win. The 12-match block has not started.

## Round 162 patch

A chosen pass past `x` 24 and outside `|y|` 14 is a 4 m dribble to `y = ball.y() * 0.5`. The byline inside kick past `x` 36 stays. The dribble past `x` 24 that already requires the opponent inside 1.5 m and `|y|` 4 stays. At cycle 1350, #5 passed from (`x` 29.5, `y` −19.6) toward `x` 35.1, with the nearest opponent 2.3 m away, and Helios took it at (`x` 36.7, `y` −10.5). Failure mode: that pass was the one that reached a teammate, and the dribble runs into the opponent.

## Round 162 result

`2026-10-22_07-51-53`. SIMPLE 0–0 MINE. FULL 6–0 MINE. Against Agent2 there were no path shots and no goal, so the sideline dribble is removed. Helios scored 6 from 6. We did not shoot. Pass progress is 4.5. The ball reached (`x` 49.9, `y` −30.1). At cycle 956, #3 kicked from (`x` 44.5, `y` −32.1) toward `x` 49.5, with the nearest opponent 0.6 m away. Helios kept the ball on the sideline. The 1–4 match stays the best score. The goal at cycle 303 stays the latest goal. The 2–0 match stays the best result on goals conceded. This is not a win. The 12-match block has not started.

## Round 163 patch

In the byline inside kick, when the nearest opponent is inside 1.2 m, the ball is dribbled 4 m forward to `y = ball.y() * 0.5` instead of being kicked, even if the stoppable arrival exists. The `|y|` 14 test and the `x` 36 gate stay. The dribble when the arrival is missing stays. At cycle 956, #3 kicked from (`x` 44.5, `y` −32.1) toward `x` 49.5, with the nearest opponent 0.6 m away, and Helios kept the ball on the sideline. Failure mode: that kick was the one that beat the opponent, and the dribble stays on the sideline.

## Round 163 result

`2026-10-22_07-56-43`. MINE 2–0 SIMPLE. FULL 5–0 MINE. Helios scored 5 from 5. We shot once, at cycle 121, from (`x` 34.0, `y` −4.1), angle 2. The ball reached (`x` 48.8, `y` −3.7) and the keeper caught it. Pass progress is 8.9. Against Agent2 the same build won 2–0, so the close byline dribble stays. The 1–4 match stays the best score. The goal at cycle 303 stays the latest goal. The 2–0 match stays the best result on goals conceded. This is not a win. The 12-match block has not started.

## Round 164 patch

In the mid band, when the far-post one-touch is under 10 degrees, the ball is kicked inside if that stoppable arrival exists. Otherwise the shot stays. The `|y|` 2.5 test stays. The wide under-10 inside kick stays. At cycle 121, #3 shot from (`x` 34.0, `y` −4.1), angle 2, and the ball reached (`x` 48.8, `y` −3.7). Failure mode: that shot was the one that beat the keeper, and the inside kick leaves it short.

## Round 164 result

`2026-10-22_08-01-23`. MINE 1–0 SIMPLE. MINE 0–7 FULL. Helios scored 7 from 7. We did not shoot. Pass progress is 2.6. The ball reached (`x` 36.0, `y` −14.1). At cycle 714, #3 passed from (`x` 23.5, `y` −6.8) toward `x` 36.0, with the nearest opponent 1.6 m away. Helios took it at (`x` 34.0, `y` −6.8). Against Agent2 the same build won 1–0, so the mid-band inside kick stays. The 1–4 match stays the best score. The goal at cycle 303 stays the latest goal. The 2–0 match stays the best result on goals conceded. This is not a win. The 12-match block has not started.

## Round 165 patch

A chosen pass with the ball past `x` 20 and at most `x` 24, outside `|y|` 6, and the nearest opponent inside 2 m, is a 4 m dribble to `y = ball.y() * 0.5`. The dribble past `x` 24 stays. The 18 m retarget stays at a gain under 12 m. At cycle 714, #3 passed from (`x` 23.5, `y` −6.8) toward `x` 36.0, with the nearest opponent 1.6 m away, and Helios took it at (`x` 34.0, `y` −6.8). Failure mode: that pass was the one that reached a teammate, and the dribble runs into the opponent.

## Round 165 result

`2026-10-22_08-05-48`. SIMPLE 0–2 MINE. FULL 7–0 MINE. Helios scored 7 from 7. Pass progress is 3.4. The ball reached (`x` 52.5, `y` −9.2) and went out for a goal kick. At cycle 1075, #3 kicked from (`x` 48.0, `y` −31.8) toward `x` 50.5, with the nearest opponent 1.5 m away. Against Agent2 the same build won 2–0, so the dribble between `x` 20 and `x` 24 stays. The 1–4 match stays the best score. The goal at cycle 303 stays the latest goal. The 2–0 match stays the best result on goals conceded. This is not a win. The 12-match block has not started.

## Round 166 patch

In the byline inside kick, when the ball is past `x` 46 and the opponent is outside 1.2 m, a one-touch at the near post is tried before the inside kick. If that one-touch exists, it is shot. Otherwise the inside kick stays. The close dribble inside 1.2 m stays. `_inside` stays. At cycle 1075, #3 kicked from (`x` 48.0, `y` −31.8) toward `x` 50.5, and the ball went out at (`x` 52.5, `y` −9.2). Failure mode: that kick was the one that crossed the line inside the post, and the near-post shot misses wide.

## Round 166 result

`2026-10-22_08-11-25`. MINE 0–0 SIMPLE. MINE 0–7 FULL. Against Agent2 there was one path shot and no goal, so the near-post one-touch is removed. Helios scored 7 from 7. We shot once, at cycle 659, from (`x` 31.6, `y` −0.1), angle 0. The ball reached (`x` 45.9, `y` 0.2) and the keeper caught it. Pass progress is 5.1. The 1–4 match stays the best score. The goal at cycle 303 stays the latest goal. The 2–0 match stays the best result on goals conceded. This is not a win. The 12-match block has not started.

## Round 167 patch

When a one-touch is under 10 degrees and the ball is past `x` 30 and at most `x` 32, inside `|y|` 2, the ball is kicked inside if that stoppable arrival exists. Otherwise the shot stays. The post band still starts at `x` 32. The angle-0 goal from `x` 44 still shoots. At cycle 659, #3 shot from (`x` 31.6, `y` −0.1), angle 0, and the ball reached (`x` 45.9, `y` 0.2). Failure mode: that shot was the one that beat the keeper, and the inside kick leaves it short.

## Round 167 result

`2026-10-22_08-16-26`. MINE 4–0 SIMPLE. MINE 0–5 FULL. Helios scored 5 from 5. We shot once, at cycle 1216, from (`x` 33.6, `y` −4.1), angle 2. The ball reached (`x` 48.5, `y` −3.3) and the keeper caught it. Pass progress is 7.8. Against Agent2 the same build won 4–0, so the inside kick between `x` 30 and `x` 32 stays. The 1–4 match stays the best score. The goal at cycle 303 stays the latest goal. The 2–0 match stays the best result on goals conceded. This is not a win. The 12-match block has not started.

## Round 168 patch

In the mid band, when the far-post touch is under 10 degrees and the inside arrival does not exist, the ball is dribbled 4 m forward to `y = ball.y() * 0.5` instead of being shot. The kick when the arrival exists stays. The `|y|` 2.5 test stays. At cycle 1216, #3 shot from (`x` 33.6, `y` −4.1), angle 2, and the ball reached (`x` 48.5, `y` −3.3). Failure mode: that shot was the one that beat the keeper, and the dribble leaves it short.

## Round 168 result

`2026-10-22_08-21-18`. SIMPLE 0–2 MINE. MINE 0–4 FULL. Helios scored 4 from 4. We did not shoot. Pass progress is 8.5. The ball reached (`x` 30.4, `y` −1.9). At cycle 86, #4 passed from (`x` 21.0, `y` 1.2) toward `x` 25.0, with the nearest opponent 1.7 m away. Helios took it. Against Agent2 the same build won 2–0, so the mid-band dribble stays. The 1–4 match stays the best score. The goal at cycle 303 stays the latest goal. The 2–0 match stays the best result on goals conceded. This is not a win. The 12-match block has not started.

## Round 169 patch

A chosen pass past `x` 18 and at most `x` 24, inside `|y|` 6, with the nearest opponent inside 2 m and a gain under 6 m, is a 4 m dribble to `y = ball.y() * 0.5`. The dribble between `x` 20 and `x` 24 that already requires `|y|` 6 stays. The dribble for a gain under 2 m stays. At cycle 86, #4 passed from (`x` 21.0, `y` 1.2) toward `x` 25.0, with the nearest opponent 1.7 m away, and Helios took it. Failure mode: that pass was the one that reached a teammate, and the dribble runs into the opponent.

## Round 169 result

`2026-10-22_08-26-22`. SIMPLE 0–0 MINE. FULL 6–0 MINE. Against Agent2 there was one path shot and no goal, so the central short-pass dribble is removed. Helios scored 6 from 6. We did not shoot. Pass progress is 6.0. The ball reached (`x` 21.4, `y` −7.6). At cycle 217, #5 dribbled from (`x` 17.7, `y` −5.7) toward `x` 21.6, with the nearest opponent 0.7 m away. Helios played it out to the sideline. The 1–4 match stays the best score. The goal at cycle 303 stays the latest goal. The 2–0 match stays the best result on goals conceded. This is not a win. The 12-match block has not started.

## Round 170 patch

After a dribble, when the ball is past `x` 15 and the same player is within 4 m, he stays for 6 cycles even if the opponent can kick the ball. The stay that already requires the ball past `x` 24 stays. At cycle 217, #5 dribbled from (`x` 17.7, `y` −5.7) toward `x` 21.6, with the nearest opponent 0.7 m away, and Helios played the ball out. Failure mode: that player was the one who should have left the ball, and the stay blocks a teammate.

## Round 170 result

`2026-10-22_08-31-44`. SIMPLE 0–1 MINE. FULL 6–1 MINE. Helios scored 6 from 7. We scored once. At cycle 1109, #5 shot from (`x` 48.4, `y` −14.0), angle 64. The ball reached (`x` 52.1, `y` −6.6) and the goal was at cycle 1114. Pass progress is 6.9. Against Agent2 the same build won 1–0, so the close dribbler stay stays. The 1–4 match stays the best score, because Helios scored 6. This goal is the latest goal. The 2–0 match stays the best result on goals conceded. This is not a win. The 12-match block has not started.

## Round 171 patch

When the 18 m retarget is refused and the ball is past `x` 24 and inside `|y|` 6, and the remaining pass gains under 10 m, the ball is dribbled 4 m forward to `y = ball.y() * 0.5`. The refused dribble that already requires `|y|` 8 stays. The angle-64 goal still shoots. At cycle 1497, the pass from (`x` 26.4, `y` −4.4) toward `x` 34.4, with the nearest opponent 3.3 m away, stayed. Failure mode: that pass was the one that reached a teammate, and the dribble runs into the opponent.

## Round 171 result

`2026-10-22_08-36-48`. MINE 0–0 SIMPLE. MINE 0–6 FULL. Against Agent2 there were two path shots and no goal, so the refused central dribble is removed. Helios scored 6 from 6. We did not shoot. Pass progress is 5.2. The ball reached (`x` 30.0, `y` −6.0). At cycle 254, #5 passed from (`x` 24.3, `y` −3.3) toward `x` 28.3, with the nearest opponent 0.7 m away. The 1–4 match stays the best score. The goal at cycle 1114, the shot from (`x` 48.4, `y` −14.0) at angle 64, stays the latest goal. The 2–0 match stays the best result on goals conceded. This is not a win. The 12-match block has not started.

## Round 172 patch

A chosen pass past `x` 24, inside `|y|` 4, with the nearest opponent inside 1.2 m and a gain under 6 m, is a 4 m dribble to `y = ball.y() * 0.5`. The dribble past `x` 24 that already requires `|y|` 4 and the opponent inside 1.5 m stays. The angle-64 goal still shoots. At cycle 254, #5 passed from (`x` 24.3, `y` −3.3) toward `x` 28.3, with the nearest opponent 0.7 m away. Failure mode: that pass was the one that reached a teammate, and the dribble runs into the opponent.

## Round 172 result

`2026-10-22_08-41-15`. SIMPLE 0–2 MINE. FULL 6–0 MINE. Helios scored 6 from 6. We shot once, at cycle 645, from (`x` 34.4, `y` −4.2), angle 8. The ball reached (`x` 48.1, `y` −2.0) and the keeper caught it. Pass progress is 8.0. Against Agent2 the same build won 2–0, so the close dribble past `x` 24 stays. The 1–4 match stays the best score. The goal at cycle 1114, the shot from (`x` 48.4, `y` −14.0) at angle 64, stays the latest goal. The 2–0 match stays the best result on goals conceded. This is not a win. The 12-match block has not started.

## Round 173 patch

The one-touch before a chosen pass or dribble, when the ball is in the mid band and the angle is under 10 degrees, is a 4 m dribble to `y = ball.y() * 0.5` instead of a shot. The one-touch outside the mid band stays. The mid-band kick inside the shot release stays. The angle-64 goal still shoots. At cycle 645, #5 shot from (`x` 34.4, `y` −4.2), angle 8, and the ball reached (`x` 48.1, `y` −2.0). Failure mode: that shot was the one that beat the keeper, and the dribble leaves it short.

## Round 173 result

`2026-10-22_08-46-18`. SIMPLE 0–3 MINE. FULL 7–0 MINE. Helios scored 7. We did not shoot. Pass progress is 7.7. The ball reached (`x` 52.5, `y` −15.9) and went out for a goal kick. It had been on the sideline at (`x` 31.6, `y` −34.0), with #3 within 1 m. Against Agent2 the same build won 3–0, so the mid-band one-touch dribble stays. The 1–4 match stays the best score. The goal at cycle 1114, the shot from (`x` 48.4, `y` −14.0) at angle 64, stays the latest goal. The 2–0 match stays the best result on goals conceded. This is not a win. The 12-match block has not started.

## Round 174 patch

In the empty search, when the ball is past `x` 28 and outside `|y|` 20, the ball is dribbled 4 m forward to `y = ball.y() * 0.5`. The inside kick for a ball outside `|y|` 10 stays when the ball is not past `x` 28 or is inside `|y|` 20. The byline inside kick that starts at `x` 36 stays. The angle-64 goal still shoots. The ball left (`x` 31.6, `y` −34.0) and went out at (`x` 52.5, `y` −15.9). Failure mode: that path was the one that crossed the line inside the post, and the dribble stays on the sideline.

## Round 174 result

`2026-10-22_08-51-42`. MINE 0–0 SIMPLE. MINE 0–5 FULL. Against Agent2 there were three path shots and no goal, so the sideline dribble is removed. Helios scored 5 from 5. We did not shoot. Pass progress is 3.9. The ball reached (`x` 36.2, `y` −3.9). At cycle 1160, #3 passed from (`x` 35.2, `y` −3.4) toward `x` 40.2, with the nearest opponent 1.1 m away. Both sides kicked, and the ball came back. The 1–4 match stays the best score. The goal at cycle 1114, the shot from (`x` 48.4, `y` −14.0) at angle 64, stays the latest goal. The 2–0 match stays the best result on goals conceded. This is not a win. The 12-match block has not started.

## Round 175 patch

The player who just passed, when the ball is past `x` 30 and he is within 4 m, stays for 4 cycles even if the opponent can kick the ball. The old stay past `x` 36 stays removed. The angle-64 goal still shoots. At cycle 1160, #3 passed from (`x` 35.2, `y` −3.4) toward `x` 40.2, with the nearest opponent 1.1 m away. Both sides kicked, and the ball came back. Failure mode: that passer was the one who should have left the ball, and the stay blocks a teammate.

## Round 175 result

`2026-10-22_08-56-53`. MINE 0–0 SIMPLE. FULL 6–1 MINE. Against Agent2 there were no path shots and no goal, so the close passer stay is removed. Helios scored 6 from 6. We scored once. At cycle 683, #5 shot from (`x` 47.7, `y` −14.1), angle 61, and the goal was at cycle 688. Pass progress is 5.8. The 1–4 match stays the best score, because Helios scored 6. This goal is the latest goal. The shot from (`x` 48.4, `y` −14.0) at angle 64 is the same kind of shot and still stays. The 2–0 match stays the best result on goals conceded. This is not a win. The 12-match block has not started.

## Round 176 patch

A chosen pass between `x` 15 and `x` 20, with the nearest opponent inside 1.2 m, is a 4 m dribble to `y = ball.y() * 0.5` even when that pass is already committed. The midfield dribble for a new pass stays. The angle-61 goal and the angle-64 goal still shoot. At cycle 1160, the pass from (`x` 18.0, `y` −5.3) toward `x` 25.8, with the nearest opponent 0.8 m away, stayed. Failure mode: that pass was the one that reached a teammate, and the dribble runs into the opponent.

## Round 176 result

`2026-10-22_09-02-08`. MINE 2–0 SIMPLE. FULL 4–0 MINE. Helios scored 4 from 4. We did not shoot. Pass progress is 3.5. The ball reached (`x` 35.5, `y` −2.1). At cycle 953, #5 passed from (`x` 20.9, `y` −6.3) toward `x` 29.7, with the nearest opponent 2.6 m away. Helios took it. Against Agent2 the same build won 2–0, so the committed dribble stays. The 1–4 match stays the best score. The goal at cycle 688, the shot from (`x` 47.7, `y` −14.1) at angle 61, stays the latest goal. The 2–0 match stays the best result on goals conceded. This is not a win. The 12-match block has not started.

## Round 177 patch

Between `x` 20 and `x` 24, outside `|y|` 6, when the nearest opponent is at least 2 m and inside 3 m, the pass is a 4 m dribble to `y = ball.y() * 0.5`. The dribble for an opponent inside 2 m stays. The angle-61 goal and the angle-64 goal still shoot. At cycle 953, #5 passed from (`x` 20.9, `y` −6.3) toward `x` 29.7, with the nearest opponent 2.6 m away, and Helios took it. Failure mode: that pass was the one that reached a teammate, and the dribble runs into the opponent.

## Round 177 result

`2026-10-22_09-07-02`. SIMPLE 0–2 MINE. FULL 6–0 MINE. Helios scored 6 from 6. We did not shoot. Pass progress is 5.0. The ball reached (`x` 27.5, `y` −16.7) and went out. At cycle 745, #3 dribbled from (`x` 24.9, `y` −10.4) toward `x` 28.9, with the nearest opponent 0.9 m away. The ball went wider and out. Against Agent2 the same build won 2–0, so the dribble for an opponent between 2 m and 3 m stays. The 1–4 match stays the best score. The goal at cycle 688, the shot from (`x` 47.7, `y` −14.1) at angle 61, stays the latest goal. The 2–0 match stays the best result on goals conceded. This is not a win. The 12-match block has not started.

## Round 178 patch

Past `x` 24, outside `|y|` 8, with the nearest opponent inside 1.5 m, the 4 m step to `y = ball.y() * 0.5` is a kick when the stoppable arrival exists. Otherwise the dribble stays. Between `|y|` 4 and `|y|` 8 the dribble stays. The angle-61 goal and the angle-64 goal still shoot. At cycle 745, #3 dribbled from (`x` 24.9, `y` −10.4) toward `x` 28.9, with the nearest opponent 0.9 m away, and the ball went out at `y` −16.7. Failure mode: that dribble was the one that should have stayed on the ball, and the kick rolls past the opponent.

## Round 178 result

`2026-10-22_09-12-20`. MINE 4–0 SIMPLE. FULL 6–0 MINE. Helios scored 6 from 6. We did not shoot. Pass progress is 3.5. The ball reached (`x` 52.4, `y` −27.0) and went out. At cycle 656, #3 dribbled from (`x` 15.3, `y` −5.1) toward `x` 19.3, with the nearest opponent 0.6 m away. That is the committed dribble, and it stays. At cycle 315, #5 passed from (`x` 23.6, `y` −3.5) toward `x` 27.6, with the nearest opponent 0.6 m away, and Helios took it. Against Agent2 the same build won 4–0, so the kick outside `|y|` 8 stays. The 1–4 match stays the best score. The goal at cycle 688, the shot from (`x` 47.7, `y` −14.1) at angle 61, stays the latest goal. The 2–0 match stays the best result on goals conceded. This is not a win. The 12-match block has not started.

## Round 179 patch

Between `x` 20 and `x` 24, inside `|y|` 4, when the nearest opponent is inside 1.2 m and the pass gains at least 2 m and under 6 m, the pass is a 4 m dribble to `y = ball.y() * 0.5`. The close dribble past `x` 24 stays. The dribbles outside `|y|` 6 stay. The angle-61 goal and the angle-64 goal still shoot. At cycle 315, #5 passed from (`x` 23.6, `y` −3.5) toward `x` 27.6, with the nearest opponent 0.6 m away, and Helios took it. Failure mode: that pass was the one that reached a teammate, and the dribble runs into the opponent.

## Round 179 result

`2026-10-22_09-18-03`. MINE 3–0 SIMPLE. FULL 6–0 MINE. Helios scored 6 from 6. We did not shoot. Pass progress is 3.3. The ball reached (`x` 50.0, `y` −30.6) and went out. At cycle 365, #5 passed from (`x` 22.2, `y` −4.1) toward `x` 26.2, with the nearest opponent 1.2 m away. The ball went to the touchline. Against Agent2 the same build won 3–0, so the dribble inside `|y|` 4 stays. The 1–4 match stays the best score. The goal at cycle 688, the shot from (`x` 47.7, `y` −14.1) at angle 61, stays the latest goal. The 2–0 match stays the best result on goals conceded. This is not a win. The 12-match block has not started.

## Round 180 patch

Between `x` 20 and `x` 24, where `|y|` is greater than 4 and at most 6, when the nearest opponent is inside 1.5 m and the pass gains under 6 m, the pass is a 4 m dribble to `y = ball.y() * 0.5`. The dribble inside `|y|` 4 stays. The dribbles outside `|y|` 6 stay. The angle-61 goal and the angle-64 goal still shoot. At cycle 365, #5 passed from (`x` 22.2, `y` −4.1) toward `x` 26.2, with the nearest opponent 1.2 m away, and the ball went out at `y` −30.6. Failure mode: that pass was the one that reached a teammate, and the dribble runs into the opponent.

## Round 180 result

`2026-10-22_09-23-51`. MINE 3–0 SIMPLE. FULL 4–0 MINE. Helios scored 4 from 4. We did not shoot. Pass progress is 4.2. The ball reached (`x` 49.6, `y` 20.7). At cycle 464, #5 dribbled from (`x` 8.4, `y` 2.7) toward `x` 12.5, with the nearest opponent 0.6 m away. The ball coasted to the byline and Helios took it. That is the under-2 m dribble, and it stays. At cycle 1393, #3 dribbled from (`x` 21.3, `y` −4.8) toward `x` 25.3, with the nearest opponent 0.6 m away, and Helios took it. Against Agent2 the same build won 3–0, so the dribble for `|y|` from 4 to 6 stays. The 1–4 match stays the best score. The goal at cycle 688, the shot from (`x` 47.7, `y` −14.1) at angle 61, stays the latest goal. The 2–0 match stays the best result on goals conceded. This is not a win. The 12-match block has not started.

## Round 181 patch

Between `x` 20 and `x` 24, where `|y|` is greater than 4 and at most 6, when the nearest opponent is inside 1.2 m and the pass gains under 6 m, the 4 m step to `y = ball.y() * 0.5` is a kick when the stoppable arrival exists. Otherwise the dribble stays. From 1.2 m to 1.5 m the dribble stays. The angle-61 goal and the angle-64 goal still shoot. At cycle 1393, #3 dribbled from (`x` 21.3, `y` −4.8) toward `x` 25.3, with the nearest opponent 0.6 m away, and Helios took it. Failure mode: that dribble was the one that should have stayed on the ball, and the kick rolls past the opponent.

## Round 181 result

`2026-10-22_09-29-43`. SIMPLE 0–2 MINE. MINE 0–7 FULL. Helios scored 7. Their path scored 6 from 6. We shot once and did not score. Pass progress is 7.4. The ball reached (`x` 46.9, `y` −3.5). At cycle 978, #3 shot from (`x` 31.9, `y` −3.5), angle 0, and the keeper had it. Against Agent2 the same build won 2–0, so the kick inside 1.2 m stays. The 1–4 match stays the best score. The goal at cycle 688, the shot from (`x` 47.7, `y` −14.1) at angle 61, stays the latest goal. The 2–0 match stays the best result on goals conceded. This is not a win. The 12-match block has not started.

## Round 182 patch

Between `x` 30 and `x` 32, when `|y|` is at least 2 and at most 4 and the shot angle is under 10 degrees, the touch is an inside kick when the stoppable arrival exists. Otherwise the shot stays. The inside kick for `|y|` under 2 stays. The angle-0 goal from `x` 44 still shoots. The angle-61 goal and the angle-64 goal still shoot. At cycle 978, #3 shot from (`x` 31.9, `y` −3.5), angle 0, and the keeper had the ball at (`x` 46.9, `y` −3.5). Failure mode: that shot was the one that beat the keeper, and the inside kick is caught instead.

## Round 182 result

`2026-10-22_09-34-54`. SIMPLE 0–1 MINE. MINE 0–5 FULL. Helios scored 5 from 5. We did not score. Pass progress is 5.6. The ball reached (`x` 46.5, `y` −2.3). At cycle 1319, #5 shot from (`x` 31.5, `y` −4.0), angle 6, and the keeper had it. The stoppable arrival was missing, so the shot stayed. Against Agent2 the same build won 1–0, so the inside kick for `|y|` from 2 to 4 stays. The 1–4 match stays the best score. The goal at cycle 688, the shot from (`x` 47.7, `y` −14.1) at angle 61, stays the latest goal. The 2–0 match stays the best result on goals conceded. This is not a win. The 12-match block has not started.

## Round 183 patch

Between `x` 30 and `x` 32, when `|y|` is at least 2 and at most 4 and the shot angle is under 10 degrees, a missing stoppable inside arrival is a 4 m dribble to `y = ball.y() * 0.5`. The kick when that arrival exists stays. The shot for `|y|` under 2 stays when its arrival is missing. The angle-0 goal from `x` 44 still shoots. The angle-61 goal and the angle-64 goal still shoot. At cycle 1319, #5 shot from (`x` 31.5, `y` −4.0), angle 6, and the keeper had the ball at (`x` 46.5, `y` −2.3). Failure mode: that shot was the one that beat the keeper, and the dribble stays short of the goal.

## Round 183 result

`2026-10-22_09-40-50`. MINE 1–0 SIMPLE. MINE 0–6 FULL. Helios scored 6 from 6. We did not shoot. Pass progress is 8.9. The ball reached (`x` 37.0, `y` −30.4). At cycle 559, #5 passed from (`x` 19.9, `y` −7.0) toward `x` 26.3, with the nearest opponent 3.7 m away. The ball went to the sideline and Helios took it. Against Agent2 the same build won 1–0, so the dribble for a missing inside arrival stays. The 1–4 match stays the best score. The goal at cycle 688, the shot from (`x` 47.7, `y` −14.1) at angle 61, stays the latest goal. The 2–0 match stays the best result on goals conceded. This is not a win. The 12-match block has not started.

## Round 184 patch

Between `x` 15 and `x` 20, outside `|y|` 6, when the nearest opponent is at least 1.2 m and inside 4 m and the pass gains under 8 m, the pass is a 4 m dribble to `y = ball.y() * 0.5`. The committed dribble for an opponent inside 1.2 m stays. The angle-61 goal and the angle-64 goal still shoot. At cycle 559, #5 passed from (`x` 19.9, `y` −7.0) toward `x` 26.3, with the nearest opponent 3.7 m away, and the ball went out at `y` −30.4. Failure mode: that pass was the one that reached a teammate, and the dribble runs into the opponent.

## Round 184 result

`2026-10-22_09-45-55`. SIMPLE 0–4 MINE. MINE 0–5 FULL. Helios scored 5. Their path scored 5 from 6. We did not shoot. Pass progress is 6.8. The ball reached (`x` 26.8, `y` −11.1). At cycle 984, #5 passed from (`x` 24.4, `y` −7.7) toward `x` 29.4, with the nearest opponent 3.3 m away. Helios took it and played it back. Against Agent2 the same build won 4–0, so the dribble outside `|y|` 6 between `x` 15 and `x` 20 stays. The 1–4 match stays the best score. The goal at cycle 688, the shot from (`x` 47.7, `y` −14.1) at angle 61, stays the latest goal. The 2–0 match stays the best result on goals conceded. This is not a win. The 12-match block has not started.

## Round 185 patch

Between `x` 20 and `x` 25, outside `|y|` 6, when the nearest opponent is at least 3 m and inside 4 m and the pass gains under 8 m, the pass is a 4 m dribble to `y = ball.y() * 0.5`. The dribbles for an opponent inside 3 m stay, and they still stop at `x` 24. The angle-61 goal and the angle-64 goal still shoot. At cycle 984, #5 passed from (`x` 24.4, `y` −7.7) toward `x` 29.4, with the nearest opponent 3.3 m away, and Helios took it. Failure mode: that pass was the one that reached a teammate, and the dribble runs into the opponent.

## Round 185 result

`2026-10-22_09-51-46`. SIMPLE 0–1 MINE. MINE 1–7 FULL. Helios scored 7. Their path scored 7 from 8. We scored once. At cycle 1247, #4 shot from (`x` 39.3, `y` −2.1), angle 20, and the goal was at cycle 1254. The ball reached (`x` 51.8, `y` 2.4). Pass progress is 4.1. This goal is the latest goal. The shot from (`x` 47.7, `y` −14.1) at angle 61 still stays. Against Agent2 the same build won 1–0, so the dribble for an opponent from 3 m to 4 m stays. The 1–4 match stays the best score, because Helios scored 7. The 2–0 match stays the best result on goals conceded. This is not a win. The 12-match block has not started.

## Round 186 patch

Past `x` 36, outside `|y|` 14, when the nearest opponent is at least 1.2 m and inside 1.5 m, the touch is a 4 m dribble to `y = ball.y() * 0.5` even if the inside arrival exists. The dribble for an opponent inside 1.2 m stays. The inside kick when the opponent is at least 1.5 m stays. The angle-20 goal from (`x` 39.3, `y` −2.1) still shoots. At cycle 1231, the kick from (`x` 40.2, `y` −17.6) toward `x` 45.2, with the nearest opponent 1.4 m away, was taken at `y` −16.6. Failure mode: that inside kick was the one that found a teammate, and the dribble stays on the byline.

## Round 186 result

`2026-10-22_09-58-04`. SIMPLE 0–1 MINE. FULL 6–0 MINE. Helios scored 6 from 6. We did not shoot. Pass progress is 5.0. The ball reached (`x` 22.6, `y` −7.2). At cycle 976, #5 dribbled from (`x` 19.4, `y` −1.3) toward `x` 23.4, with the nearest opponent 0.8 m away. The ball went out to `y` −7.6 and Helios took it. Against Agent2 the same build won 1–0, so the byline dribble from 1.2 m to 1.5 m stays. The latest goal stays the shot from (`x` 39.3, `y` −2.1) at angle 20. The 1–4 match stays the best score. The 2–0 match stays the best result on goals conceded. This is not a win. The 12-match block has not started.

## Round 187 patch

Between `x` 15 and `x` 20, inside `|y|` 4, when the nearest opponent is inside 1.2 m, the 4 m step to `y = ball.y() * 0.5` is a kick when the stoppable arrival exists. Otherwise the committed dribble stays. Outside `|y|` 4 the committed dribble stays. The angle-20 goal still shoots. At cycle 976, #5 dribbled from (`x` 19.4, `y` −1.3) toward `x` 23.4, with the nearest opponent 0.8 m away, and the ball went out to `y` −7.6. Failure mode: that dribble was the one that should have stayed on the ball, and the kick rolls past the opponent.

## Round 187 result

`2026-10-22_10-03-27`. SIMPLE 0–2 MINE. FULL 6–0 MINE. Helios scored 6 from 6. We shot once and did not score. Pass progress is 2.9. The ball reached (`x` 49.8, `y` −6.7). At cycle 1462, #3 shot from (`x` 42.2, `y` −8.9), angle 16, and the keeper had it. That shot is the same kind as the angle-18 goal, so it stays. At cycle 1441, #4 passed from (`x` 22.0, `y` 5.9) toward `x` 26.0, with the nearest opponent 1.9 m away, and Helios took it. Against Agent2 the same build won 2–0, so the central kick stays. The latest goal stays the shot from (`x` 39.3, `y` −2.1) at angle 20. The 1–4 match stays the best score. The 2–0 match stays the best result on goals conceded. This is not a win. The 12-match block has not started.

## Round 188 patch

Between `x` 20 and `x` 24, where `|y|` is greater than 4 and at most 6, when the nearest opponent is at least 1.5 m and inside 2 m and the pass gains under 6 m, the pass is a 4 m dribble to `y = ball.y() * 0.5`. The kick for an opponent inside 1.2 m stays. The dribble from 1.2 m to 1.5 m stays. The angle-20 goal and the angle-16 shot still shoot. At cycle 1441, #4 passed from (`x` 22.0, `y` 5.9) toward `x` 26.0, with the nearest opponent 1.9 m away, and Helios took it. Failure mode: that pass was the one that reached a teammate, and the dribble runs into the opponent.

## Round 188 result

`2026-10-22_10-08-20`. MINE 2–0 SIMPLE. MINE 0–7 FULL. Helios scored 7 from 7. We did not shoot. Pass progress is 1.7. The ball reached (`x` 20.4, `y` −6.7). At cycle 198, #4 passed from (`x` 1.4, `y` 4.9) toward `x` 13.6, with the nearest opponent 2.9 m away. Helios took it at (`x` 20.4, `y` −6.7). Against Agent2 the same build won 2–0, so the dribble for an opponent from 1.5 m to 2 m stays. The latest goal stays the shot from (`x` 39.3, `y` −2.1) at angle 20. The angle-16 shot stays. The 1–4 match stays the best score. The 2–0 match stays the best result on goals conceded. This is not a win. The 12-match block has not started.
