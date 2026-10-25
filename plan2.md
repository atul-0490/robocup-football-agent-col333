# Plan 2: play good football first, then put it in the agent

A fresh strategy, built only from:

- the repo as it was at the initial commit `508c1a1`. The framework files are byte-identical at HEAD (`git diff 508c1a1 HEAD` on `src/student/interface.py`, `src/student/framework/`, `src/decision_makers/`, `src/behaviors/`, `src/strategy/`, `a3.py`, `base.conf` and `server.py` is empty), so the links below point at the live copies;
- the assignment statement (`notion-page.pdf`);
- new measurements taken on 25 Oct 2026: 23 matches and drills played from a clean copy of the initial commit;
- an **improvisation round** the same day: a throwaway prototype team that plays this plan's football, improved over four rounds. It played 39 valid matches against HELIOS, 3 against Agent2 or the starter, and 3 more drills (§2.5). The prototype found five things the first draft got wrong or missed. Those corrections are folded into §0–§9 and marked **[R]**.

Nothing from `plan.md`, `handover.md`, `analysis/`, `report.txt` or any of our agent versions was read or used.

Contents

0. The plan on one page
1. Pitch report: the rules of *this* football
2. Scouting: HELIOS, the starter, the goalkeeper, the unknown opponents, our own prototype (§2.5), the combination with the live agent (§2.6), and the tactical-foul round (§2.7)
3. Our game model: how a good human team would play this game (§3.10: improvised tactics and where each stands)
4. From a footballer's head to the agent
5. Principle → mechanism → test
6. Everything we considered, ranked
7. Build order with gates (Sun 25 Oct → Thu 29 Oct)
8. Experiments still to run
9. Risks and guardrails
- Appendix A: how the numbers were measured
- Appendix B: football ↔ code glossary

---

## 0. The plan on one page

**The game we are actually playing.** Five-a-side on a full-size pitch (105 × 68 m). Each side has four outfielders plus an automatic goalkeeper, and that keeper is the same for every team. Four players cannot cover 7,000 m², so there is space everywhere. The ball moves three times faster than a player. A sprinting player is empty after about 10 seconds. The keeper catches everything from distance and is beaten almost every time from close in.

**Five measured facts that shape everything**

1. **The keeper decides where we may shoot.** We shot at the far corner (away from the keeper) at full power from fixed spots:
   - 8–16 m from goal centre: 31 of 31 scored.
   - 16–20 m: 73%.
   - 20–24 m: 56%.
   - 24–29 m: the starter went 0 for 18; every shot was caught.

   → We shoot only from the **golden zone** (≤ 16 m, central, plus **[R]** the byline corner, fact 6). The whole attack exists to get the ball there.
2. **HELIOS presses with everyone and leaves the back door open.** When the opponent has the ball in its own half, HELIOS's deepest outfielder stands in that half (median x = +6.8 in HELIOS's frame). That leaves 50–60 m of empty grass behind, and their keeper stays on his line (x ≈ −49.5). → A ball **in behind** to an onside runner is our main weapon.
3. **HELIOS scores from the flanks and from scrambles.** Of the 15 goals in HELIOS-vs-HELIOS matches:
   - 7 came from wide play: a carry down the wing, then a cut-back or square ball to a runner.
   - 4 came from loose balls in the box.
   - 3 came from central carries.

   → We defend the middle and the cut-back zone, not the ball.
4. **The starter loses 0–6 because it swarms.** Its four players defend in a 6 × 5 m blob round the ball, so any pass beats all of them. → One player presses; the rest hold shape.
5. **Tackling is expensive, and fouls are easy to give away.** Any tackle that isn't a foul freezes the tackler for 10 cycles, whether it wins the ball or not. **[R]** An ordinary tackle (`foul=False`) is still called a foul half the time when it goes through a running dribbler from behind. Only `foul=True` can bring a card here. HELIOS commits 1–7 fouls per match and collected 1–3 yellow cards per team in mirror matches. → We win the ball by attacking it and tackling from the front or side, never through a player's back, and never with `foul=True`. Fouls and cards are tournament tiebreakers.

**[R] Four more facts from the improvisation round (§2.5)**

6. **From the byline corner of the box, shoot wherever the keeper isn't.** From (49, ±13): near post 8 of 8, far post 0 of 5. **[R2]** Re-checked through the live agent's shot model: that split came from where the keeper happened to stand. With him central or on the far side, the near post was open (model 0.93, far post 0.03). With him on the near post, every option was dead (≈ 0.03). v12's shot model already predicts both cases, so this is evaluation, not a new behaviour.
7. **Possession must be worth something in itself.** When the evaluation valued only field position, the prototype gambled: 22% possession, and the same through ball after kick-off lost five times out of five. Giving possession its own value and adding a forward gradient took it to 49% possession.
8. **The leak is free runners in the box.** In 25 of the 28 final passes before HELIOS scored against our best prototype, the receiver had no defender within 3 m. In 18 of those 28 the passer was wide near our byline. The prototype's changes, ball-winning pressing above all, cut goals against from 5.8 to 2.75 per match. Marking the box is the next problem (§8, E-12).
9. **Our own actions can burn a player out.** `intercept`, `dribble` and full-power runs ignore the stamina safety floor. Prototype strikers fell as low as stamina 41, and finished matches at effort 0.60 and recovery 0.82, permanently slower. Hard stamina rules (§3.8) cut that to 0 cases in 48 player-matches.

**Our game model (how we play)**

- **Out of possession:** one presser who attacks the ball **[R]**, one cover, one guard on the golden zone and the cut-back lane, and one marker who doubles as the out-ball. Stay goal-side and inside; cover our near post when their winger reaches our byline **[R]**. Let them shoot from distance.
- **In possession:** keep the ball unless a pass is worth the risk **[R]**. The first look is *behind the line*. If that's off, go wide and reach the byline corner: shoot at the near post, else cut back to an arriving runner **[R]**. Shoot only from the golden zone, away from the keeper. Always keep one player behind the ball.
- **Transitions:** on a regain, play forward at once if the runner is on. On a loss, the nearest player presses for a moment and everyone else gets goal-side.

**How it becomes an agent.** Football knowledge supplies the four things a search needs, and the search does the choosing:

1. the **option generator**: what a good player would consider;
2. the **evaluation function**: how a coach judges a situation;
3. the **opponent model**: who reaches the ball first, from exact physics;
4. **shared conventions**: roles that every player computes identically, because nobody can talk.

On the ball we run a one-ply expectimax over a few hundred to a thousand options, going two-ply in the final third when there is time. Off the ball we solve an exact role assignment (4! = 24 permutations) and run a sampled positioning search for each role. This is the "formal model + search" the assignment asks for, not a hard-coded playbook.

**[R] Where a crude version of it stands.** The roughest version of this plan (§2.5, prototype 3D, ~530 lines, 2% of the CPU budget):

| Opponent | Matches | Result |
|---|---|---|
| HELIOS | 12 | 0.42 scored, 2.75 conceded per match (starter: 0 and 5.8) |
| Agent2 | 1 | 6–0 (starter: 0–0) |
| Starter | 1 | 3–0 |

It still loses to HELIOS. The gap is now specific: free runners on cut-backs (fact 8), and an attack that reaches the golden zone too rarely.

**[R2] Measured properly, the prototype is worse than the live agent.** On the repo harness (`dev/batch.py`: sides alternating, 4 s stagger) prototype 3D scored:

| Opponent | Matches | Prototype 3D | v12 (live) |
|---|---|---|---|
| HELIOS | 36 | **−3.25 ± 0.25** (scored 0.08, conceded 3.33) | −2.88 ± 0.19 (60 matches) |
| Starter | 12 | +3.92 | +3.80 |
| Agent2 | 12 | +7.42 | +9.55 |

The 12-match −2.33 was the winner's curse that `dev/RESULTS.md` round 4 warns about. §2.6 has what happened when its ideas were added to v12 instead.

**Build order:** finishing → ball-carrier search → defensive shape → off-ball attack → transitions → time budget and robustness. Each step has a match-based gate (§7).

---

## 1. Pitch report: the rules of *this* football

Every row is checked against the source or measured. "Coach's reading" is what a human coach would say about it.

