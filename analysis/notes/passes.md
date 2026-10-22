# Passes

Helios 6, MINE 1. The search keeps the short pass: `_lane_taken` drops the forward ball.

Against a team that stands still the same agent wins 5–0, and the completed passes average 34.37 m.

## Findings

`2026-10-21_19-17-09_MINE_vs_FULL`. Team frame, MINE on the right. MINE: 11 passes on 29 open-play touches (0.38 per touch), mean length 10.3 m, mean progress +3.9 m, 5 turnovers, 1 shot and that shot scored. Six of the eleven passes are at most 5.4 m, and six progress values are negative. Helios in the same match: 23 passes on 73 touches (0.32), mean length 16.65 m, mean progress +1.3 m, 1 turnover, 7 shots of which 6 scored.

The short mean is the passes a teammate trapped. Two forward kicks are turnovers instead. At c218 #4 aims at team-frame x=9.5 in 5 cycles (q=0.33, ball (1.02, 5.05)); the rcg touch is c219, and opponent #4 kicks the ball at c252, 38.5 m away. At c1379 #5 aims at x=11.8 in 3 cycles from (9.93, −1.2), and opponent #4 kicks it at c1405, 30.6 m away. The one long completion is that same flight when a teammate wins it: c1052 aims at x=8.9 in 4 cycles from (0.68, 4.27), the next teammate kick is 36.3 m and +33.4, and #3 scores at c1095. At c616 a committed ball to x=9.5 is dropped with `why=race`, and the replacement, x=12.3 in 8 cycles, is the completed pass of 14.5 m and +11.3. c477 and c951 are clears (11.6 m, and 30.8 m from team-frame x=−45). The pass recorded at c623 spans 173 cycles and the kick-ins at c661 and c724, so it is inside the published mean and is not an open-play pass.

`2026-10-21_19-17-09_MINE_vs_SIMPLE`. MINE 5–0. 14 passes on 51 touches (0.27), mean length 34.37 m, mean progress +12.19 m, 10 of the 14 at least 26 m, 1 turnover, 5 shots all scored. At c52 #4 aims at x=6.4 in 3 cycles (q=0.44, ball (0.4, 4.0)). The next teammate kick is c94, 43.0 m and +32.0 from the touch. With `ball_speed_max` 3.0 and `ball_decay` 0.94, three cycles at full speed cover about 8 m. The 43 m landing sits inside one full roll, 3.0 / (1 − 0.94) = 50 m. The summary’s turnover is the kick at c886; the offside is c908 and the free kick is c909. Hold notes: 181. With the ball, #3, #4 and #5 average team-frame x ≈ 25. Against Helios those three average about 8.0, 2.5 and 8.8.

`2026-10-21_19-17-10_HELIOS_vs_STILL`. Helios 9–0. 17 passes, mean length 20.68 m, mean progress +11.28 m, 1 turnover, 9 shots all scored. Offside at c1150. No Helios trace.

## Mechanism

`_search` scores one step. `_outlet` returns immediately when the nearest opponent is inside 3.2 m, and `_push` returns inside 4.0 m, so the ball toward the furthest teammate, and the ball just ahead of the carrier, are not built while Helios is close. `_direct_passes` and `_lead_passes` still call `_score_pass`. There `_lane_taken` drops the target before `_q`: gap 2.1 m, the opponent on the segment with fraction t between 0.08 and 0.92, goalkeeper ignored. A standing side is off that segment once the ball is in the attacking half, so the forward target stays in the list. Helios, in MINE’s frame while MINE has the ball, averages about x = 4 to x = 17, on the segment of a ball played out of midfield.

The progress gate in `_score_pass` drops a pass under +6 m only when the nearest opponent is outside 2.2 m. Under pressure that gate is open, and the pass the lane has left is the short or backward one. `_arrive` keeps the earliest n that `_launch` allows, so the speed sits on `ball_speed_max`. After that arrival the ball still has about `50 * 0.94^n` metres of roll (about 42 m when n is 3). `kick_rand` is 0.1, so the landing is already off the aim. Against the standing side the next kick is a teammate and the summary records about 34 m. Against Helios the next kick is an opponent, the summary records a turnover, the pass mean falls to 10.3 m, and the turnovers are 5. `_commit_problem` abandons a ball already in flight when `_race_margin` goes negative (`why=race` at c616). A commit that loses on `_q` is `why=value`. Both MINE traces have zero `pass-hold` notes.

`_onside` and `_offside_risk` still run. The offside at c908 is the rolling ball reaching a runner. Both goalkeepers are Helios. `_keeper_pass` is the check that blocks a pass back to ours. `Action.kick` is called with `accept_late=2`.

## Proposal

Lower the `_lane_taken` gap from 2.1 to 1.1. A forward target from `_lead_passes` or `_outlet` whose segment clears every opponent by about a body width then stays in `_search` and is scored with the existing Q. The progress term in `_score_pass`, 0.02 per metre, can beat the 5 m pass.

Failure mode: `_race_margin` samples the flight once a cycle and misses a player standing between samples. The 2.1 m line is what catches that player. At 1.1 m, `kick_rand=0.1` puts the ball on them. The kick looks like c219: aimed a few metres forward, opponent #4 is the next touch, 38.5 m later at c252. `_offside_risk` still rejects a receiver who is already past the line. A roll that runs on to a teammate can still be the c908 offside.

## Helios

The still-team log has no Helios trace. This note takes no pass, threshold, or action from Helios’s code. The Helios figures above are the rcg counts only.
