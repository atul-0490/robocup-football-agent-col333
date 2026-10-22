# Search

Helios 6, MINE 1 (`2026-10-21_19-17-09_MINE_vs_FULL`). At cycle 477 the search is empty, so `_on_ball` clears with no Q. In `_score_pass`, when the nearest opponent is inside 2.2 m, stop dropping a target for sitting more than 3 m or 12 m behind the ball. The ring point in front of #2 then has a Q, and the clear is no longer the action.

## Findings

Stamp `2026-10-21_19-17-09_MINE_vs_FULL`. Team frame, MINE on the right, own goal at −52.5. Helios is the left side.

**Cycle 477, #3, `clear` with no `q`.** Ball (−0.14, −5.28), #3 at (0.31, −4.75), body 1.3°. Helios #5 is at (1.28, −4.99): 1.00 m from #3 and 1.45 m from the ball. The decision fields are empty, so this is the fallback after `_search` returns nothing, not the clear `_basics` puts through `_q`. The kick is the turnover of 11.6 m. Opponent #4 is the next touch, at cycle 483, from about (3.9, −15.8).

Cycles 472–476 on the same possession are dribbles noted at `q = 0.0`. Replaying those rcg positions through the lane gap of 2.1, the gap this match actually ran, leaves 472, 476, 477, 950, and 951 with an empty list, which is the trace. Through the current gap of 1.2, cycles 472 and 476 gain a forward pass. Cycle 477 stays empty. The lane change does not reach this clear.

**The pass `_q` never sees.** Mates at 477: #5 (5.7, −3.7), #4 (7.5, 1.5), #2 (−15.5, −1.3). Offside line taken as the second-highest opponent x, 11.6. Of the targets from `_direct_passes`, `_lead_passes`, and `_ring_passes`, 22 die in `_lane_taken`. Helios #5 stands on the forward segments; the gap onto the pass to #5’s feet is about 0.1 m, inside 1.2. One ball survives the lane and the race and still never reaches `_q`: the first `_ring_passes` point in front of #2, (−12.5, −1.3), 3 m from him toward goal. No opponent is within 14 m of it. `_race_margin` is 4, `_arrive` is 5, and the resulting Q is about 0.24. `_score_pass` returns first, because that x is more than 12 m behind the ball and more than 3 m behind while `ball.x > −22`. #2’s feet at (−15.5, −1.3) have the same margin and Q about 0.19, and die on the same two lines.

**The other empty clears.** Four `clear` notes in the match. Cycle 145 is the one with a q, −0.26, ball (−49.8, 19.8): nearest opponent inside 1.7 m and `ball.x < −15`, so `_basics` scored it. Cycles 950 and 951 are empty-field clears by #2 at about x = −45. At 950 the nearest opponent is 5.2 m, so `_basics` does not score a clear, `_dribbles` has already returned because `ball.x < −30`, and the fallback fires on `ball.x <= −30`. The 1.2 m lane still leaves 950 empty. That kick is the 30.8 m clearance whose next touch is theirs at cycle 973. The change below leaves it: nearest is outside 2.2 m, and the balls the race would accept there sit inside the keeper check.

## Mechanism

`_search` returns a candidate only after some generator has called `keep`. At cycle 477 none do.

`_shots`, `_hope_shot`, `_cutback`, and `_cross` return on their x and y gates. The ball is at midfield. `_outlet` returns when `nearest < 3.2`, and `_push` when `nearest < 4`, so neither calls `_score_pass`. `_dribbles` returns when `nearest < 1.8`. A 5 m carry toward goal, inward, or back still has an opponent inside 1.5 m, so the 2.2 m clearance test would drop it as well. `_basics` scores a clear only for `nearest < 1.7` and `ball.x < −15`, and a hold only for `nearest > 7` and `ball.x > 0`. Here x is −0.14, so the clear is outside that window. Hold notes in this match: 0. The same hold against Agent2 is 181 (`2026-10-21_19-17-09_MINE_vs_SIMPLE`).

What remains is `_score_pass`. The two retreat cuts return before `_lane_taken` and before `_q`. With those cuts applied, the forward targets then die on the lane or on a negative race margin. The budget room for `_ring_passes` is there (this match’s slowest decision is 60.7 ms, and 74 s remain), and the ring still produces nothing `_q` can see.

`_search` returns None. In `_on_ball`, `ball.x > −30` but `nearest < 1.6`, so the fallback dribble noted at `q = 0` is skipped. The branch is `note(agent, "clear")` with no q, then `Action.clear`. The only clear that carries a q is the `keep(..., "clear")` call in `_basics`.

## Proposal

In `_score_pass`, when `nearest <= 2.2`, do not return on `target.x() < ball.x() - 12`, and do not return on `target.x() < ball.x() - 3` while `ball.x() > -22`. Keep `target.x() < -38`, `_keeper_pass`, `_onside`, `_offside_risk`, `_lane_taken`, and the margin floor. `_ring_passes` already builds the point in front of #2 once the list is empty. That point then has a Q of about 0.24, the list is non-empty, and `_on_ball` kicks it instead of clearing.

Failure mode: `_arrive` still returns the earliest n. For (−12.5, −1.3) that is 5, at a launch speed of 2.94, so on the cycle the model calls a reception the ball is still at 2.15 m/s, with about 36 m of roll, and #2 is the only teammate near the point. A miss runs into our half. The kick is also 161° off #3’s body while Helios #5 is 1.0 m away. `Action.kick` can spend the touch turning, and `_race_margin` has already assumed the flight started. On cycle 476 the same opening ranks the retreat at 0.26 and the forward pass at 0.34, so that cycle stays forward. The retreat becomes the action on a cycle whose forward passes are all under about 0.24.

## Not copied

Helios’s source was not opened. The 11.6 m length is the summary’s turnover, and the positions are the rcg at cycle 477. No `helios_*` target, and nothing taken from their 23 passes.