| Fact | Value | Evidence | Coach's reading |
|---|---|---|---|
| Players | 4 outfielders we control + framework goalkeeper (`helios_goalie`) | [goalie_decision_maker.py](src/decision_makers/goalie_decision_maker.py), [interface.py:1-27](src/student/interface.py#L1-L27) | The keeper is a fixed, known opponent for *every* team, so we can study him once |
| Pitch | 105 × 68 m; goal 14.02 m (posts at y = ±7.01); penalty area 16.5 m deep (x ≥ 36), 40.3 m wide | rcg `server_param` line | ~1,750 m² per outfielder. Space is cheap |
| Match length | 2 × 750 cycles (100 ms each); no extra time; a draw stands | [base.conf](base.conf), PDF | 150 s of football. Every attack counts |
| Dead time | Each kick-off waits 45 cycles before play-on; free kicks ~15 | rcg playmode lines | The team that concedes loses ~4.5 s per goal |
| Player speed | Top ≈ 1.0 m/cycle (measured p99 = 1.00); from rest 0.60, 0.84, 0.94, 0.97 … | `player_type`: dash_power_rate 0.006, decay 0.4, speed_max 1.05; measured over 100k steps | ~10 m/s; full speed after ~3 cycles |
| Ball speed | Max 3.0 m/cycle, decay 0.94 per cycle: 13 m in 5 cycles, 23 m in 10, 35 m in 20, 50 m at most | `server_param` ball_speed_max 3, ball_decay 0.94 | A full-pace pass stays ahead of any sprinter for ~45 m. **Move the ball, not the man** |
| Turning while running | Turn per cycle = 180° / (1 + 5 × speed): 180° standing, 51° at 0.5 m/cycle, 30° at full speed | inertia_moment 5, `effective_turn` in [tools.py](src/utils/tools.py) | A defender sprinting at you can't turn. Play behind him or go past him |
| Kickable radius | 1.085 m (player 0.3 + margin 0.7 + ball 0.085) | `player_type` | A dribbler is exposed between touches |
| One kick | Adds at most 2.7 m/cycle, less if the ball isn't in front and close; 3.0 needs a moving ball or 2–3 touches | ball_accel_max 2.7, kick_power_rate 0.027 | Setting the ball first buys power (see §2.3: set-and-strike 11/11 vs one-touch 7/9 at 16 m) |
| Kick noise | Max noise = 0.1 × (power/100) × (pos_rate + speed_rate), random direction. Typically 0.05–0.10 m/cycle at full power, up to ~0.15 for a fast ball badly placed: about ±1–3° on a shot | rcssserver `Player::kick` | Aim 0.7–1 m inside the post; a settled ball is more accurate than a first-time hit |
| Stamina | Max 8000. Recovery +45/cycle. Full sprint costs 100/cycle (net −55). Full tank to the floor (~2450) in ~100 cycles; floor back to full at rest ~125 cycles | `server_param`; measured floors 2446 | **Legs are the scarce resource.** A team that chases everything is walking by the end |
| Speed when tired | Stamina < 2600: median step 0.45, p90 0.63 m/cycle (fresh: p90 0.95–1.0) | measured, 23 matches | A tired defender is 40% slower. The starter's four were all at the floor by full time |
| Burn-out **[R]** | The ~2450 floor is not guaranteed for our actions. `intercept`, `dribble` (always dash 100) and `go_to_point(…, 100)` took a prototype striker to stamina 41; he finished with effort 0.60 and recovery 0.82. Recovery lost below 2400 never comes back | measured (prototype v2, final-frame `(s …)` values) | A player run into the ground stays slow for the rest of the match. Protect him (§3.8) |
| Pass pace **[R]** | To arrive at speed v_end, kick at v0 = 0.06·d + v_end (exact for decay 0.94). A firm 15 m pass is 2.1 m/cycle, 25 m is 2.7; nothing longer than ~30 m can arrive firm. A 39 m ball at full power takes 27 cycles and arrives at 0.6 m/cycle | algebra on ball_decay; prototype v1's slow passes completed 1 of 8 at 10–20 m | Pass firmly. Long balls are slow balls; anything over ~30 m is a race defenders often win |
| Tackle success | 1 − (x/2.0)⁶ − (\|y\|/1.25)⁶, ball offset in the tackler's body frame. Ball behind = fail (tackle_back_dist 0). 1.0 m ahead → 98%, 1.5 m → 82%, 1.8 m → 47%, (1.0, 1.0) → 72% | rcssserver `Player::tackle`; tackle_dist 2, tackle_width 1.25, exponent 6 | Only tackle when you're right on the ball |
| Tackle cost | Every tackle that isn't a foul freezes the tackler for 10 cycles, **win or lose** | rcssserver: `M_tackle_cycles = tackleCycles()` before the success draw | A missed tackle = 10 m of lost running. **Stay on your feet** |
| Foul **[R]** | `foul=True` on an opponent who can kick the ball: called with probability 0.5 → free kick + **yellow**. Foul tackles use exponent 10 (easier) and no freeze. `foul=False`: still called a foul with probability 0.5 when the victim has the ball, is dashing, stands between the tackler and the ball (within 0.6 m of that line) and faces the ball, i.e. a tackle through his back. No card, because red_card_probability = 0 gates it. The prototype gave away 1.2 fouls per match this way | rcssserver `Referee::checkFoul`; foul_detect_probability 0.5; [interface.py:466-469](src/student/interface.py#L466-L469); measured | Never tackle from behind. Fouls give away free kicks and tiebreakers; two yellows means 4 v 5 |
| Backward tackle power | max_back_tackle_power = 0, so a tackle aimed behind you should carry little or no force | `server_param`; inferred from the rcssserver power formula, not yet measured (§8, E-6). The [interface.py:460-464](src/student/interface.py#L460-L464) docstring assumes a different setting | Tackle forward or sideways |
| Offside | On. Not offside in your own half. Kick-off offside forbidden. With offside_active_area_size 2.5, we believe an offside player is only penalized when he comes within 2.5 m of the ball | [base.conf](base.conf), PDF; to verify (§8, E-10) | A runner must be onside **when the pass is played** |
| No penalties | A foul in the box gives an indirect free kick; back-pass rule on (back_passes 1) | PDF; `server_param` | Never pass back to our keeper |
| Goalkeeper | Catch probability 1 inside a 1.2 m area. Stays near his line (median x −49.5 whatever the ball does). After a catch he kicks to (−10, ±25) in his own frame, on the flank opposite the ball, at 2.7 m/cycle | [goalie_decision_maker.py:59-62](src/decision_makers/goalie_decision_maker.py#L59-L62); measured | Unbeatable from range, beatable close in. His clearance lands where we can stand |
| Keeper clearance in practice | Against Agent2, the starter won all 8 of the keeper clearances we inspected. Six of them came around x = −20 in the keeper's frame (~32 m from his goal), 16–23 cycles after the kick | measured (`s_vs_still_1`) | A regain in their half if we pre-position |
| Set pieces | `helios_set_play` for every team; our code runs only in PlayOn | [set_play_decision_maker.py:21](src/decision_makers/set_play_decision_maker.py#L21), [interface.py:5-10](src/student/interface.py#L5-L10) | Restarts are identical for all; only open play separates teams |
| Information | Full state, exact; no communication; per-player memory only | [interface.py:28-31](src/student/interface.py#L28-L31), [interface.py:209-221](src/student/interface.py#L209-L221) | A perfect shared picture. Coordination = everyone computing the same plan |
| Thinking time | 75 s CPU per player per match (≈ 50 ms per cycle on average); 1 s wall per decision; 5 cut-offs = benched; module loading is charged | [base.conf](base.conf), [runtime.py](src/student/framework/runtime.py) | Plenty for careful search when spent where it matters |
| Search cost (this machine) | One candidate pass rolled out over 40 cycles against 9 players: 25 µs (early exit) to 55 µs (all reach times), plain Python floats. pyrusgeom vectors 48 µs; a single-candidate numpy rollout 580 µs | measured | ~1,000 options in 50 ms. Use plain floats, not numpy, for small arrays |
| Libraries | Standard Python + numpy only (scipy blocked; raw protobuf blocked) | [runtime.py:342-344](src/student/framework/runtime.py#L342-L344), PDF | — |
| Exceptions | A traceback reaches the team's output (logger level INFO), and `a3.py` marks the match **INVALID** | [a3.py:382-393](a3.py#L382-L393), [server.py:21](server.py#L21) | Every decision must catch its own errors and fall back to a safe action |

---

## 2. Scouting

### 2.1 HELIOS (`--right full`): the one TA opponent we can watch

Sample: 6 matches starter vs HELIOS and 6 HELIOS vs HELIOS. Code: [bhv_kick_planner.py](src/behaviors/bhv_kick_planner.py), [move_decision_maker.py](src/decision_makers/move_decision_maker.py), [src/formations/4-3-3-5aside/](src/formations/4-3-3-5aside/).

**Results.** vs the starter: 6–0, 6–0, 4–0, 5–0, 7–0, 7–0 (5.8 goals per match). Mirror matches: 2–0, 3–2, 2–0, 1–0, 1–1, 2–1, about 2.5 goals per match in total. Possession against the starter is ~56–63%.

**How HELIOS attacks**

- **On the ball** it runs the C++ chain planner: lead, through, direct and simple passes, short and long dribbles, crosses, all scored with opponent-distance penalties. It shoots first if `helios_shoot` finds a course.
- **Passing:** 22–25 completed passes per match against the starter, averaging 14 m.
  - Completion vs the starter: 97% at 10–20 m, 100% at 20–30 m, 92% at 30 m+.
  - Completion in mirror matches: 72–76% at 10–20 m.
  - Passes received behind the last outfield defender: 93% complete vs the starter (n = 29), but only 34% and 44% in mirror matches (n = 35, 39).
- **Dribbling:** 59–76 own-touches per match. The ball moves at a median 0.77 m/cycle between touches. Half of all dribble runs (44 of 88) use the wide channels (|y| > 15).
- **Shooting:** almost always from x ≥ 37 (≤ 16 m out). Against our keeper it scored 15 of 16 shots taken from 10–18 m.
- **Goal patterns** (15 mirror goals):

  | Pattern | Goals | Example sequence (team frame) |
  |---|---|---|
  | Wide carry → cut-back / square ball to a runner | 5 | #3 down the left (17, −29) → #5 (39, −18) → #4 shoots from (42, 4) |
  | Wide carry → shot from the side of the box | 2 | #4 (40, 23) → (51, 16) → shot |
  | Central carry from ~25 m to ~13 m | 3 | #5 receives at (24, −3), carries to (39, 0), shoots |
  | Loose ball / scramble in the box | 4 | single touch at (45, 0) |
  | Long shot (23 m) | 1 | — |
- **Speed:** HELIOS scores a median 83 cycles after winning the ball against the starter, and 30–49 cycles in mirror matches. In mirror matches, 10 of 15 goals followed a regain in the attacking third (pressing, second balls, failed clearances).

**How HELIOS defends**

- **Shape:** a ball-following zonal block from the formation files, with nearly identical offense and defense shapes. Their "centre-back" #2 sits at x ≈ −15 when the ball is at midfield and at x ≈ 0 when the ball is at their x = 40.
- **Distance to the ball:** while the opponent has it, the nearest defender is a median 5.9 m away (p25 4.5) and the second 9.5 m. On average 1.67 defenders are within 10 m. They **stand off**; they do not engage tightly.
- **No man-marking.** Off-ball HELIOS players either intercept (if they reach within 3 cycles, or are the fastest and within 3 cycles of the first opponent), block, or go to their formation spot. Source: [move_decision_maker.py:66-73](src/decision_makers/move_decision_maker.py#L66-L73).
- **The block assumes a dribble straight at goal centre at 0.7 m/cycle**, and it treats every player as covering 1 m/cycle. A carrier who moves diagonally or wide breaks that prediction ([bhv_block.py](src/behaviors/bhv_block.py)).
- **Height of their last line**, in HELIOS's own frame, while the opponent has the ball:

  | Ball x (HELIOS frame) | Deepest outfielder | 2nd deepest | Keeper | Space behind the deepest | Outfielders goal-side of ball |
  |---|---|---|---|---|---|
  | −52 to −37 (their box) | −46.7 | −42.6 | −51.1 | 6 m | **0.35** |
  | −37 to −22 | −31.6 | −27.9 | −49.5 | 21 m | 1.61 |
  | −22 to −7 | −16.2 | −13.2 | −49.4 | 36 m | 1.70 |
  | −7 to +7 (midfield) | −11.7 | −4.8 | −49.5 | 41 m | 2.69 |
  | +7 to +22 (our half) | **+6.8** | +10.7 | −49.5 | **59 m** | 2.07 |
  | +22 to +37 | +3.5 | +18.8 | −49.5 | 56 m | 3.29 |
  | +37 to +52 | −1.8 | +33.9 | −49.5 | 51 m | 3.59 |

  Read this as a coach. When we have the ball in our half, all four HELIOS outfielders are in our half as well. A striker standing at the halfway line is onside (his own half) and goal-side of every one of them, with ~50 m of grass and a keeper who won't come out. When we reach their box, on average fewer than one defender is between the ball and the goal.
- **Tackling and fouls.** HELIOS tackles when success ≥ 0.8 (`helios_basic_tackle`). It makes 1–13 tackles per team per match and 1–7 fouls per match. Mirror matches gave 1–3 yellow cards per team. Against the starter, 14 of HELIOS's 25 tackles were called as fouls. With the referee spotting only half of foul tackles, that is consistent with nearly all of them being foul tackles. Only `foul=True` tackles can be fouls, so HELIOS is choosing to foul. That is our reading of the numbers; the proxy source isn't in the repo. Against HELIOS we will win free kicks, and they will pick up cards.

**Weaknesses to exploit, ranked**

1. Space behind the press (§3.3 P2).
2. An under-defended box once we get there (0.35 defenders goal-side).
3. No tracking of runners, because they defend zonally.
4. A keeper who stays home and is beaten inside 16 m.
5. Their fouls, which give us free kicks and cost them cards.
6. The block's wrong model of where the dribbler goes.

### 2.2 The starter: what not to do

Sample: 6 matches vs HELIOS and 1 vs Agent2. Code: [interface.py:535-678](src/student/interface.py#L535-L678).

- **Results:** 0 goals in 7 matches; 35 conceded in the 6 against HELIOS; 0–0 against Agent2, which never moves.
- **Shooting:** `shoot()` fires from anywhere inside 25 m of goal centre at the far post relative to the *ball*, not the keeper ([interface.py:558-572](src/student/interface.py#L558-L572)). Against Agent2: 18 shots from 24–29 m, all caught.
- **Passing:** 74–79 completed passes per match averaging 6–7 m. Only 9–15 go forward more than 5 m. Turnovers happen mostly in midfield (8–12 of each match's 12–17). It's sideways football with no penetration.
- **Defending:** every player not intercepting runs to the *same* block point 8 m goal-side of the ball ([interface.py:653-669](src/student/interface.py#L653-L669)). The measured shape while defending is 5.9 m deep × 5.3 m wide, with 2.8 players within 10 m of the ball. One cut-back or switch beats the whole team; that is how HELIOS scores.
- **Home positions:** `Tools.home_position` for our team is *not* the HELIOS formation. It's a linear box per role ([starter_strategy.py:92-104](src/strategy/starter_strategy.py#L92-L104) via `ROLE_MAP` in [formation_file.py:9](src/strategy/formation_file.py#L9)). With the ball at the centre spot it gives CB (−31, −5), wide players (−7.5, ±15) and CF (25, 0), which is 56 m deep with an isolated striker. It is also asymmetric: the CB sits 5 m to the left.
- **Stamina:** all four players hit the stamina floor (2446) by full time; HELIOS's lowest players sit at 2446–4979.

### 2.3 The goalkeeper: a measured shooting map

The drill (throwaway, scratchpad only): a player carries the ball to a fixed spot against Agent2 and shoots at full power at a point 0.7 m inside the post on the side away from the keeper. That's one match per spot; each attempt restarts after the goal or the keeper's clearance.

| Spot (x, y) | Distance to goal centre | Kick | Attempts | Goals |
|---|---|---|---|---|
| (44.5, 8) | 11 m, 45° | one-touch | 8 | 8 |
| (40.5, 0) | 12 m, central | one-touch | 11 | 11 |
| (40.5, 12) | 17 m, 45° | one-touch | 6 | 4 |
| (36.5, 0) | 16 m, central | one-touch | 9 | 7 |
| (36.5, 0) | 16 m, central | `kick(…, 1)`, up to 3 touches | 11 | **11** |
| (36.5, 10) | 19 m, 32° | one-touch | 13 | 10 |
| (32.5, 0) | 20 m, central | one-touch | 11 | 8 |
| (32.5, 10) | 22 m, 27° | one-touch | 13 | 6 |

Binned by the actual shooting position (82 attempts):

| Distance | Conversion |
|---|---|
| 8–12 m | 8 of 8 |
| 12–16 m | 23 of 23 |
| 16–20 m | 24 of 33 (73%) |
| 20–24 m | 10 of 18 (56%) |

In real matches (73 attempts): 12–16 m 96%, 16–20 m 79%, 20–24 m 38%, 24–28 m 0 of 12.

**Coaching rules that follow**

- Inside 16 m and central: shoot. If nobody is within ~3 m, take the extra touch and hit it at 3.0 m/cycle.
- 16–20 m: shoot only across the keeper with a clear lane, or when no better option exists.
- 20–24 m: a last resort.
- Beyond 24 m: never. It's a turnover with extra steps.
- Tight angles (45° at 17 m) drop to ~2 in 3. Cut inside before shooting.

A simple race model ("can the keeper reach some point of the ball's path before the ball?") already separates most outcomes in match data. It overrates the keeper in the drills, so the real model must be **calibrated on this table** (§8, E-3).

**[R] The byline corner and the cut-back** (improvisation round, one match each against Agent2):

| Drill | Attempts | Goals |
|---|---|---|
| Carry to (49, ±13), full power at the **near** post (y = ±6.3, same side) | 8 | **8** |
| Same spot, full power at the **far** post | 5 | 0 |
| Carry to (47, ±15), firm cut-back to (40, ±1), runner shoots first time | 14 cut-backs → 8 shots | 5 |

From the byline the keeper covers the far post and leaves the near post open, the opposite of the human instinct. So the golden zone has two parts: inside 16 m centrally, and the byline corner of the box with a near-post finish. A cut-back (5 goals from 14) is the second choice from there, not the first. Defensively it means **someone must cover our near post** whenever their winger reaches our byline.

### 2.4 What we can't see: the other TA agents and the class

About 70% of the grade is head-to-head matches against several TA agents, and only HELIOS is visible to us. The tournament (30%) is best-of-3 against students. Tiebreakers: goal difference, then goals scored, then fewer yellow cards (a red counts 2.5), then fewer fouls (PDF).

All opponents share our physics, keeper and set pieces, so they differ only in open play. Expect everything from static and starter-like teams, through HELIOS-like zonal pressers, to "park the bus" teams with no space behind. So every exploit must be **state-conditioned**. For example, "ball in behind" fires only when the computed space and race say it's on, so against a deep team it simply never fires and the wide/cut-back game takes over (§3.9).

### 2.5 [R] Playing the plan: four quick prototype rounds

To test the football instead of arguing about it, we built a throwaway team that plays this plan in crude form (scratchpad only; the repo's agent is untouched):

- **On the ball:** one-ply expectimax over shots, passes to feet, lead passes, carries, holding and clearing.
- **Phase:** a shared reach-time model decides whether the ball is ours, theirs or contested.
- **Off the ball:** an exact 24-permutation role assignment.
- **Out of possession:** presser, cover, guard and marker.
- **In possession:** runner on the last line, support, anchor.

Each round fixed what the previous one exposed. All matches are against HELIOS unless marked.

| Round | What changed | Matches | Scored–conceded per match | Possession | What it taught us |
|---|---|---|---|---|---|
| Starter | — | 6 | 0 – 5.8 | ~40% | Swarming, long shots, sideways passes |
| v1 | The plan as first written: golden-zone shooting, roles, through balls | 1 | 0 – 4 | 22% | Beat Agent2 9–0. With no value for possession, 0.01-rated gambles won: the same through ball after our kick-off lost 5 times out of 5, and slow passes completed 1 of 8 at 10–20 m |
| v2 | Possession base value, firm passes (v0 = 0.06·d + 1.2), near-post pressing | 14 | 0.14 – 3.1 | ~43% | Kept the ball, but went sideways: 291 passes under 10 m and 4 shots in 8 matches. Players burned out (stamina 41; effort 0.6 and recovery 0.82 at full time) |
| v3 (A/B/Z) | Forward gradient in the value, hard stamina rules; box man-marking (A) or near-side guard (B) | 3 / 2 / 1 | 0.33 – 3.2 (all six) | — | Marking variants didn't change goals against. Stamina rules worked |
| v3C | Ball-side marking of every runner near our box | 6 | 0.17 – 3.7 | — | No better. HELIOS's runners arrive late from deep |
| **v3D** | **Attack the ball, not the man**: presser goes to where the ball will be in 2 cycles and tackles at ≥ 0.75; cover blocks the dribble path | **12** | **0.42 – 2.75** | **49%** | Best so far, including the first draw (2–2). 14 regains per match. But 1.2 fouls per match from tackles through the back, and receivers still free on 25 of 28 goals |

How sure we are:

- Per-match goal difference has a standard deviation of 1.0 (v2) to 1.4 (v3D). v3D vs v2 (−2.3 vs −3.0 goal difference per match) is about 1.4 standard errors apart: suggestive, not proven. The E-12 variants need 20+ matches each.
- The starter → v3D gap (−5.8 → −2.3) is far outside the noise.

**What this changes in the plan**

- **§4.4:** the evaluation must give possession its own value and a gradient toward goal.
- **§3.3 P1:** passes must be firm.
- **§3.4 D4:** winning the ball (attacking its next position, tackling from the front or side) beats "jockey and delay".
- **§3.4 D3:** marking the box needs real work; HELIOS's cut-back receivers are free 89% of the time.
- **§3.8:** stamina needs hard rules.
- **§3.3 P3:** from the byline corner, shoot at the near post first.

### 2.6 [R2] Combining with the live agent (v12): what survived

The live agent (v12, `dev/RESULTS.md`) already had several of this plan's ideas:
- a value for possession, measured as the cost of a turnover;
- a shared reach model, so only one player chases;
- firm passes;
- the foul-geometry tackle filter;
- a calibrated shot model.

So each idea it lacked became an off-by-default switch in v12 (`dev/snapshots/v15/`). Each was screened against HELIOS with the repo harness, and the survivor confirmed against all three TA bots:

| v12 + … | Matches vs HELIOS | Δ vs v12 (−2.88 ± 0.19, 60 matches) | Verdict |
|---|---|---|---|
| cut-back guard at (−38, ±6) while their winger is wide in our third | 24 | +0.09 ± 0.37 | neutral |
| presser aims at the ball 2 cycles ahead | 24 | +0.05 ± 0.35 | neutral |
| the prototype's whole zonal defense | 24 | +0.05 ± 0.37 | neutral (so the prototype's deficit was its attack) |
| hard stamina rules, tired players also stop dribbling | 60 | +0.03 ± 0.27; **Agent2 −0.50 ± 0.27** | rejected: dribbling is how we beat static teams |
| **hard stamina rules, dribbles allowed** | **60** | **+0.17 ± 0.26**; starter +0.15; Agent2 −0.10 | **promoted as v16**: burn-out 12/96 → 0/240 player-matches, not worse anywhere |

**Bottom line:**
- None of this plan's tactical ideas measurably beats the live agent's tuned man-marking defense or its attack.
- The one transferable gain was a mechanical defect the plan found: our players burning out because `Action.intercept` always sprints. That fix is now in the real agent (v16).
- The free cut-back runner (fact 8, E-12) is still the main leak, for v12 as well: 48 of its 64 final passes conceded went to a receiver more than 3 m from any defender.

### 2.7 [R3] Box defence, own-third security and the tactical foul (v17 → v18)

**Diagnosis** (12 traced v16 matches, 72 untraced; see `dev/RESULTS.md`):
- In 34 goal sequences, 26 receivers had a marker but only 2 within 2 m. In 5 more, our team had flipped to attack roles on a contested ball in our box.
- 103 of 226 goals against began right after our own touch in our third: the framework clear went inward, tackles went inward, and passes from our corner crossed the box.

**What we tried:** one switch per fix, screened at 24 matches against HELIOS, the good ones confirmed at 60. Box-tight marking, outward tackles, our own wide clearance, no inward passes, a "stay in defence when contested" mode, a cut-back screen and knock-and-run. All were neutral or worse once confirmed, and three of them bundled together were significantly worse (−0.57).

**What worked is the one thing HELIOS does that we never did: the professional foul.**

| v16 + tactical foul | Matches vs HELIOS | GD | Fouls / yellows per match |
|---|---|---|---|
| none (v16) | 100 | −2.85 ± 0.13 | 0.01 / 0 |
| foul in our half, card risk accepted | 100 | −2.47 ± 0.13 (Δ +0.38 ± 0.19, passes the gate) | 1.16 / 0.79 |
| **same, central holders only (\|y\| < 18): v18, live** | **100** | **−2.47 ± 0.14** | **0.36 / 0.18** |

**This reverses the plan's earlier "never foul" rule (D4).** The rule now: foul only when it stops a dangerous central attack in our half; never in our box; never with a card (so never a red). Against the starter v18 is +4.35, with no fouls needed.

---

## 3. Our game model: how a good human team would play this game

### 3.1 Identity

> *Compact and calm without the ball, direct with it. Win it in the middle, hit the space behind fast, and finish only from close range. Never give the ball away near our goal. Never chase in a pack.*

The closest human game is **futsal** (the 1-2-1 diamond, a "fixo" who never leaves, constant rotations) played on a **full-size pitch**, which turns futsal's patient passing into a transition game: long balls, runs in behind, defending space rather than people.

### 3.2 Shape and roles

The base shape is a **1-2-1 diamond**, matching the given roles (#2 CB, #3/#4 wide attacking mids, #5 CF), but roles are re-assigned every cycle by who is best placed (§4.5). That's how futsal teams rotate.

| Role | In possession | Out of possession |
|---|---|---|
| **Anchor** (fixo) | Stays 15–25 m behind the ball, central: rest defense, the safe back pass | Last line. Guards the golden zone and the space behind |
| **Wide L / Wide R** (alas) | Hold width (\|y\| ≈ 20–28) to stretch the zonal block. One offers the short support angle, the far one the switch | Screen the middle. One becomes the presser or cover, depending on which side the ball is |
| **Runner / pivot** (pivô) | On the last defender's shoulder, onside, attacking the space behind; arrives at the penalty spot for cut-backs | First presser on their build-up, the out-ball on a regain (stays onside, near halfway against high lines) |

Against HELIOS the in-possession shape has depth (anchor to runner ≈ 35–45 m) and width (~45 m). Out of possession it shrinks to a ~20 × 25 m block between ball and goal. That's deliberately bigger than the starter's 6 × 5 m blob and more compact than its 56 m-deep home shape.

### 3.3 In possession

**P1. The ball does the running.** A 3.0 m/cycle ball beats any runner for ~45 m. HELIOS completes 97–100% of its 10–30 m passes against a passive defense. So prefer a safe pass over a carry, and prefer the long pass to an onside runner over a string of short ones. The starter's 6 m sideways passes are the anti-pattern.

**[R]** Two refinements:

- **Pass firmly:** v0 = 0.06·d + 1.2 to feet, + 0.8 into a runner's path. A "perfectly weighted" slow pass that arrives with the runner is an interception; v1's slow passes completed 1 of 8 at 10–20 m.
- **Keep passes ≤ ~30 m:** a 39 m ball takes 27 cycles and dies at 0.6 m/cycle.

Keeping the ball has value of its own. A pass that might lose it needs a real gain to be worth playing (§4.4).

**P2. First look: behind the line.** When the opponent's last outfielder is far from his goal (HELIOS: 41–59 m of space whenever we have it in our half or at midfield), the best option is usually a pass into the space behind, to a runner who is onside at the kick and wins the race. Details that matter:

- **Weight:** firm into the runner's path (v0 = 0.06·d + 0.8, **[R]**), with the runner arriving within about a cycle of the ball. The target stays outside the box, because the keeper catches anything that rolls into his area first.
- **Momentum:** play it behind defenders who are running *toward* the ball. At full speed they can turn only 30° per cycle.
- **The finish:** from the reception point, a carry to ≤ 16 m is a ~100% shot.
- **[R] Not straight after our kick-off.** HELIOS's kick-off shape is compact around the centre. The prototype's ball in behind from the centre circle was intercepted 5 times out of 5. Keep it, switch, then look again.
- **[R] What we know so far:** in prototype v2, 67% of the balls received behind HELIOS's last outfielder were completed (n = 42), but few became shots. The runner needs a finishing plan (carry to the golden zone, or the byline near-post shot) and support arriving. E-1 still has to measure goals per ball in behind.

**P3. Width, then the byline.** If the middle is closed, use the flanks, where a 4-man zonal block is thinnest. Half of HELIOS's dribble runs and 7 of 15 mirror goals came this way. Carry to the byline zone (x > 42, |y| 10–20). **[R]** Then, in order of preference:

1. From the byline corner (around (49, ±13)), **shoot at the near post**: 8 of 8 in the drill, 0 of 5 at the far post.
2. If the near post is blocked, cut back along the ground to the penalty-spot area (x 38–44, |y| < 6), where the runner arrives: 5 goals from 14 cut-backs in the drill.

HELIOS's own best pattern is ours too.

**P4. Shoot only from the golden zone, away from the keeper.** See §2.3. The golden zone is ≤ 16 m central **plus [R] the byline corner with a near-post finish**. The aim rule is the same in both: hit the side the keeper isn't covering. That's the far corner from central spots and the near post from the byline. When the shot isn't on, the alternative is a better shot (a square pass, a cut-inside carry), not "something".

**P5. Security in our third.** No pass across the face of our box. Under pressure in our third, clear wide and long, toward the touchline and their half. Never pass back to our keeper (back-pass rule → indirect free kick). Losing the ball near our goal costs far more than the gain from keeping it.

**P6. Always keep one behind the ball.** The anchor doesn't join attacks unless we're chasing the game late (§3.7). HELIOS scores 30–83 cycles after a regain, so a counter with nobody home is a goal.

**P7. Carry into space, release before contact.** With HELIOS standing off at ~6 m, carrying the ball forward is often free. A tackle needs the ball within ~2 m of the defender, though, so release before a defender gets within ~3 m in front. Between touches keep the ball close (short dribble targets) when a defender is near, and push it further when the space is empty.

**P8. Attack the box when a shot or cross goes in.** 4 of 15 mirror goals came from scrambles. On every shot or cross, the runner and the near wide player follow in.

### 3.4 Out of possession

**D1. One presser, not four.** The first defender is whoever reaches the pressure point fastest. **[R]** He goes for the ball's next position to win it, not just to delay (see D4 for the evidence). The second defender covers behind and inside him. The other two protect zones and runners. Target: at most two of our players within 10 m of the ball (HELIOS 1.67; starter 2.8).

**D2. Goal-side and inside.** Every defender stands on the line from his opponent (or the ball) to our goal centre, a little inside it. That shows the carrier to the touchline, away from the golden zone.

**D3. Guard the golden zone and the cut-back lane.** When the ball is in our wide channels inside our half, the guard sits around the penalty spot (x ≈ −41 to −44, |y| < 6). That's where HELIOS's cut-backs and square balls land. When the ball is central, the guard sits on the ball–goal line 14–20 m out to deny the central carry.

**[R] What we know so far about this, our biggest open problem:**

- **Where the receivers really are:** at the final pass, HELIOS's receivers were at x −33 to −46, |y| 0–23 (our frame). That's the whole central and near-side box, not the penalty spot.
- **How free they are:** 25 of 28 had nobody within 3 m, under every marking variant we tried.
- **Why marking failed:** the runners arrive late from midfield, so markers chosen by "closest to our goal" pick the wrong man.
- **Next attempts** (§8, E-12):
  1. track runners from ~30 m out, not from the box;
  2. two bodies in the cut-back zone whenever their winger is past our 18 m line;
  3. **a near-post defender** whenever the ball reaches our byline, since this keeper leaves the near post open (2 of HELIOS's 4 goals against v1).

**D4. Attack the ball, not the man. [R]**

- Win the ball by stepping into the passing or dribbling lane. A dribbler's ball is loose between touches; a pass is a race we can compute.
- The presser's target is **where the ball will be in ~2 cycles**, not a point goal-side of the carrier. The cover blocks the dribble path 5 m behind.
- Tackle at `wm.self.tackle_probability` ≥ ~0.75.
- Measured in the prototype:

  | Defending style | Conceded per match |
  |---|---|
  | "Jockey and delay" (v2, v3A–C) | 3.0–3.7 |
  | Attack the ball (v3D) | 2.75 |

  Against the passive v2 defense, HELIOS lost the ball on a pass a median 3–4 times per match, against 7–65 such turnovers per team in its mirror matches. A team that only delays rarely gets the ball.

  **[R2] This holds only inside the crude prototype.** Inside the live agent's deep goal-side man-marking, both variants were neutral against HELIOS (Δ +0.05 ± 0.35 over 24 matches each, §2.6):
  - aiming the presser at the ball's next position;
  - replacing the whole defense with the prototype's zonal one.

  v12's own tuning had already found that jockeying closer (0.6 m) is worse. So what matters is the defensive structure as a whole, not this one principle.
- **Never tackle through a player's back.** If the carrier is between you and the ball, dashing and facing the ball, the server calls the tackle a foul half the time (v3D: 1.2 fouls per match). Tackle from the front or side; otherwise get goal-side and wait for his next touch.
- **Never** use `foul=True`: free kicks, cards, and lost tiebreakers.

**D5. Let them shoot from distance.** From ≥ 24 m the keeper catches everything, so we don't press shots there. We deny the 14–20 m zone instead. (HELIOS rarely takes long shots, so in practice this means: keep them out of the golden zone and make them recycle the ball, which gives us interception chances.)

**D6. Defend the space behind us too.** Our anchor stays deep enough that a ball over him isn't a free run at our keeper, but no deeper than ~20 m beyond the ball, so the block stays compact. HELIOS completes 92% of its 30 m+ passes against a disorganized team.

**D7. Press on triggers, not all the time.** Press higher with two players only when a trigger fires:

- their keeper's clearance (we know the landing zone);
- a receiver with his back to our goal near the touchline;
- a slow or backward pass;
- a ball heading to a player we can reach in ≤ 3 cycles.

Otherwise hold the shape and save legs (§3.8).

**D8. Offside line as a weapon (later).** All four of us see the same exact state, so we could step up together on their backward passes. It's medium value and risky with an automatic keeper behind, so it comes after everything else works.

### 3.5 Transitions

**T1. Winning the ball: look forward first.** Right after a regain, most opponents are on the wrong side of the ball; HELIOS keeps only its last outfielder near halfway (x ≈ −6 in its own frame) while it attacks. The first options checked are the ball in behind to the runner, and a carry into the space. Only when neither is on do we secure possession.

**T2. Losing the ball: one counter-presses, everyone else recovers.** For a few cycles the nearest player presses the new carrier, but only if he can get there in ≤ 3 cycles and isn't the anchor. Everyone else sprints goal-side immediately. That's one of the few times we spend stamina freely.

**T3. Their keeper has it: set the trap.** His restart goes to (−10, ±25) in his own frame (our x ≈ +10, y ≈ ∓25), on the flank opposite the ball, at 2.7 m/cycle. It gets intercepted roughly 16–23 cycles later. Our nearest wide player and runner pre-position on that line once play resumes. That's a regain 30–40 m from their goal.

**T4. Our keeper has it.** His restart goes to our (−10, ±25), opposite the ball. Our wide player on that side moves to receive it, and the opponent's trap, if any, is visible in the state.

### 3.6 Restarts we don't control

Kick-offs, free kicks, corners and kick-ins are run by the framework for both teams, so we can't change them. We can be ready for the first play-on cycles: the keeper-restart trap (T3/T4), and second balls after their corners (the guard and anchor hold the box and clear wide).

### 3.7 Game management

| Situation | Adjustment |
|---|---|
| Leading, last ~300 cycles | Risk weight ↑: safer passes, clear earlier in our half, two players stay behind the ball, fewer presses |
| Drawing | Default |
| Trailing, last ~300 cycles | Risk weight ↓: anchor allowed into midfield, accept 16–20 m shots, press their build-up with two |
| Trailing by 2+ late | Also accept 20–24 m shots across the keeper (~50%) when nothing better exists |

Tiebreakers reward goal difference first, so we don't sit on a one-goal lead with all four in the box. Scrambles (25% of HELIOS goals) punish that.

### 3.8 Energy management

A full sprint empties a player in ~100 cycles, and a tired player is 40% slower (§1).

- **Sprint (dash 100):** intercepting a ball we can win, the presser's approach, recovery runs after a loss, runs in behind once the pass is on, and the defensive line catching up with the ball.
- **Jog** (power ≈ just enough to arrive in time): everything else, especially the far-side players re-shaping.
- **Keep ~3,500+ stamina** outside decisive moments, so the next burst exists.
- **Measure** stamina at full time and speed in the last 300 cycles.
- **[R] Hard rules, because the framework won't protect us.** `intercept` and `dribble` always sprint, and stamina below 2400 eats recovery permanently. Prototype v2's striker finished matches at effort 0.60 and recovery 0.82. With the rules below, prototype v3D had **0 of 48** player-matches with any recovery loss.
  - Above 3,500: free.
  - 2,600–3,500: dash power capped linearly from 100 down to 30.
  - Below 2,600: cap 30.
  - Below 2,700: no `intercept` (walk to the interception point with capped power) and no `dribble` (pass or hold instead).

### 3.9 Reading the opponent

A human coach watches the first minutes and adjusts. Our agent sees the same thing in the state. The rule stays the same; only the weights shift, all computed from shared state.

| Opponent type | Tell-tale sign in the state | What changes for us |
|---|---|---|
| High press (HELIOS) | Their deepest outfielder > 30 m from their goal while we have the ball | Ball in behind is on often (P2); keeper trap (T3) |
| Deep block / park the bus | Their deepest outfielder < 20 m from goal, 3+ behind the ball | P2 never fires; width and cut-backs (P3), patient carries to the box edge, crash the box (P8) |
| Swarm (starter-like) | 3+ of them within 10 m of the ball | One quick pass out of the swarm, then the far side; their far wing is empty |
| Static (Agent2) | Nobody moves | Carry straight to the golden zone and shoot across the keeper |
| Man-markers | Each of our players has an opponent within ~3 m | Rotations: the runner drags his marker away and the wide player attacks the space left |
| Foulers | Fouls called against them | Carry more in midfield (we win free kicks); keep the ball away from their box edge where they can't foul safely |

### 3.10 [R] Improvised tactics: tricks specific to this game, and where each stands

A human coach's first question about a new league: what is different about it, and how do we exploit that? These ideas come from the mechanics in §1 and the scouting in §2, not from standard coaching.

| # | Idea (coach's words) | Why it should work here | Status |
|---|---|---|---|
| I-1 | **Near post from the byline** | From tight angles this keeper covers the far post | ✅ Tested: 8 of 8 (far post 0 of 5). **[R2]** It depends on where the keeper stands, and the live agent's shot model already handles it |
| I-2 | **Attack the ball, not the man** | HELIOS dribbles with the ball 2–4 m ahead of the carrier; a presser aimed at the ball's next spot nicks it | ✅ Tested: best defense (2.75 conceded per match vs 3.0–3.7) |
| I-3 | **Near-post defender** (I-1 in reverse) | Their wingers reach our byline and score at our near post | 🔶 Seen: 2 of HELIOS's 4 goals against v1; to build |
| I-4 | **Bait the press, then go long** | HELIOS's line follows the ball. Keep it in our half and all four come up; a firm ≤ 30 m ball to a striker parked at halfway (onside in his own half) runs at a keeper who stays home | 🔶 Partly: 67% of balls received behind HELIOS's last outfielder were completed in v2, but they became few shots → E-1 |
| I-5 | **Keeper-clearance trap, both ways** | Each keeper's restart goes to (−10, ±25) in his own frame, opposite the ball | 🔶 Seen: the starter won all 8 of Agent2's clearances we inspected; one prototype goal came from *our* keeper's clearance reaching our striker. **[R2]** We can't pre-position for it: the restart is a set play, so our code isn't called until play resumes |
| I-6 | **Knock-and-run** | Pushing the ball 10–15 m into empty grass and sprinting beats the dribble's 0.77 m/cycle | ⬜ Untested → E-14 |
| I-7 | **Carry off their block's line** | HELIOS's blocker heads for a point on the straight line from the ball to *its* goal centre at 0.7 m/cycle ([bhv_block.py](src/behaviors/bhv_block.py)). A diagonal or wide carry leaves him in the wrong place | ⬜ Untested |
| I-8 | **Overload one flank, then switch** | HELIOS's shape is driven by ball position, so the far wing empties as it shifts | ⬜ Untested |
| I-9 | **Crash the box** | 4 of 15 mirror goals were scrambles | ⬜ Untested in the prototype |
| I-10 | **Make them foul in midfield** | HELIOS foul-tackles when uncarded and outside its own box. Each foul gives us a free kick and costs them a card (tiebreaker) | 🔶 Seen: 1.6–3 HELIOS fouls per match against the prototypes |
| — | ~~Run at their tired legs~~ | Opponents' stamina isn't in the world model (no `stamina` on `Player`, [idl/service.proto](idl/service.proto)) | ❌ Dropped |

---

## 4. From a footballer's head to the agent

### 4.1 How a human decides, and what each step becomes

| Human (every second) | Agent (every cycle) |
|---|---|
| **Scan**: where are the ball, teammates, opponents, the space? | Read the full exact state into plain floats once per cycle: positions, velocities, bodies, stamina, mode, score, time |
| **Know the team plan**: "I'm the left winger; when the ball is on the right I tuck in" | Compute the shared role assignment (§4.5). Every player gets the same answer from the same state |
| **See the options**: pass to feet, into space, through, switch, cut back, dribble, shoot, shield, clear | **Option generator**: football-shaped candidate actions, a few hundred at most (§4.3) |
| **Predict**: "will it get there, who gets there first, where will he be?" | **Opponent model**: exact ball rollout plus a reach-time race for every player (turning and momentum included). This is the opponent's best response for the race to the ball |
| **Value**: "is that a better situation for us?" | **Evaluation function** V(s): the coach's judgment in numbers (§4.4) |
| **Choose** the best risk/reward | **Expectimax**: value = P(success) × V(success) + (1 − P) × V(turnover); pick the max. Look one more move ahead in the final third when time allows |
| **Execute** with the right technique | Map to `Action.*`: weight of pass (`arrive_in`), one touch vs set the ball, dribble target, dash power |
| **Off the ball**: "where should I be to help?" | Role-specific positioning search over sampled points (`Tools.points_around`) scored by the role's value |

### 4.2 The formal model, for the report

- **State s:** ball (position, velocity), 10 outfielders and 2 keepers (position, velocity, body angle, stamina), game mode, cycle, score. It is fully observable and exact.
- **Actions:** for the player on the ball, `kick` (target, arrive_in), `kick_one_step`, `dribble`, `hold`, `clear`, `advance_ball`, `stop_ball`. Off the ball: `go_to_point` (target, power), `intercept`, `tackle`, turns ([interface.py:62-93](src/student/interface.py#L62-L93)). We use them as macro-actions with parameters drawn from the option generator.
- **Transitions:** ball physics are deterministic apart from small kick noise (§1). Players move under known dash, decay and turn physics. Tackles succeed with known probability.
- **Opponents:** policy unknown. For **ball races** we assume a best response: every opponent goes for the earliest point at which he can reach the ball. That is worst-case, i.e. minimax for the race. For **positions after the race** we assume they keep their current shape and drift toward the ball. HELIOS does both, and anything smarter only makes the race assumption more accurate.
- **Reward:** +1 for our goal, −1 for theirs. The evaluation V approximates the expected goal difference of a state over the next few seconds.
- **Search:** depth-limited expectimax over our macro-actions against the opponents' best-response races. It is anytime: iterative deepening on the most promising options while `agent.budget` allows.

This fits the course: adversarial search, evaluation functions, depth limits, move ordering and pruning, anytime search under time limits. It is also what the PDF hints at: "considers the various possible actions for the other team"; "analyse the tradeoff of increasing granularity of the sampling versus increase in branching factor".

### 4.3 On the ball: the option generator and the race

**Options a good player would consider, as generated candidates:**

| Option | Generated as | Typical count |
|---|---|---|
| Shoot | 7–9 aim points across the goal mouth, 0.7 m inside each post; one-touch now vs set-and-strike (`kick(…, 1)`). From the byline corner, the near post is the first candidate (§2.3) | 14–18 |
| Pass to feet | Each teammate's predicted position plus `points_around(r = 1–3 m, n = 4–8)`, at a firm pace: v0 = 0.06·d + 1.2, so `arrive_in` = ⌈log(1 − 0.06·d/v0) / log 0.94⌉ | 30–80 |
| Lead / through ball | Points 5–20 m ahead of each teammate toward goal or space, kept only if he is **onside now** (x < `wm.offside_line_x`, or in his own half) and wins the race | 20–60 |
| Switch | The far-side teammate and the space ahead of him | 5–10 |
| Cut-back | From the byline zone: points in the penalty-spot area (x 38–44, \|y\| < 6) where the runner or support can arrive | 6–12 |
| Carry | 8–16 directions × 2–3 lengths (3, 6, 10 m) | 16–48 |
| Shield | `hold` | 1 |
| Clear | wide and long (`clear`) | 1 |

**The race (success probability)**

1. Roll the ball forward cycle by cycle with decay 0.94.
2. For every player, compute the first cycle he can get the ball within his kickable radius (the keeper's 1.2 m catch area inside his box): the turn cycles from his body angle and speed, then the dash distance.
3. Margin m = (first opponent cycle) − (our receiver's cycle).
4. P(success) = σ(k · (m − m₀)), fitted to observed completions (§8, E-4). Kick noise widens the uncertainty on long passes.

The same race gives the carry's safety (can any opponent reach the dribble path before our next touch?) and the shot's chance (the keeper-and-defender race, calibrated to §2.3).

**Expectimax value of an option**

Q(a) = P(a) · V(state after success) + (1 − P(a)) · V(turnover at the loss point)

The loss point comes from the race: where the first opponent gets it. That makes "losing it near our box" expensive and "losing it at their corner flag" cheap. These are exactly the coach's instincts in P5.

**Search shape (anytime)**

1. Cheap filters first: drop options whose race margin is hopeless. That is move ordering and pruning.
2. Score the rest one-ply.
3. If time remains, deepen the top-k (k ≈ 5–10) two-ply: from the receiver's predicted position, with opponents moved toward the ball at 1 m/cycle, take the receiver's own best option. This finds "pass to the wide man who can cut back" and "pass to the runner who has a shot". It's the agent's version of a third-man run.
4. Stop when `agent.budget.decision_remaining_ms` < ~50, or at a per-decision cap derived from `remaining_ms` (§4.7).

### 4.4 The evaluation function V(s): the coach's judgment in numbers

V(we have the ball at q, with receiver R) =

| Term | Meaning | First version |
|---|---|---|
| **Chance** xG(q) | Probability R scores if he shoots from q now | Keeper-race model calibrated on §2.3, times the defender-block check |
| **Threat** xT(q) | Value of *having the ball* at q, from zones | Hand-made grid first (golden zone high, own third low). Later re-estimated from replays as P(goal within 100 cycles \| controlled in zone), §8 E-9 |
| **Time & space** | How many cycles R has before the first opponent can pressure him | Race margin to R, capped |
| **Bypassed defenders** | Opponent outfielders now between the ball and their goal minus before; "behind the line" bonus | Count from positions |
| **Rest defense** | Do we still have a player goal-side of the ball and central? | Penalty if not (P6) |
| **Danger if lost** | Opponent xT at the loss point | Mirror of xT |

Weights start from football sense and are tuned by match results (§7, B8). The table *is* the coach's playbook, written as numbers, which is why it generalizes better than if-then rules.

**[R] Two lessons the prototype paid for:**

- **Possession needs its own value.** v1 valued only field position (xT). In our half that is ≈ 0 for every option, so a pass with 10% success (q = 0.01) beat keeping the ball (q = 0.004). The result was 22% possession and the same intercepted kick-off pass five times. The fix: V(ours) = 0.08 + gradient + xT, and V(turnover) = −(0.08 + their xT). Every turnover then costs at least ~0.16 goals of swing, about one possession's worth. (HELIOS mirror matches: ~1.25 goals per team from ~15–20 possessions, so ~0.06–0.08 per possession.)
- **Possession needs a pull toward goal.** v2 had the base value but an xT that is flat beyond 35 m. It kept the ball and went nowhere: 291 passes under 10 m and 4 shots in 8 matches. A linear term (+0.12 across the pitch) gives every forward metre a price.

These are the two classic coaching failures, "kick and rush" and "tiki-taka without penetration", reproduced by changing one term at a time. The evaluation has to avoid both.

### 4.5 Off the ball: roles and positions

**Which phase are we in?** This is computed first, from shared state, by every player.

| Phase | Condition |
|---|---|
| **Ours** | A teammate can kick the ball, or our earliest reach time to the ball is at least 2 cycles ahead of theirs |
| **Theirs** | The reverse |
| **Contested** | Otherwise |

When the ball is loose or contested, the teammate with the earliest reach time is the **Interceptor** (the only one who runs `Action.intercept`). The other three take roles for the phase we expect after the race: in-possession roles if we're ahead in the race, defensive roles if not. The 2-cycle margin is my call; tune it in B1.

**Role assignment (exact, every cycle, identical for all four)**

- In possession: Carrier (whoever is on the ball), Support, Runner, Anchor. "Width" folds into Support or Runner depending on ball side.
- Out of possession: Presser, Cover, Guard, Marker / out-ball.
- Each role has a target point computed from the state. Example: the presser's target is where the ball will be in ~2 cycles, nudged goal-side **[R]**; the guard's is the penalty spot when the ball is wide in our third.
- The cost of player i taking role j is his reach time to that target, plus a small stamina term, times the role's priority (the presser's lateness hurts most).
- Try all 4! = 24 permutations and take the minimum total cost; ties go to the lower uniform number. This costs microseconds.
- Natural result: roles rotate as play moves, like futsal rotations, and **never** two chasers or none.

**Positioning within a role (sampled search)**

Each role scores ~8–24 candidate points near its target point (`points_around`, radii 2–8 m) and goes to the best one:

| Role | What its value rewards |
|---|---|
| Support | An open lane from the carrier (race margin along the lane); 8–15 m away at an angle; facing forward; not in front of the carrier's best through-ball line |
| Runner | Onside margin; space ahead (distance to the nearest defender toward goal); through-ball race margin; for cut-backs, arriving at the spot on time |
| Anchor | Goal-side of the ball, central, 15–25 m behind it; covering the most dangerous counter lane |
| Presser | The ball's position ~2 cycles ahead, nudged goal-side **[R]**; arrival time; tackle when ≥ 0.75 and not through his back |
| Cover | 5–8 m behind and inside the presser, cutting the pass to the most dangerous receiver |
| Guard | On the ball–goal line 14–20 m out, or on the cut-back spot when the ball is wide in our third |
| Marker | Goal-side of the most dangerous free opponent at 1.5–3 m, ball-side; becomes the out-ball on a regain. "Most dangerous" = their xT at his spot × how open a pass to him is (race margin) |

### 4.6 Coordinating without talking

People coordinate through calls, eye contact and drills rehearsed in training. Our players coordinate by **running the same deterministic functions on the same exact state**.

1. Team-level decisions (roles, who intercepts, who presses) use only **shared state**, never `agent.memory`.
2. Everyone's reach times come from **one function applied to all players**, self included. Do not mix `wm.intercept_table.self_reach_steps` with `first_teammate_reach_steps`. Each comes from that player's own intercept table, and nothing guarantees two players' tables agree about who is faster. That gives two chasers, or none.
3. Ties break by uniform number.
4. Hysteresis is stateless: swap roles only when the cost improves by a margin (e.g., > 2 cycles). Every player computes that margin from the same state, so everyone switches on the same cycle.
5. **Passes and runs agree by construction.** The runner's run target comes from a shared function, and the carrier's option generator includes "the ball to where the runner is going". Once the ball is kicked, the receiver is simply the fastest teammate to it.
6. Check it in matches: `python3 a3.py why --stack chase` should show 0 cycles with 2+ of our players intercepting.

### 4.7 Spending the thinking time

- **Average budget:** 50 ms per cycle per player (75 s / 1500).
- **Expected cost (estimate, to be measured):** off-ball role assignment plus positioning ≈ 1–3 ms. On-ball search 20–100 ms (400–2,000 options at 25–55 µs each), but only one player is on the ball and only in a small fraction of cycles.
- **Per-decision cap:** min(200 ms, 10 × remaining_ms / remaining_cycles). Stop deepening when `decision_remaining_ms` < 50.
- **Plain Python floats** in the search; numpy only for big batches.
- **Load time is charged:** nothing heavy at import; small tables built lazily.
- **Target:** use ≤ 50% of the budget locally. The grading machine may be slower, and the search is anytime, so it degrades gracefully.

---

## 5. Principle → mechanism → test

| Football principle | Agent mechanism | How we'll know it works |
|---|---|---|
| Only shoot from good positions (P4) | Shot value = calibrated P(goal); shoot when it beats every other option's value or exceeds θ (start 0.6) | Shots from ≤ 16 m vs > 20 m per match; conversion close to §2.3 |
| Aim across the keeper (P4) | Aim-point search over the goal mouth; set-and-strike if nobody is within 3 m | Conversion by distance band |
| Ball does the running (P1) | Passes compete with carries in one search, priced by the race | Completed 10–30 m passes; average pass length |
| Ball in behind (P2) | Through-ball candidates to an onside runner; arrival weight; keeper's box excluded | Goals and shots within 100 cycles of a through ball; completion behind the last defender (HELIOS mirror: 34–44%) |
| Width and the cut-back (P3) | Width targets for the wide roles; cut-back options from the byline zone; runner timing | Goals from cut-backs; share of attacks through the wide channels |
| Keep one back (P6) | Anchor role always filled in possession | Goals conceded within 100 cycles of our turnovers |
| One presser (D1) | 24-permutation role assignment | `why --stack chase` = 0; ≤ 2 of ours within 10 m of the ball when defending |
| Goal-side and inside (D2) | Defensive targets on the opponent→goal line, shifted inside | Shots against from ≤ 16 m |
| Guard the cut-back (D3) | Guard → penalty-spot area when the ball is wide in our third | Cut-back goals against |
| Attack the ball, never from behind (D4) **[R]** | Presser targets the ball's position 2 cycles ahead; tackle at ≥ 0.75 unless the carrier is between us and the ball, dashing and facing it; `foul=False` always | Goals against (prototype: 2.75 per match); fouls per match (prototype: 1.2, target ≈ 0); yellows = 0 |
| Near post (P3, I-1, I-3) **[R]** | Shot candidates include the near post from the byline corner; a defender takes our near post when their winger reaches our byline | Goals for and against from the byline corner |
| Firm passes (P1) **[R]** | v0 = 0.06·d + v_end; no candidate passes over ~30 m unless the race margin is large | Completion at 10–20 m (prototype v1 slow passes: 1 of 8) |
| Press on triggers (D7) | Two-player press only when a trigger is in the state | Regains in their half per match |
| Win it, go forward (T1) | On a regain, first candidates are in behind and carries | Cycles from regain to shot |
| Counter-press, then recover (T2) | After a loss: nearest presses ≤ N cycles if reach ≤ 3; others recover | Goals against after our losses |
| Keeper trap (T3) | Pre-position on the known clearance line after their catch | Regains from their keeper's restarts |
| Manage the game (3.7) | Risk weight by score and time | GD in matches decided by one goal |
| Save your legs (3.8) | Dash power by role urgency and stamina; hard caps below 3,500; no `intercept` or `dribble` below 2,700 **[R]** | Recovery < 1 at full time (prototype v3D: 0 of 48); speed in the last 300 cycles |
| Read the opponent (3.9) | Opponent-type features from shared state shift evaluation weights | No regression against any opponent type in B8 |
| Never crash (§1) | try/except around every decision; always end with a fallback action | 0 INVALID matches; 0 cut-offs |

---

## 6. Everything we considered, ranked

### 6.1 How the agent decides

| Rank | Approach | Verdict |
|---|---|---|
| 1 | **One-ply expectimax over football-shaped options + shared role assignment + role positioning search** | Core. Highest value per effort, fits "formal model + search", cheap enough (§4.7) |
| 2 | Two-ply on the top-k options in the final third (receiver's best follow-up) | Add once rank 1 works. Gives third-man and set-up-the-shot play |
| 3 | Joint pass-and-run planning through shared conventions | Built in from the start (§4.6) |
| 4 | MCTS with rollouts | Too slow per decision in Python and needs a good rollout policy. Offline analysis only |
| 5 | Full minimax over joint actions (4 of ours × 4 of theirs) | Intractable; the role assignment is the tractable version |
| 6 | Hand-coded if-then playbook (the starter) | Only as fallbacks. The PDF warns that hard-coding fails on varied tests |
| 7 | Learning (RL, regression policies) | Not allowed ("fundamentally different mathematical underpinning") |

Offline tuning of a few evaluation weights by self-play grids is calibration, not learning. We keep it, and say so in the report.

### 6.2 How we attack

| Rank | Pattern | Evidence | Notes |
|---|---|---|---|
| 1 | Ball in behind a high line → runner → shot from ≤ 16 m | 41–59 m of space behind HELIOS; keeper stays home; ≤ 16 m shots ~100%; **[R]** 67% of balls behind their line completed in v2, but few shots yet | Fires only when space and race say so; needs a finishing plan for the runner |
| 2 | Wide carry → **[R] near-post shot from the byline corner**, else cut-back to the arriving runner | 7 of 15 HELIOS mirror goals; near post 8/8 vs far post 0/5; cut-back 5 goals from 14 | Works against deep blocks too |
| 3 | Central carry into the golden zone against a passive block | 3 of 15; HELIOS stands off ~6 m | Release before contact |
| 4 | Crash the box on shots and crosses | 4 of 15 were scrambles | Cheap to add |
| 5 | Keeper-restart trap | Clearance target is fixed in the code | Regains 30–40 m from goal |
| 6 | Short-passing possession | The starter: 75 passes, 0 goals | Only as security, not as a plan |
| 7 | Long shots | 0 of 18 from 24–29 m | Never |

### 6.3 How we defend

| Rank | Approach | Notes |
|---|---|---|
| 1 | Zonal pressure–cover–balance with one presser, golden-zone and cut-back guard, goal-side positioning; **[R]** the presser attacks the ball (v3D: 2.75 conceded per match vs 3.0–3.7 for delaying variants) | Core. Box marking is still the open problem (E-12) |
| 2 | Plus goal-side marking of the most dangerous free runner | The marker role; covers HELIOS's #5 cutting in |
| 3 | Triggered two-player press | Only on triggers (D7) |
| 4 | Synchronized offside step-up | Later; risky with the auto keeper |
| 5 | Low block, all four in the box | Late-game only; scrambles punish it and it kills counters |
| 6 | Tackle-first defending, tackles through a player's back, or any `foul=True` | Rejected: 10-cycle freeze, fouls called (1.2 per match in v3D), cards, tiebreakers. A tackle from the front at ≥ 0.75 is part of rank 1 |
| 7 | Everyone to the ball (the starter) | Rejected: 0–6 |

---

## 7. Build order with gates (Sun 25 Oct → Thu 29 Oct)

The Phase-1 deadline is **Thu 29 Oct, 17:00**. The silent period starts Wed 28 Oct.

Gates are averages over the number of matches shown, run 10 at a time on separate ports (each match ≈ 65 s wall). Against HELIOS, use ≥ 20 matches per decision, because mirror games produce only ~2.5 goals.

| Step | What | Why in this order | Gate (done when) |
|---|---|---|---|
| **B0** | Harness: batch runner, replay scouting (goals, shots, passes, shape, stamina), fixed opponent set (Agent2, starter, HELIOS, our previous build) | Every later step is judged by it | One command gives GD, xG, shot map, fouls, CPU for N matches |
| **B1** | State snapshot in plain floats; exact ball rollout; one reach-time function with turning and momentum, checked against `ball_reach_steps`; deterministic role assignment | Everything else uses these | Reach-time error ≤ 1 cycle on 90% of checks; 0 double-chase cycles |
| **B2** | Finishing: shot model calibrated on §2.3 (including the byline near-post map); aim search; set-and-strike rule | Turns the starter's 0 goals into goals immediately | vs Agent2: ≥ 8 goals per match (5 matches; the prototype got 6–9); 0 shots from > 24 m |
| **B3** | On-ball expectimax: passes, through balls, switches, cut-backs, carries, shield, clear; **possession base value + forward gradient + firm passes [R]**; granularity experiment (E-8) | The engine of the attack | vs starter: GD ≥ +3 per match (10 matches; prototype 3–0 in 1); vs Agent2: ≥ 10. Possession vs HELIOS ≥ 45% without falling below 3 shots per match |
| **B4** | Defensive organization: presser **attacking the ball [R]**, cover on the dribble path, guard, marker; near-post defender; tackle ≥ 0.75 except through a player's back; no `foul=True`; then the box-marking work (E-12) | HELIOS scores 5.8 a game against a swarm, and still 2.75 against the prototype | vs HELIOS: goals against ≤ 2.0 per match (20 matches); fouls ≤ 0.3 per match |
| **B5** | Off-ball attack: anchor, runner on the shoulder, width, cut-back runs, box crashing, keeper trap | Gives the carrier options worth searching | vs HELIOS: goals for ≥ 1 per match |
| **B6** | Transitions (T1, T2), game management (3.7), stamina policy (3.8), opponent reading (3.9) | Polishes what B3–B5 built | vs HELIOS: GD ≥ 0 over 20 matches |
| **B7** | Budget and robustness: anytime caps, profiling, try/except plus fallbacks | Can't lose matches to time or crashes | ≤ 50% CPU used; 0 cut-offs; 0 INVALID in 30 matches |
| **B8** | Tuning (small self-play grids over evaluation weights) and robustness vs variants we write: a deep-block team and a high-press team | Unknown TA agents | No regression vs any opponent in the set |
| **B9** | `report.txt`: formal model, search, evaluation, efficiency, the granularity study | Graded | ≤ 2 pages |

Suggested calendar:

- Sun–Mon: B0–B3.
- Tue: B4–B5.
- Wed: B6–B8.
- Thu morning: freeze, run final validation (20 vs HELIOS, 10 each vs the rest), finish B9, submit.

If time runs short, B2 + B3 + B4 already make a team that scores against static opponents and doesn't concede six to HELIOS. **[R]** The crude prototype already reached 6–0 against Agent2 and 0.42–2.75 against HELIOS, so those are the floors a real build must beat at each gate, not targets.

---

## 8. Experiments still to run

| ID | Question | Method | Decides |
|---|---|---|---|
| E-1 | Does the ball in behind really beat HELIOS's high line? | Drill: on a regain in our half, long ball over the press to an onside runner at halfway, against HELIOS; measure completions, shots, goals per attempt (20 matches) | How hard to push P2 |
| E-2 | ~~How good is the cut-back against this keeper?~~ | **Done [R]:** cut-back from (47, ±15): 5 goals from 14; near-post shot from (49, ±13): 8 of 8; far post 0 of 5 | P3 now shoots near post first |
| E-3 | Calibrated shot model | More drill spots: 14–24 m × 0–45°, aim offsets 0.5/0.7/1.0 m, one-touch vs set; 3 matches per spot | Shot threshold θ and the aim rule |
| E-4 | Calibrated pass-success model | Recompute the race margin at every kick in replays; fit σ(k(m − m₀)); check calibration by margin bins | P(success) in §4.3 |
| E-5 | When does a carry survive against HELIOS? | Replays of our builds: carry length vs nearest-defender distance vs outcome | The release distance in P7 |
| E-6 | Tackle model check | Replays: success vs (x, y) offset; confirm the 10-cycle freeze; measure power of backward tackles | Tackle threshold and direction |
| E-7 | Stamina policy | Compare dash-power policies by speed in the last 300 cycles and goals late | §3.8 numbers |
| E-8 | Sampling granularity vs branching (the PDF asks for this) | `points_around` n ∈ {4, 8, 12, 16}, r ∈ {1, 2, 4}; carry directions {8, 12, 16}; decision quality vs CPU | Option counts in §4.3; goes in the report |
| E-9 | Zone values (xT) | From the replay corpus: P(goal within 100 cycles \| team controls the ball in zone z), on a 6 × 4 grid | The threat term in V |
| E-10 | Offside semantics | Drill: a runner starts offside but stays > 2.5 m from the ball; check whether it's called | How freely runners can drift |
| E-11 **[R]** | Near-post map | Byline-zone spots x 44–50 × \|y\| 10–20, near vs far post, one-touch vs set; 1 match each | How big the second golden zone is |
| E-12 **[R]** | Stopping free runners on cut-backs, the biggest leak | Variants on v3D: track runners from 30 m out; two bodies in the cut-back zone once their winger passes our 18 m line; near-post defender. Measure the free-receiver share (now 25 of 28) and goals against, 12+ matches each | D3 |
| E-13 **[R]** | Tackle-from-behind filter | v3D plus the foul geometry check (§1); fouls per match should fall from 1.2 toward 0 without losing regains | D4 |
| E-14 **[R]** | Knock-and-run vs dribble | Drill against Agent2 and HELIOS: progress per cycle and loss rate of a 10–15 m push into space vs `dribble` | Carry options in §4.3 |

---

## 9. Risks and guardrails

| Risk | Guardrail |
|---|---|
| Over-fitting to HELIOS while TA agents differ | Exploits fire only when the state supports them (§3.9); test against a deep-block and a high-press variant (B8) |
| Two of our players chase the same ball, or nobody does | Shared-state role assignment with one reach function (§4.6); regression metric `why --stack chase` |
| Grading machine slower than ours | Anytime search keyed to `agent.budget`; ≤ 50% local usage |
| An exception voids a match | try/except around every decision; always emit a fallback (`hold`/`clear` on the ball, `go_to_point` off it) |
| Cards and fouls (tiebreakers, 4 v 5) | Never `foul=True`; tackle at probability ≥ 0.75 only from the front or side, never through a player's back **[R]** |
| Our runners caught offside | Onside check at the moment of the kick for every through-ball candidate |
| Back-pass to our keeper | Our keeper is never a pass target |
| Kick noise ruins precise balls | Aim 0.7–1 m inside the post; set the ball before long passes when there's time |
| Noisy match results | ≥ 20 matches per decision vs HELIOS; report mean GD with a confidence interval, not single scores |
| Sandbox | No file writes, threads or forbidden imports in `agent.py`; debug through `note()` and `a3.py why` |
| **[R]** Fouls from ordinary tackles | Geometry check before every tackle: no tackle when the carrier is between us and the ball, dashing and facing it (§1) |
| **[R]** Burn-out from framework actions | Hard stamina rules (§3.8); check effort and recovery at full time in every evaluation run |
| **[R]** Test harness overload | On this 20-core machine, 8+ simultaneous matches made some servers fail to kick off within `a3.py`'s 30 s window ("NO_SHOW_DATA"). Run ≤ 6 at a time, 1 s apart, and discard INVALID matches |

---

## Appendix A: how the numbers were measured

- **Clean copy:** `git archive 508c1a1` extracted to a scratch folder, the binaries and generated stubs linked in, and run with the repo's `.venv`. `a3.py doctor` reported all good.
- **Matches:**
  - starter vs HELIOS ×6 (both sides);
  - HELIOS vs HELIOS ×6;
  - starter vs Agent2 ×1;
  - shooting drills ×9 (one per spot; the cut-back drill failed by design, see E-2).
- **Replay parsing:** `.rcg` v6 show lines (positions, velocities, stamina, command counters) and playmode lines. A touch is a rise in a player's kick, tackle or catch counter. Passes and dribbles come from the sequence of touches, shots from kicks heading inside the posts with enough pace, goals from `goal_l`/`goal_r` modes.
- **Server and player parameters:** read from the `server_param` and `player_type` lines in the replays.
- **Simulator rules:** tackle probability, foul handling, tackle freeze and kick noise were read from rcssserver's `src/player.cpp` (GitHub master).
- **Search cost:** a micro-benchmark of candidate-pass rollouts on this machine.
- **Caveats:**
  - Pass counts under 10 m are polluted by dribble touches that got tackled, so only the 10 m+ bins are quoted.
  - Yellow-card counts come from the final frame, so a player sent off on a second yellow would be missed.
- **The scripts** (`rcg.py`, `scout.py`, `shape.py`, `shots2.py`, `passes.py`, `drills/agent.py`, `run_batch.sh`) are throwaway and live in the session scratchpad. Copy them into the repo before relying on them again.
- **[R] Improvisation round:**
  - Prototype teams: `drills/spike.py` (v1), `spike2.py` (v2), `spike3.py` (v3 A/B/C/D/Z).
  - Drills: `drills/agent.py` (`Byline`, `BylineNear`, `CutBack2`).
  - Analysis: `assist.py` (final-pass freedom), `passlog.py` (joins our trace to replay outcomes), `batch.sh` (≤ 6 parallel matches).
  - All in the scratchpad. 39 valid prototype matches against HELIOS, 3 against Agent2 or the starter, and 3 drill matches. 14 more never kicked off (INVALID, harness overload) and were re-run or discarded.

## Appendix B: football ↔ code glossary

| Football | Code |
|---|---|
| Scan | Read `agent.wm` into a plain-float snapshot |
| Game model / playbook | The evaluation function and role definitions shared by all four |
| First / second defender | Presser / Cover roles |
| Fixo / anchor | Anchor role (rest defense) |
| Pivot / runner | Runner role (depth, in behind) |
| Weight of pass | `Action.kick(agent, target, arrive_in)` |
| Set the ball, then strike | `Action.kick(agent, target, 1)` (up to 3 touches) vs `Action.kick_one_step` |
| Shield | `Action.hold` |
| Row Z clearance | `Action.clear` |
| Go and get it | `Action.intercept` (only the role-assigned player) |
| Stay on your feet | Tackle only if `wm.self.tackle_probability` ≥ 0.75 and not through the carrier's back; never `foul=True` |
| Attack the ball | Presser's target = the ball's position ~2 cycles ahead |
| Near post | From the byline corner: shoot at the near post; when defending: cover ours |
| Onside | Receiver x < `wm.offside_line_x` at the kick, or in his own half |
| Work rate | `max_dash_power` in `go_to_point` by role urgency and stamina |
| Video analysis | Replay scouting scripts (Appendix A) and `python3 a3.py why` |
