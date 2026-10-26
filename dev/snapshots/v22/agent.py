# COL333 A3 agent (v22 = v21 + experimental switches, all off by default).
#
# On the ball: expected-value search over every candidate, no hard filters:
#     Q(a) = P(a) * V(success) + (1 - P(a)) * aversion * V(lose at a's end point)
#   * Candidates: shots (one-touch, or a 2-3 touch power shot when nobody can
#     challenge first), passes (direct, lead, ring, cut-back, cross, balls in
#     behind the defensive line), knock-ons (one touch into space, then a
#     sprint onto it), dribbles (including long drives at goal), kicks into
#     space, hold and clearance.
#   * P(pass) comes from a race between the ball and the fastest opponent;
#     balls in behind and knock-ons use a full-path race (first cycle our
#     player can reach the ball vs any opponent, keeper with his catch
#     radius). P(shot) comes from simulating the shot against defenders and
#     the keeper, through a table fitted on 220 real shots. P(dribble/hold) by
#     zone; in their half a dribble whose path a defender can reach first is
#     "exposed" and has its own probability. All are fitted on match logs and
#     updated online per player (Beta posterior).
#   * V(have the ball at p) = max(territory capped at 0.45, 0.9 * xG(p)), so
#     no state is worth more than the goal it leads to; xG(p) is our own shot
#     physics vs the keeper. V(lose) is the measured chance that the opponent
#     scores after winning the ball there.
#   * The ball carrier is never clamped to the offside line (he cannot be
#     offside); only receivers are checked.
# Off the ball: one deterministic team plan from the shared full-state world,
# so all four processes agree without talking:
#   * a shared reach estimator picks the single chaser;
#   * defence is goal-side man-marking (each attacker has a defender between
#     him and our goal, the holder's marker jockeys goal-side), assigned by
#     brute-force permutation over role costs;
#   * offside marks are tracked exactly as the referee does; a marked
#     team-mate never chases or receives the ball and walks back onside;
#   * a stamina governor keeps every player above the permanent-recovery-loss
#     threshold: dash power ramps down below FULL_ABOVE, and below HARD_FLOOR
#     the ball-chaser walks to the meeting point (Action.intercept always
#     sprints) and critical runs stop (0 of 240 player-matches lost recovery
#     vs full, against 12 of 96 for v12).
# Tackles: forward arc only, never with the referee's foul geometry; a
# professional foul (foul=True) only on a holder in our half, within 40 m of
# our goal and inside |y| < 18, outside our box, by a player without a card
# (A/B vs full: GD +0.37, 0.30 fouls and 0.15 yellows per match).
# Physics constants come from server_params. Every tunable lives in P.

import itertools
import math

from pyrusgeom.angle_deg import AngleDeg
from pyrusgeom.geom_2d import Vector2D
from src.student.interface import StarterAgent, Action, Tools, note


P = {
    # --- state values (a goal is 1) ---
    "V_BASE": 0.04, "V_PROGRESS": 0.62, "V_CENTRAL": 0.10, "V_FINISH": 0.45,
    "V_LOSE_BASE": -0.05, "V_LOSE_OWN": -0.92,
    # --- pass shaping ---
    "W_SPACE": 0.012, "SPACE_CAP": 8.0, "W_GAIN": 0.02,
    "PASS_MIN": 5.0, "PASS_MAX": 26.0, "PASS_MAX_WING": 38.0,
    "PASS_MIN_GAIN": 4.0,       # a pass that gains less needs pressure or a cut inside
    "PRESSED": 4.0,             # nearest opponent closer than this = under pressure
    "CUT_INSIDE": 6.0,
    "BACK_LINE_X": -22.0,       # above this x, no pass goes backwards
    "STOP_SPEED": 1.1,          # pass speed at the receiver that he can still stop
    "RECV_BUF": 0.7,
    # --- race -> probability ---
    "P_LOST": 0.30, "P_MIN": 0.28, "P_SPAN": 0.64, "P_SLOPE": 0.55, "ADJ_MARGIN": 0.8,
    "OPP_BUF": 1.05, "KEEPER_BUF": 1.85,
    # --- shots ---
    "SHOT_RANGE": 32.0, "SHOT_ZONE": 36.0, "ONE_TOUCH_ZONE": 24.0,
    # --- dribbles ---
    "DRIB_LENS": (5.0, 8.0), "DRIB_LONG": 12.0, "DRIB_LONG_SPACE": 5.0,
    "DRIB_CLEAR": 2.2, "DRIB_INWARD": 40.0, "DRIB_MIN_OPP": 1.15,
    "P_DRIB_BASE": 0.82, "P_DRIB_SLOPE": 0.015, "P_DRIB_MAX": 0.95,
    # --- commitment ---
    "COMMIT": 0.07, "COMMIT_FWD": 0.12, "COMMIT_CYCLES": 3,
    # --- risk ---
    "AV_LEAD": 0.12, "AV_LATE": 0.40, "AV_LATE_T": 0.35, "AV_MIN": 0.55, "AV_MAX": 1.8,
    "ADAPT": True,
    # --- off the ball ---
    "CHASE_HYST": 2.0, "EST_HORIZON": 45, "TURN_TOL": 12.0,
    "TIRED": 0.25,
    "ROLE_WEIGHT": {"cover": 2.2, "screen": 1.4, "near": 1.3, "far": 1.6,
                    "press": 0.9, "run": 1.0, "safety": 1.0, "rest2": 1.0, "link": 0.6},
    # --- tackles ---
    "TACKLE_NEED": 0.72, "TACKLE_NEED_BOX": 0.85, "TACKLE_NEED_CARD": 0.05,
    "TACKLE_FLOOR": 0.16, "TACKLE_FLOOR_BOX": 0.02,
    "NO_TACKLE_DEPTH": 9.0,     # never tackle this close to our goal line
    # --- v2 defence ---
    "DEF2": True,               # goal-anchored press / cover / mark tasks
    "PRESS_D": 1.2,             # presser stands this far goal-side of the holder
    "COVER_D": 6.0,             # cover this far goal-side of the holder, same line
    "MARK_D": 1.8,              # markers this far goal-side of their man
    "MARK_AHEAD": 8.0,          # only mark men no further than this behind the ball
    "LINE_MAX": 60.0,           # cover / marks never stand higher than this x
    "PRESS_X_MAX": 60.0,        # above this x the presser holds at LINE_MAX instead
    "RECOVER": True,            # a defender upfield of the ball sprints back
    "W_PRESS": 1.6, "W_COVER": 1.8, "W_MARK": 1.2,
    # --- v3 value model ---
    # Measured vs full (12 matches): P(they score | they win the ball) is
    # 0.71 in our third, 0.21 in midfield and 0.30 in their third, and our own
    # possessions score ~0 unless we reach a shot. So the value of the ball is
    # our finishing chance there, and losing it costs about a goal fraction
    # that is flat across midfield and rises toward our goal.
    # --- v4 defence: goal-side man marking ---
    "DEF_MAN": True,            # every attacker has a defender between him and goal
    "MAN_D": 3.5,               # marker distance goal-side of his man (max)
    "MAN_FRAC": 0.30,           # ... or this fraction of the man's distance to goal
    "MAN_LEAD": 3.0,            # cycles of the man's velocity to anticipate
    "SWEEP_DIST": 50.0,         # a man further than this from our goal is not marked
    "SWEEP_DEPTH": 10.0,        # the free marker sweeps this far goal-side of the ball
    "W_MAN": 1.3, "W_HOLDER": 1.6, "W_SWEEP": 0.8,
    "LEAD_RUN": False,          # project marked men at constant velocity (else inertia)
    # --- v10 offside marks (referee.cpp: mark at a team-mate's kick, call on touch) ---
    "OFFSIDE_MARKS": True, "ONSIDE_MARGIN": 1.5,
    "MARK_RETREAT": True,       # a marked player also walks back onside
    # --- v10 online calibration: Beta prior from the tables, own outcomes ---
    "ONLINE_CAL": True, "CAL_K": 15.0, "CAL_HORIZON": 40, "P_PASS_PRIOR": 0.65,
    # --- sampling granularity (E12) ---
    # --- v12 attack ---
    # The ball carrier cannot be offside: his own dribble/push is never
    # clamped to the offside line (v0a-v11 clamped it, so a carrier level with
    # the last defender had no forward option at all).
    "SELF_OFFSIDE_CAP": False,
    "V_HAVE_CAP": 0.65,         # having the ball is worth less than a good shot
    "HOLD_V": 0.90,             # holding creates nothing; it only buys time
    "POWER_SHOTS": True,        # also score 2-3 touch shots at POWER_SPEED
    "POWER_SPEED": 2.7, "SHOT_N": 9, "SHOT_POST_IN": 0.7, "SHOT_MIN_SPEED": 1.2,
    # Fitted on 220 real on-target shots (both teams, dev/shotcal.py): keeper
    # margin <0 -> 0.00, 0 -> 0.09, 1 -> 0.91, 2 -> 1.00, 3+ -> 0.94; a field
    # player on the path still let 47% through; 20 m+ on target scored 31%.
    "P_GOAL_TABLE": (0.10, 0.85, 0.93, 0.93, 0.93),   # by keeper margin 0..4+ cycles
    "P_GOAL_SAVED": 0.03, "SHOT_BLOCKED_P": 0.45,
    "SHOT_FAR": 18.0, "SHOT_FAR_SLOPE": 0.08,
    "DRIVE_LENS": (15.0, 20.0), # extra dribble lengths straight at goal with a clear lane
    "PUSH_LENS": (5.0, 8.0, 12.0, 16.0), "PUSH_MIN_OPP": 4.0,
    "THROUGH": True,            # lead passes 14-18 m into space ahead of forward runners
    # Balls in behind: full-path race (shared estimator) for runners on the line.
    "BEHIND": True, "BEHIND_AHEADS": (12.0,), "BEHIND_DY": (-5.0, 0.0, 5.0),
    "BEHIND_SPEEDS": (2.0, 2.6), "BEHIND_MIN_GAIN": 2.0,
    "REST_FOLLOW": False,       # rest defender: 3 m goal-side of their deepest man, not capped at halfway
    # Value of having the ball at p: max(territory capped at T_CAP,
    # XG_GAMMA * xG(p)), xG from our own shot physics vs the keeper.
    "XG_VALUE": True, "T_CAP": 0.45, "XG_GAMMA": 0.9, "XG_BLOCK": 0.5,
    "XG_KEEPER_SPEED": 0.9, "XG_TURN": 1.0, "XG_RANGE": 30.0,
    "SECOND_CHASE": False, "SECOND_MARGIN": 2.0,
    "DOUBLE_TEAM": False, "DT_X": -10.0, "DT_D": 5.0,
    "LANE_W": 0.0, "LANE_F": 0.25,   # man marks pulled toward the holder->man lane
    "ASSIGN_HYST": 0.0,         # cycles of credit for keeping last cycle's task
    "RING_N": 8, "RING_R": 3.0, "RING_ALWAYS": False, "LEAD_N": 4,
    "NO_BOX_HOLD": True,        # never hold inside our penalty area (back-pass risk)
    "HOLD_OWN_MIN_D": 0.0,      # in our third, hold only if nobody is closer than this
    "OUTLET_X": 8.0,            # while defending with the ball above this x, keep one runner up
    "ALWAYS_SWEEP": False,      # keep one player in the central shooting zone
    "SWEEP_X": -40.0,           # ... no higher than this x
    "SWEEP_RANK": 2,            # ... inserted as the n-th task (0 = first)
    "CHASE_THEIR_BALL": False,  # never run after a ball they already have
    # --- v5 stamina governor ---
    # Below recover_dec_thr * stamina_max (2400) the server lowers recovery for
    # the rest of the half, so a player never spends below RESERVE except for
    # a critical defensive run; between RESERVE and FULL_ABOVE power ramps down.
    "STAMINA_GOV": True, "RESERVE": 2700.0, "FULL_ABOVE": 4000.0,
    # --- v6 soft search ---
    # Hard filters left no candidate under pressure, and the fallback then
    # cleared the ball away (200 of 270 clearances vs full). Now every
    # option is scored by expected value with a continuous P instead.
    "SOFT_SEARCH": True,
    "MARGIN_HARD": -3,          # only passes this hopeless are skipped
    "P_LOST_SLOPE": 0.07,       # P for a lost race: P_LOST + slope * margin (margin < 0)
    "P_LOST_MIN": 0.06,
    "P_HOLD_PER_M": 0.22, "P_HOLD_MIN": 0.15, "P_HOLD_MAX": 0.90,
    "P_CLEAR": 0.17, "CLEAR_LEN": 25.0, "CLEAR_MAX_X": 10.0,
    "P_DRIB_TIGHT": 0.20,       # dribble P with no room at all (rises to P_DRIB_BASE)
    "ESCAPE": True,             # extra dribbles directly away from the nearest opponent
    # --- v7 calibrated probabilities (dev/calibrate.py on 25 v6 matches vs full) ---
    "CALIBRATED": True,
    # P(pass kept) by race margin 0, 1, 2, 3, 4, 5+ (cycles the best opponent is late)
    "P_PASS_TABLE": (0.25, 0.33, 0.62, 0.78, 0.86, 0.91),
    # dribble/hold P with a clear lane, by zone: our third, midfield, their third
    "P_DRIB_ZONE": (0.95, 0.74, 0.42),
    "P_HOLD_ZONE": (0.97, 0.87, 0.62),
    "VALUE": "territory",       # "territory" (progress-valued), "possession" or "hybrid"
    "V_TERR": 0.06,             # small tie-break for being further upfield
    "L_MID": 0.22, "L_HIGH": 0.30, "L_OWN_EDGE": 0.35, "L_OWN_GOAL": 1.0,
    # --- v15: plan-2 defence options (all off = v12) ---
    # Cut-back guard: on 40 wide final passes before full's goals vs v12 the
    # receiver took the ball at a median (-38, 6 toward the ball's side) with
    # our nearest player 3.8 m away. While their holder is wide in our third,
    # one task stands on that spot.
    "CUTBACK_GUARD": False, "CBG_X": -38.0, "CBG_Y": 6.0, "CBG_RANK": 1,
    "CBG_ZONE_X": -18.0, "CBG_ZONE_Y": 12.0, "W_CBG": 1.3,
    # Press lead: the holder's presser aims at where the ball will be in this
    # many cycles (its own velocity), instead of where it is now.
    "PRESS_LEAD": 0.0,
    # Plan-2 prototype defence (zonal): presser attacks the ball's position
    # P3D_LEAD cycles ahead, cover behind him on the ball-goal line, a guard on
    # that line or on the cut-back spot, one marker on the most dangerous man.
    "DEF_P3D": False, "P3D_LEAD": 2.0, "P3D_PRESS_D": 0.6,
    # Hard stamina rules: Action.intercept and Action.dribble always dash at
    # 100 and critical runs were allowed down to 0.6 * RESERVE (1620), so
    # 12 of 96 v12 player-matches vs full ended with recovery < 1 (worst 0.89,
    # effort 0.72). Below HARD_FLOOR the chaser walks to the interception
    # point at the governed power, critical runs stop, and below HARD_DRIB
    # dribbles are not candidates.
    # v16 (60/20/20 vs full/starter/Agent2): GD +0.17 / +0.15 / -0.10 vs v12,
    # 0 of 240 player-matches with recovery < 1. Blocking dribbles below
    # 2800 as well (HARD_DRIB) cost -0.50 +- 0.27 vs Agent2, so it is off.
    "STAMINA_HARD": True, "HARD_FLOOR": 2600.0, "HARD_DRIB": 0.0,
    # --- v17: own-third security and box defence (2026-10-25 diagnosis) ---
    # 103 of 226 goals conceded vs full (72 matches) followed our own last
    # touch in our third. In traced matches the framework clear sent the
    # ball back to the middle, tackles pushed it inward, passes from our
    # corner crossed our box, and contested balls flipped us to attack roles.
    "SAFE_CLEAR": False, "CLEAR_ANGLES": (0.0, 20.0, 40.0, 60.0), "CLEAR_SPEED": 2.6,
    "TACKLE_OUT": False,          # in our half, tackle toward the near touchline
    "NO_INWARD_OWN": False, "INWARD_X": -25.0, "INWARD_DY": 6.0, "INWARD_SAFE": 4,
    "MODE_SAFE": False, "MODE_SAFE_X": -20.0,
    "BOX_TIGHT": False, "BOX_R": 22.0, "BOX_D": 1.5, "BOX_FRAC": 0.10, "BOX_BALL_X": -20.0,
    # Cut-back screen: with their holder at our byline (x < CBS_X, |y| > CBS_Y)
    # one task stands CBS_D along his line to the cut-back spot, where it
    # covers the whole passing angle (a guard further away covers a slice).
    "CB_SCREEN": False, "CBS_X": -40.0, "CBS_Y": 8.0, "CBS_D": 4.0,
    "CBS_SPOT_X": -40.0, "CBS_SPOT_Y": 2.0, "CBS_RANK": 1, "W_CBS": 1.4,
    # Knock-and-run: the old push always kicked at full speed, so the ball got
    # there long before the carrier and every push beyond ~5 m was rejected
    # (mine > arrive + 1); after a ball in behind the runner could only
    # dribble (0.77 m/cycle) and was caught (16 of 18 lost). PUSH_RUN kicks
    # the ball to arrive when the carrier does, on three lines toward goal.
    "PUSH_RUN": False, "PUSH_RUN_LENS": (8.0, 12.0, 16.0, 20.0), "PUSH_RUN_ANGS": (0.0, 20.0, -20.0),
    "PUSH_RUN_MIN_OPP": 3.0,
    # Tactical foul (what full itself does). A foul=True tackle on a holder
    # rolls under foul_exponent 10 (foul_probability > tackle_probability),
    # always charges him (frozen foul_cycles = 5), and a successful one does
    # not freeze us. The referee calls it with p = 0.5 (direct free kick; an
    # indirect one in our box, so never there). A yellow comes only when the
    # holder is nearer to us than the ball (RESULTS A3.6, referee.cpp), so we
    # foul only with the ball nearer, only without a card, only on a
    # dangerous holder.
    "TAC_FOUL": True, "TF_NEED": 0.55, "TF_X_MAX": 0.0, "TF_GOAL_D": 40.0,
    "TF_NO_CARD_GEOM": False,     # False: accept the yellow risk (one per player: carded players stop)
    "TF_MAX_Y": 18.0,             # foul only on holders with |y| below this (wide fouls fed set pieces)
    # --- v19 attack options ---
    # Tackle-aware dribbles: in their half we lose the ball ~9.7 times a match,
    # 6.6 to tackles, mostly on dribbles (full tackles at p >= 0.8, i.e. the ball
    # within ~1.5 m in front of him). A dribble whose ball path a defender can
    # reach within DRIB_TACKLE_R before we get there is exposed: P x DRIB_EXPOSED_F.
    "DRIB_TACKLE_SAFE": True, "DRIB_TACKLE_R": 1.5, "DRIB_SPEED": 0.8,
    "DRIB_LEAD": 1.2, "DRIB_EXPOSED_F": 0.55,
    "DTS_X": 0.0,               # v20: only dribbles from beyond this x are checked
    "DTS_LEARN": True,          # v20: learn P(exposed dribble kept) online per zone
    # --- v20 knock-on ---
    # After a ball in behind (36 traced matches: 58 won by our runner, at a
    # median 34 m from goal with no outfielder goal-side and a chaser ~5 m
    # behind) the runner dribbled: Action.dribble kicks then dashes twice, so
    # he moves ~0.74 m/cycle while a sprinting chaser moves 1.0 and caught
    # him around x 25 (6 shots from 58). A knock-on is one touch into the
    # space toward goal (no wind-up: speed within what this touch can give)
    # and a sprint onto it; scored with the same full-path race as balls in
    # behind (me from the cycle after the kick vs every opponent, defenders
    # with tackle reach KNOCK_OPP_BUF, keeper with his catch radius).
    "KNOCK": True, "KNOCK_DIRS": (0.0, 20.0, -20.0), "KNOCK_SPEEDS": (1.0, 1.3, 1.6, 1.9),
    "KNOCK_MIN_OPP": 2.0, "KNOCK_X": -10.0, "KNOCK_MIN_GAIN": 4.0, "KNOCK_OPP_BUF": 1.4,
    "KNOCK_AIM_X": 12.0,        # aim toward (half - this, 0) when wide of the goal mouth
    "KNOCK_BONUS": 0.0,         # extra value per metre gained (on top of W_GAIN)
    "KNOCK_MAX_ANG": 80.0,      # v22: widest knock direction from straight upfield
    # v22 unmarking: support players (link; run too with UNMARK_RUN) pick,
    # among their role point and rings UNMARK_R around it, the onside spot a
    # firm pass from the ball's next holder reaches first (race margin >=
    # UNMARK_MARGIN), scored P(kept) x value, minus travel.
    # v22 predicted-receiver marking: their most dangerous pass target
    # (P(pass beats us) x danger of his spot) is marked PM_D goal-side,
    # everyone else stays at the deep MAN_D.
    "PRED_MARK": False, "PM_D": 1.2, "PM_MIN": 0.08, "PM_RANGE": 32.0, "PM_BALL_X": 10.0,
    # v22 two-ply chain (replaces the _with_next heuristic for the top CHAIN_K)
    "CHAIN2": False, "CHAIN_K": 6, "CHAIN_GAMMA": 0.92, "CHAIN_LAG": 0.34,
    "DEF_FORM": False, "FORM_PRESS": False, "ATT_FORM": False, "ATT_FORM_RUN": False, "ATT_FORM_X": 99.0,
    "BLOCK": False, "BLOCK_D": 4.0, "BLOCK_VEL_W": 0.6,
    "CONTEST_M": 5.0, "CONTEST_MIN": 6.0,   # chase a loose ball while within this many cycles of their reach
    "TACKLE_NEED_OWN": 1.0,                  # tackle need in our half outside the box (1.0 = TACKLE_NEED rules)
    "DRIB_COMMIT": 0.0,         # v22: Q bonus for continuing the previous dribble direction
    "PASS_LATE": 2,             # v22: accept_late for passes (13% of passes never left with 2)
    "IMIT": False, "IMIT_LAMBDA": 1.0, "IMIT_QSCALE": 10.0,
    "DRIB_ON": True,            # v22: False = carry only by knock-ons (kick + run)
    "SHOOT_OPEN": False, "SO_D": 24.0, "SO_ANGLE": 15.0, "SO_SPEED": 2.2, "SO_P": 0.8,
    "ALLIN": False, "ALLIN_X": 15.0, "RUN2_BACK": 3.0,   # v22: no rest defender beyond ALLIN_X
    "OTRAP": False, "OTRAP_LINE": -34.0, "OTRAP_BALL_X": -28.0,
    "EVADE": False, "EVADE_F": 0.85, "EVADE_NEAR": 3.0, "EVADE_X": -10.0,
    "TRAP": False, "TRAP_MAX_WAIT": 6, "TRAP_SPARE_CAP": 6, "TRAP_X_W": 0.05, "TRAP_T_W": 0.15,
    "SHOTLINE": False, "SL_R": 25.0, "SL_D": 3.0,   # v22: box markers on the open-post line
    "PASS_1T": False, "PASS_1T_NEAR": 2.2, "PASS_1T_DELAY": 2,   # v22: passes needing 2-3 touches
    "TACKLE_BEHIND_X": 999.0,   # v22: beyond this x, tackle even in the foul geometry (no card: a free kick at worst)
    "URGENT_D": 999.0,          # v22: no sprinting to a point further than this from the ball
    "VLEARN": False, "VL_SCALE": 1.0, "VL_OFFSET": 0.0, "VL_LOSE_SCALE": 1.0,
    "CPRESS": False, "CP_X": 0.0, "CP_CYCLES": 30,
    "REST2": False, "REST2_X": 0.0, "REST2_DX": 10.0, "REST2_Y": 6.0,
    "UNMARK": False, "UNMARK_RUN": False, "UNMARK_R": (4.0, 8.0), "UNMARK_MARGIN": 1,
    "UNMARK_MIN_D": 5.0, "UNMARK_SPREAD": 6.0, "UNMARK_TRAVEL": 0.004, "UNMARK_HYST": 0.02,
    # Breakaway support: with the ball beyond their last outfielder the run
    # point was ball.x + 8 (704 of ~1100 run cycles in 12 traced v16
    # matches), an offside spot. RUN_ONSIDE: trail the ball by RUN_TRAIL,
    # RUN_SQ_DY across the goal mouth (|y| <= RUN_SQ_Y) for a square ball.
    "RUN_ONSIDE": False, "RUN_TRAIL": 1.5, "RUN_SQ_DY": 9.0, "RUN_SQ_Y": 7.0,
}
P["ROLE_WEIGHT"].update({"mark1": 1.2, "mark2": 1.0})

# v22 IMIT: ranking weights fitted by dev/imitate.py (filled in after fitting).
IMIT_W = {'bx': -0.0, 'clear_gain': 0.0, 'clear_p': -0.3071, 'clear_space': -0.8926, 'closer': -0.0745, 'dist': -1.8801, 'dribble_gain': -0.787, 'dribble_p': 1.4853, 'dribble_space': 0.4222, 'gain': 0.9756, 'hold_gain': 0.0, 'hold_p': -1.2494, 'hold_space': -0.6866, 'k_clear': -1.8062, 'k_dribble': -0.6632, 'k_hold': 0.8108, 'k_knock': -0.1536, 'k_pass': 1.3268, 'k_shoot': 0.4854, 'knock_gain': 0.9577, 'knock_p': 0.3466, 'knock_space': 0.8737, 'near': 0.0, 'p': 0.8288, 'pass_gain': 0.1401, 'pass_p': -0.5473, 'pass_space': 1.4705, 'q': 0.5736, 'shoot_gain': 0.6648, 'shoot_p': 1.1006, 'shoot_space': 0.261, 'space': 1.4482, 'tx': 0.1702, 'ty': 0.8873, 'v_bad': 1.7054, 'v_ok': -0.7735}

# v22 VLEARN tables (dev/vtable.py, 364 replays vs full, smoothed by hand to
# be monotone where the counts are thin). Rows: ball x bin centres -45, -30,
# -15, 0, 15, 30, 45 (our attacking frame).
# VL_HAVE columns: their field players goal-side of the ball, 0..4.
VL_HAVE = ((-0.40, -0.40, -0.40, -0.40, -0.25),
           (-0.09, -0.09, -0.09, -0.09, -0.15),
           (-0.09, -0.09, -0.09, -0.09, -0.12),
           (-0.05, -0.08, -0.10, -0.10, -0.05),
           (0.05, 0.00, -0.01, -0.01, 0.00),
           (0.21, 0.09, 0.07, 0.02, -0.01),
           (0.30, 0.24, 0.20, 0.10, 0.05))
# VL_LOSE columns: 0-1 / 2+ of our field players goal-side of the ball.
VL_LOSE = ((0.65, 0.70), (0.62, 0.60), (0.45, 0.35), (0.25, 0.20),
           (0.25, 0.14), (0.25, 0.10), (0.10, 0.08))

# v22 DEF_FORM: where the four outfielders of the reference team (full) stand
# while defending, by ball cell (15 x 8 grid over the pitch, defending team's
# frame, its goal at -x). Averaged over 86k defending frames of 216 of our
# kept matches against it (dev/formation.py): a table learned by watching.
FORM_DEF = {(0, 0): ((-43.0, -18.3), (-39.2, -20.8), (-34.8, -4.2), (-17.0, -5.5)), (0, 1): ((-40.7, -10.3), (-36.5, -15.2), (-36.6, -3.2), (-18.3, -4.0)), (0, 2): ((-42.1, -7.6), (-37.3, -11.2), (-37.6, 0.7), (-21.6, -3.2)), (0, 3): ((-39.6, 1.3), (-36.8, -5.1), (-36.1, 6.7), (-22.4, 0.9)), (0, 4): ((-43.0, 3.8), (-38.4, -0.2), (-39.6, 10.5), (-22.6, 2.8)), (0, 5): ((-45.2, 8.6), (-37.3, 3.7), (-41.3, 15.6), (-20.9, 5.1)), (0, 6): ((-42.1, 6.2), (-34.1, 2.9), (-39.2, 17.7), (-18.0, 5.6)), (0, 7): ((-41.8, 5.6), (-32.3, 3.6), (-41.3, 24.1), (-16.6, 6.1)), (1, 0): ((-39.0, -19.5), (-34.5, -21.6), (-31.1, -4.7), (-13.6, -6.7)), (1, 1): ((-36.8, -12.2), (-33.0, -17.3), (-31.9, -3.6), (-14.1, -5.6)), (1, 2): ((-35.1, -3.4), (-33.5, -9.6), (-34.5, 0.4), (-18.2, -2.0)), (1, 3): ((-36.1, -0.0), (-32.8, -5.7), (-32.8, 7.5), (-18.2, 0.6)), (1, 4): ((-36.6, 2.7), (-34.6, -2.8), (-35.1, 9.1), (-19.9, 2.4)), (1, 5): ((-35.8, 5.5), (-31.2, -1.1), (-32.9, 12.2), (-17.2, 3.8)), (1, 6): ((-35.9, 5.4), (-28.7, 0.8), (-32.7, 17.0), (-14.8, 5.8)), (1, 7): ((-38.4, 6.9), (-29.0, 4.4), (-37.3, 25.1), (-13.5, 7.4)), (2, 0): ((-31.9, -16.0), (-29.8, -24.9), (-24.9, -3.4), (-9.6, -7.2)), (2, 1): ((-28.2, -7.4), (-29.6, -17.3), (-25.1, 1.3), (-12.9, -6.4)), (2, 2): ((-31.6, -5.5), (-28.0, -10.8), (-29.8, 2.9), (-14.5, -2.7)), (2, 3): ((-30.8, -0.7), (-27.0, -6.6), (-28.3, 6.9), (-15.7, 0.6)), (2, 4): ((-30.8, 3.4), (-28.5, -4.1), (-28.5, 9.3), (-15.6, 2.7)), (2, 5): ((-31.5, 4.5), (-28.0, -2.8), (-29.3, 12.5), (-14.0, 4.4)), (2, 6): ((-32.9, 5.6), (-27.9, -0.7), (-30.9, 17.2), (-14.0, 5.9)), (2, 7): ((-34.6, 7.0), (-25.4, 4.2), (-32.4, 25.1), (-11.0, 8.4)), (3, 0): ((-30.2, -18.5), (-25.0, -24.1), (-19.6, -1.1), (-4.7, -7.9)), (3, 1): ((-24.5, -7.8), (-24.2, -16.5), (-23.6, 2.1), (-9.9, -5.7)), (3, 2): ((-27.2, -4.0), (-24.9, -10.7), (-24.1, 5.5), (-9.8, -2.8)), (3, 3): ((-28.2, -2.1), (-25.3, -7.3), (-26.4, 6.3), (-13.0, -0.3)), (3, 4): ((-28.2, 1.5), (-24.7, -5.3), (-25.2, 9.0), (-14.7, 2.5)), (3, 5): ((-28.0, 4.0), (-23.4, -4.0), (-25.2, 11.7), (-12.2, 4.6)), (3, 6): ((-28.6, 7.1), (-22.4, -2.0), (-24.8, 17.1), (-10.4, 6.3)), (3, 7): ((-30.7, 8.0), (-22.0, 3.7), (-27.1, 24.6), (-7.8, 8.9)), (4, 0): ((-23.1, -16.8), (-19.1, -24.7), (-11.8, 1.3), (-2.5, -9.3)), (4, 1): ((-21.6, -9.3), (-17.3, -17.3), (-14.0, 4.5), (-2.2, -4.4)), (4, 2): ((-25.4, -5.8), (-22.7, -11.7), (-21.0, 5.2), (-8.9, -3.0)), (4, 3): ((-24.9, -4.4), (-21.7, -8.4), (-22.2, 6.6), (-13.3, -1.1)), (4, 4): ((-22.5, 1.0), (-17.1, -5.9), (-18.6, 9.1), (-11.8, 2.0)), (4, 5): ((-25.3, 2.3), (-19.3, -4.5), (-21.5, 11.2), (-13.1, 3.8)), (4, 6): ((-23.3, 5.8), (-19.9, -2.5), (-19.2, 16.0), (-7.2, 6.6)), (4, 7): ((-24.9, 8.6), (-17.2, 2.7), (-20.1, 24.5), (-3.4, 9.7)), (5, 0): ((-18.2, -15.8), (-14.3, -23.0), (-12.2, 0.2), (1.6, -11.5)), (5, 1): ((-16.5, -10.1), (-14.1, -13.8), (-13.3, 6.1), (0.0, -5.8)), (5, 2): ((-16.7, -7.7), (-12.8, -11.6), (-12.9, 6.0), (-3.0, -2.4)), (5, 3): ((-15.8, -5.5), (-12.9, -10.4), (-12.2, 6.7), (-5.4, -1.2)), (5, 4): ((-14.4, -1.8), (-7.6, -6.4), (-9.1, 8.9), (-3.9, 1.0)), (5, 5): ((-15.8, 4.2), (-11.1, -5.0), (-10.5, 12.6), (-2.1, 3.8)), (5, 6): ((-19.7, 5.6), (-15.7, -2.3), (-15.8, 17.2), (-4.3, 7.8)), (5, 7): ((-20.6, 7.2), (-14.3, 0.9), (-16.1, 23.7), (-3.4, 11.8)), (6, 0): ((-15.7, -16.6), (-10.4, -25.1), (-7.5, -0.8), (2.7, -14.1)), (6, 1): ((-13.0, -11.7), (-5.4, -16.9), (-7.3, 5.1), (2.8, -6.6)), (6, 2): ((-9.0, -8.3), (-3.9, -13.0), (-5.7, 6.3), (6.7, -2.8)), (6, 3): ((-10.6, -6.3), (-4.4, -8.6), (-4.6, 7.5), (-1.3, -1.5)), (6, 4): ((-10.3, -2.4), (-4.0, -7.7), (-4.2, 8.6), (0.5, -0.4)), (6, 5): ((-10.1, 4.0), (-5.4, -6.1), (-4.4, 13.1), (4.6, 2.8)), (6, 6): ((-14.3, 5.3), (-8.6, -2.3), (-8.6, 18.4), (0.9, 9.2)), (6, 7): ((-17.7, 6.1), (-10.4, 0.2), (-10.9, 23.4), (-1.5, 15.6)), (7, 0): ((-10.8, -19.4), (-5.7, -24.6), (-2.0, -1.3), (4.2, -17.9)), (7, 1): ((-9.8, -13.7), (-2.1, -18.0), (-1.9, 4.1), (4.0, -10.1)), (7, 2): ((-5.2, -8.5), (2.1, -12.7), (1.0, 6.8), (10.6, -3.4)), (7, 3): ((-10.6, -5.8), (-4.3, -7.3), (-4.8, 8.2), (-4.7, 0.6)), (7, 4): ((-5.2, -2.0), (1.5, -9.2), (1.9, 8.9), (7.4, -0.8)), (7, 5): ((-5.4, 3.4), (1.7, -7.1), (2.4, 12.2), (10.7, 3.2)), (7, 6): ((-10.7, 4.3), (-2.0, -2.4), (-2.7, 18.4), (3.8, 10.8)), (7, 7): ((-13.3, 5.1), (-4.3, -0.6), (-4.6, 22.8), (1.8, 14.1)), (8, 0): ((-6.3, -18.6), (2.9, -24.3), (6.2, -1.2), (9.6, -14.8)), (8, 1): ((-7.1, -14.6), (2.6, -17.5), (5.2, 3.0), (7.6, -9.0)), (8, 2): ((-0.7, -11.4), (7.6, -15.5), (9.5, 4.7), (14.9, -7.5)), (8, 3): ((4.0, -3.4), (8.6, -13.1), (10.3, 9.0), (20.1, -3.6)), (8, 4): ((2.6, 1.8), (9.2, -8.9), (7.7, 12.5), (18.9, 2.9)), (8, 5): ((-3.1, 3.3), (9.1, -4.9), (5.6, 14.1), (12.6, 6.3)), (8, 6): ((-5.0, 6.0), (9.8, -1.9), (6.9, 18.8), (13.1, 11.4)), (8, 7): ((-6.6, 6.3), (5.4, 0.3), (2.8, 23.9), (11.5, 14.8)), (9, 0): ((-4.6, -18.9), (8.6, -23.0), (11.5, -1.0), (13.0, -13.8)), (9, 1): ((1.9, -17.3), (10.9, -19.1), (14.5, 1.8), (18.5, -10.9)), (9, 2): ((5.8, -12.1), (13.9, -17.9), (17.2, 3.7), (24.0, -10.6)), (9, 3): ((7.5, -4.8), (13.7, -13.2), (16.4, 7.9), (25.4, -4.8)), (9, 4): ((7.3, 4.0), (15.6, -7.6), (13.1, 13.5), (27.5, 4.5)), (9, 5): ((4.7, 7.9), (16.9, -4.4), (11.8, 16.9), (23.1, 8.7)), (9, 6): ((0.4, 8.1), (15.1, -1.7), (11.1, 18.8), (18.9, 8.6)), (9, 7): ((-4.4, 5.7), (9.9, 1.2), (6.6, 24.7), (14.0, 17.1)), (10, 0): ((3.5, -21.4), (20.1, -23.6), (20.9, -2.4), (25.9, -16.1)), (10, 1): ((6.4, -16.7), (20.6, -20.6), (22.3, 0.4), (28.2, -13.2)), (10, 2): ((7.1, -11.1), (20.0, -17.1), (23.5, 3.1), (30.2, -9.7)), (10, 3): ((8.2, -5.0), (20.8, -12.7), (22.9, 6.1), (31.3, -5.6)), (10, 4): ((7.5, 1.8), (22.2, -7.0), (20.4, 11.5), (32.7, 1.5)), (10, 5): ((6.6, 8.2), (22.2, -3.6), (17.9, 17.0), (31.1, 9.4)), (10, 6): ((5.5, 12.3), (22.1, 0.1), (17.2, 21.1), (27.8, 12.6)), (10, 7): ((1.3, 11.9), (16.7, 0.5), (13.2, 25.2), (21.7, 15.1)), (11, 0): ((1.5, -18.3), (22.5, -24.9), (24.4, -2.4), (29.7, -18.1)), (11, 1): ((4.7, -16.1), (22.4, -21.3), (25.3, -0.3), (32.2, -15.2)), (11, 2): ((4.1, -10.7), (25.2, -17.3), (26.6, 1.9), (34.5, -10.8)), (11, 3): ((5.5, -6.3), (25.1, -12.7), (26.8, 3.2), (33.5, -8.3)), (11, 4): ((3.8, -1.3), (27.0, -5.9), (25.1, 10.8), (35.0, 1.7)), (11, 5): ((4.0, 3.6), (25.5, -3.1), (24.1, 16.5), (35.0, 8.8)), (11, 6): ((5.0, 8.6), (25.1, 0.5), (21.6, 21.0), (31.9, 12.8)), (11, 7): ((1.9, 9.2), (23.7, 2.2), (21.2, 26.2), (28.9, 16.9)), (12, 0): ((-0.9, -17.3), (25.8, -25.7), (28.0, -3.0), (34.9, -18.3)), (12, 1): ((-1.1, -15.1), (28.0, -22.3), (29.0, -1.7), (36.1, -16.8)), (12, 2): ((0.9, -11.7), (29.6, -18.5), (30.0, -1.5), (36.7, -14.3)), (12, 3): ((2.1, -7.7), (29.9, -12.8), (30.4, 3.0), (37.4, -7.9)), (12, 4): ((1.1, -3.6), (29.4, -4.4), (29.7, 12.6), (37.9, 1.9)), (12, 5): ((1.7, 0.6), (29.6, 0.4), (29.7, 18.4), (37.2, 12.5)), (12, 6): ((2.7, 4.4), (28.5, 1.8), (27.1, 22.4), (35.6, 13.9)), (12, 7): ((-0.3, 3.7), (26.2, 2.1), (27.4, 26.6), (33.2, 17.0)), (13, 0): ((-2.2, -17.3), (27.9, -26.3), (31.4, -2.9), (39.9, -15.8)), (13, 1): ((-2.9, -14.2), (32.7, -22.7), (32.2, -1.9), (40.8, -17.4)), (13, 2): ((-1.3, -12.1), (33.0, -18.3), (31.6, 0.6), (40.7, -13.5)), (13, 3): ((-0.1, -8.9), (31.9, -13.1), (31.3, 4.8), (40.3, -8.2)), (13, 4): ((1.6, -3.3), (32.8, -4.6), (33.3, 12.4), (41.4, 4.6)), (13, 5): ((0.0, -1.6), (31.2, -1.1), (31.5, 17.6), (39.1, 10.3)), (13, 6): ((-0.3, -1.3), (32.6, 1.7), (34.1, 22.7), (40.3, 12.9)), (13, 7): ((-0.9, 1.2), (30.3, 3.3), (29.5, 26.7), (38.7, 16.7)), (14, 0): ((-1.6, -16.1), (32.4, -24.3), (35.2, -3.1), (43.7, -13.9)), (14, 1): ((-1.3, -13.1), (34.1, -20.3), (35.9, -2.2), (43.0, -14.7)), (14, 2): ((-0.9, -13.0), (36.6, -18.4), (34.3, -0.7), (42.7, -12.7)), (14, 3): ((0.6, -9.4), (35.7, -13.2), (34.8, 3.8), (44.2, -9.5)), (14, 4): ((1.7, -4.3), (34.7, -7.0), (37.2, 10.3), (42.2, 3.0)), (14, 5): ((0.6, -4.0), (38.1, -5.2), (41.0, 13.9), (43.1, 5.8)), (14, 6): ((0.3, -2.4), (36.4, -0.2), (38.5, 19.5), (43.0, 12.3)), (14, 7): ((-0.9, -1.3), (35.0, 4.6), (32.5, 25.7), (42.8, 14.6))}
# ATT_FORM: the same, while the reference team has the ball (147k frames).
FORM_ATT = {(0, 0): ((-45.9, -15.5), (-44.6, -22.2), (-36.8, -4.1), (-19.0, -4.6)), (0, 1): ((-45.1, -13.9), (-41.2, -10.3), (-37.8, -2.8), (-20.8, -4.1)), (0, 2): ((-42.0, -7.3), (-39.6, -7.3), (-37.5, 0.9), (-21.6, -3.0)), (0, 3): ((-43.2, -0.8), (-39.6, -7.0), (-38.9, 5.9), (-24.1, 1.4)), (0, 4): ((-46.5, 6.0), (-39.6, 1.9), (-42.1, 13.8), (-23.7, 4.2)), (0, 5): ((-44.1, 3.1), (-37.9, 1.6), (-42.0, 16.7), (-22.1, 5.4)), (0, 6): ((-44.6, 3.6), (-37.8, 4.3), (-45.1, 20.3), (-20.4, 5.4)), (0, 7): ((-43.1, 5.6), (-35.1, 4.9), (-47.9, 29.9), (-17.6, 6.4)), (1, 0): ((-39.3, -15.8), (-40.7, -26.2), (-34.8, -5.4), (-16.5, -5.3)), (1, 1): ((-40.1, -12.7), (-38.5, -19.4), (-35.1, -4.0), (-18.0, -5.3)), (1, 2): ((-41.9, -10.9), (-38.2, -13.1), (-36.2, -2.0), (-19.2, -3.9)), (1, 3): ((-41.7, 1.6), (-37.0, -3.6), (-37.1, 8.8), (-21.3, 0.9)), (1, 4): ((-44.6, 5.1), (-35.9, -2.7), (-37.4, 14.6), (-19.1, 3.6)), (1, 5): ((-42.0, 6.3), (-36.0, 1.2), (-38.6, 16.6), (-19.7, 4.6)), (1, 6): ((-38.3, 6.6), (-32.7, 3.8), (-39.9, 23.3), (-18.1, 7.7)), (1, 7): ((-41.0, 5.4), (-32.9, 5.8), (-41.6, 30.4), (-16.0, 6.6)), (2, 0): ((-36.2, -18.5), (-33.6, -26.8), (-27.8, -4.4), (-9.6, -7.1)), (2, 1): ((-36.4, -14.2), (-34.5, -23.2), (-28.9, -1.8), (-13.0, -6.2)), (2, 2): ((-37.6, -7.7), (-34.5, -14.5), (-33.8, 0.4), (-17.2, -4.0)), (2, 3): ((-40.3, 2.3), (-32.3, -5.3), (-33.8, 10.4), (-17.3, 0.5)), (2, 4): ((-37.3, 3.0), (-33.5, -2.3), (-33.7, 10.5), (-18.3, 2.5)), (2, 5): ((-37.2, 6.2), (-32.9, 0.5), (-35.4, 16.8), (-16.4, 5.0)), (2, 6): ((-35.5, 7.1), (-29.7, 1.8), (-33.8, 21.8), (-13.8, 6.5)), (2, 7): ((-37.1, 6.6), (-29.3, 3.9), (-34.2, 28.1), (-13.6, 7.2)), (3, 0): ((-30.4, -19.5), (-26.8, -25.0), (-21.3, -0.7), (-9.6, -7.6)), (3, 1): ((-33.6, -15.7), (-29.1, -21.7), (-26.4, -0.3), (-11.1, -6.6)), (3, 2): ((-35.8, -4.8), (-31.3, -10.5), (-32.5, 4.0), (-20.0, -5.4)), (3, 3): ((-34.9, -1.1), (-29.5, -6.7), (-30.9, 7.6), (-17.1, -0.2)), (3, 4): ((-33.6, 2.1), (-30.4, -2.9), (-30.9, 10.5), (-17.6, 2.8)), (3, 5): ((-31.5, 4.9), (-27.7, -2.2), (-27.8, 14.4), (-14.3, 4.9)), (3, 6): ((-31.0, 7.1), (-25.3, -0.1), (-26.9, 19.8), (-10.9, 6.9)), (3, 7): ((-32.6, 9.1), (-25.1, 3.1), (-27.3, 27.7), (-8.9, 7.7)), (4, 0): ((-24.5, -19.0), (-14.6, -27.7), (-16.7, -0.6), (-3.1, -8.9)), (4, 1): ((-29.1, -14.8), (-23.4, -21.1), (-23.2, 0.5), (-9.5, -8.0)), (4, 2): ((-32.4, -7.5), (-27.4, -12.9), (-27.6, 2.8), (-15.6, -8.5)), (4, 3): ((-31.5, -2.0), (-26.4, -7.6), (-28.1, 7.0), (-14.6, -1.1)), (4, 4): ((-30.4, 1.2), (-27.2, -3.7), (-27.6, 10.5), (-15.8, 2.7)), (4, 5): ((-28.3, 5.2), (-23.5, -2.8), (-23.0, 14.4), (-12.1, 6.1)), (4, 6): ((-28.2, 6.8), (-22.6, -0.4), (-22.7, 19.5), (-8.7, 8.5)), (4, 7): ((-28.7, 7.9), (-20.3, 2.7), (-21.6, 29.1), (-4.3, 9.0)), (5, 0): ((-20.4, -19.0), (-12.4, -27.7), (-14.4, 1.2), (-0.6, -11.1)), (5, 1): ((-21.9, -14.3), (-15.5, -20.7), (-19.3, 2.7), (-5.5, -10.8)), (5, 2): ((-25.6, -9.8), (-20.3, -14.0), (-21.5, 3.7), (-9.7, -8.3)), (5, 3): ((-27.0, -2.9), (-22.4, -7.9), (-23.8, 7.9), (-11.2, -2.0)), (5, 4): ((-27.1, -0.2), (-23.6, -4.5), (-23.8, 11.1), (-12.2, 3.3)), (5, 5): ((-25.1, 3.4), (-21.3, -3.3), (-20.6, 15.0), (-10.2, 8.3)), (5, 6): ((-24.1, 4.3), (-19.1, -2.3), (-17.0, 18.8), (-8.6, 11.5)), (5, 7): ((-23.8, 6.2), (-15.5, 0.6), (-16.6, 27.6), (-3.6, 12.9)), (6, 0): ((-16.5, -19.2), (-7.4, -27.5), (-7.1, 1.5), (3.2, -14.4)), (6, 1): ((-16.9, -15.3), (-8.6, -20.6), (-9.4, 3.0), (-0.4, -14.4)), (6, 2): ((-17.2, -10.3), (-10.3, -15.2), (-11.8, 4.5), (-1.8, -9.5)), (6, 3): ((-20.1, -4.6), (-14.2, -9.2), (-15.6, 7.9), (-5.1, -2.8)), (6, 4): ((-18.5, -1.2), (-14.4, -6.2), (-14.1, 11.5), (-4.0, 3.5)), (6, 5): ((-19.9, 1.9), (-15.9, -4.3), (-15.2, 14.5), (-5.6, 9.9)), (6, 6): ((-18.6, 4.1), (-12.7, -2.9), (-11.2, 20.4), (-3.5, 13.5)), (6, 7): ((-19.3, 6.0), (-9.5, -0.6), (-10.8, 27.6), (-0.1, 15.3)), (7, 0): ((-13.5, -19.0), (-2.1, -25.9), (-2.2, 1.0), (6.7, -18.1)), (7, 1): ((-13.2, -15.0), (-1.5, -20.7), (-1.7, 3.0), (6.0, -14.2)), (7, 2): ((-14.1, -10.0), (-3.4, -13.1), (-4.8, 5.8), (3.5, -7.0)), (7, 3): ((-13.5, -5.7), (-1.7, -8.5), (-2.7, 8.1), (2.4, -0.8)), (7, 4): ((-14.0, -4.1), (-1.9, -7.5), (-1.1, 7.9), (2.2, 1.0)), (7, 5): ((-14.2, 0.7), (-7.0, -5.2), (-5.9, 14.2), (2.1, 9.0)), (7, 6): ((-14.2, 3.6), (-6.2, -3.3), (-4.8, 19.1), (1.9, 14.3)), (7, 7): ((-15.4, 6.0), (-3.4, -1.2), (-3.2, 27.2), (4.5, 15.8)), (8, 0): ((-11.4, -17.3), (5.4, -26.9), (6.9, 0.4), (11.6, -17.4)), (8, 1): ((-11.7, -14.4), (2.5, -19.5), (3.7, 3.4), (9.1, -12.8)), (8, 2): ((-11.3, -10.6), (1.4, -14.1), (0.8, 6.1), (7.1, -7.7)), (8, 3): ((-9.0, -6.3), (3.8, -10.5), (2.5, 9.0), (10.3, -2.7)), (8, 4): ((-9.1, -3.7), (2.7, -9.2), (3.2, 9.2), (8.6, 0.6)), (8, 5): ((-11.2, -1.0), (2.6, -6.4), (3.8, 12.9), (7.8, 6.0)), (8, 6): ((-11.3, 1.8), (2.3, -3.5), (2.0, 19.0), (8.9, 14.1)), (8, 7): ((-11.6, 5.8), (3.2, -0.4), (2.7, 27.3), (9.8, 18.7)), (9, 0): ((-9.0, -17.3), (10.3, -26.9), (11.9, -0.2), (15.7, -19.3)), (9, 1): ((-8.9, -14.6), (6.1, -20.2), (7.0, 2.9), (12.9, -15.3)), (9, 2): ((-7.3, -10.8), (7.0, -15.9), (7.1, 5.9), (14.4, -9.3)), (9, 3): ((-4.3, -7.1), (11.0, -12.2), (11.0, 6.8), (17.1, -3.9)), (9, 4): ((-4.9, -2.6), (9.7, -7.5), (9.6, 11.3), (16.7, 3.4)), (9, 5): ((-6.7, -0.2), (9.5, -6.2), (9.6, 14.8), (15.8, 6.6)), (9, 6): ((-9.1, 1.1), (7.8, -3.0), (8.0, 19.9), (12.8, 13.7)), (9, 7): ((-8.0, 4.0), (11.4, -0.2), (11.0, 27.4), (16.3, 17.5)), (10, 0): ((-7.4, -17.0), (15.2, -27.1), (15.5, -0.6), (20.0, -20.3)), (10, 1): ((-5.9, -14.5), (11.5, -20.7), (11.4, 2.8), (19.3, -16.0)), (10, 2): ((-3.7, -10.9), (14.2, -16.2), (13.0, 5.2), (20.8, -8.7)), (10, 3): ((-1.9, -7.4), (17.0, -11.3), (16.6, 6.7), (23.7, -3.4)), (10, 4): ((-1.7, -3.8), (16.3, -7.5), (15.8, 11.1), (22.9, 2.5)), (10, 5): ((-3.1, -0.8), (15.2, -5.8), (14.7, 15.1), (21.9, 7.0)), (10, 6): ((-6.2, 1.0), (12.1, -2.5), (12.8, 21.0), (18.0, 15.1)), (10, 7): ((-5.9, 2.7), (15.3, 0.0), (16.1, 27.0), (19.9, 18.1)), (11, 0): ((-5.5, -17.0), (20.2, -26.9), (19.3, -0.8), (25.2, -20.5)), (11, 1): ((-4.0, -14.3), (17.9, -21.1), (17.1, 2.0), (25.0, -16.0)), (11, 2): ((-3.3, -10.8), (18.3, -15.8), (17.9, 4.2), (27.5, -9.9)), (11, 3): ((-2.1, -7.5), (21.9, -11.4), (20.6, 5.9), (27.8, -4.8)), (11, 4): ((-1.7, -4.7), (20.5, -7.4), (22.1, 10.6), (27.6, 1.0)), (11, 5): ((-2.2, -2.4), (18.6, -5.5), (20.6, 15.2), (26.5, 5.7)), (11, 6): ((-3.3, 0.8), (17.0, -1.7), (18.5, 21.2), (24.0, 15.3)), (11, 7): ((-3.4, 2.2), (19.9, 0.6), (21.6, 26.9), (24.8, 18.5)), (12, 0): ((-3.9, -16.6), (25.9, -27.0), (23.8, -1.1), (31.7, -20.8)), (12, 1): ((-3.1, -14.4), (25.3, -22.1), (23.6, 0.7), (31.8, -16.6)), (12, 2): ((-2.3, -11.2), (24.7, -16.8), (23.6, 2.4), (33.0, -11.8)), (12, 3): ((-1.5, -7.9), (28.7, -11.5), (27.6, 4.6), (34.6, -5.1)), (12, 4): ((-0.8, -4.3), (27.2, -4.9), (29.8, 11.7), (34.5, 3.7)), (12, 5): ((-0.4, -1.5), (25.7, -2.5), (27.9, 17.2), (32.4, 8.8)), (12, 6): ((-1.6, -0.2), (23.3, -0.6), (25.6, 21.9), (31.1, 15.4)), (12, 7): ((-1.4, 1.5), (24.8, 1.4), (27.7, 27.5), (30.8, 18.8)), (13, 0): ((-3.1, -16.2), (31.7, -26.8), (29.0, -1.8), (38.5, -21.7)), (13, 1): ((-2.7, -14.5), (31.6, -22.8), (28.1, -0.2), (38.4, -17.2)), (13, 2): ((-1.5, -12.7), (35.2, -18.4), (30.7, 0.7), (40.3, -12.8)), (13, 3): ((-0.6, -8.6), (34.4, -12.6), (32.6, 3.7), (39.8, -5.8)), (13, 4): ((0.1, -3.9), (32.5, -3.9), (33.6, 12.6), (39.6, 4.8)), (13, 5): ((0.1, -1.0), (32.2, -0.4), (35.6, 19.1), (40.5, 12.6)), (13, 6): ((-0.5, -0.3), (29.1, 0.5), (32.5, 22.9), (38.5, 16.1)), (13, 7): ((-0.8, 0.6), (29.5, 2.1), (32.9, 27.2), (37.5, 20.0)), (14, 0): ((-2.8, -15.4), (36.9, -25.6), (33.6, -2.5), (45.4, -22.4)), (14, 1): ((-1.9, -15.0), (37.3, -21.7), (34.3, -1.6), (46.0, -18.0)), (14, 2): ((-0.2, -13.7), (39.3, -19.4), (34.8, -0.2), (46.6, -13.4)), (14, 3): ((0.5, -6.8), (35.3, -8.2), (34.3, 8.5), (41.0, -0.2)), (14, 4): ((0.5, -5.9), (33.7, -8.4), (34.7, 8.2), (40.0, -0.9)), (14, 5): ((2.2, 0.0), (35.4, 0.7), (39.4, 18.8), (46.0, 12.5)), (14, 6): ((0.5, -0.2), (35.5, 1.7), (38.9, 22.0), (45.5, 16.5)), (14, 7): ((-0.5, 0.1), (34.1, 2.5), (39.6, 26.6), (44.1, 19.8))}


def _wrap(deg):
    while deg > 180.0:
        deg -= 360.0
    while deg < -180.0:
        deg += 360.0
    return deg


def _field(players):
    return [p for p in players if p.uniform_number > 0 and not p.is_goalie]


def _xy(v):
    """(x, y) floats from a Vector2D, or (0, 0)."""
    try:
        return float(v.x()), float(v.y())
    except (AttributeError, TypeError, ValueError):
        return 0.0, 0.0


class Phys:
    """Constants from server_params, read once."""

    def __init__(self, sp):
        g = lambda name, default: float(getattr(sp, name, default) or default)
        self.ball_decay = g("ball_decay", 0.94)
        self.ball_max = g("ball_speed_max", 3.0)
        self.decay = g("player_decay", 0.4)
        self.vmax = g("player_speed_max", 1.05)
        self.accel = g("max_dash_power", 100.0) * g("dash_power_rate", 0.006)
        self.moment = g("max_moment", 180.0)
        self.inertia = g("inertia_moment", 5.0)
        self.kick_r = g("kickable_area", 1.085)
        self.catch_r = g("catchable_area", 1.3)
        self.tackle_d = g("tackle_dist", 2.0)
        self.half = g("pitch_half_length", 52.5)
        self.width = g("pitch_half_width", 34.0)
        self.goal_half = g("goal_width", 14.02) / 2.0
        self.pen_len = g("penalty_area_length", 16.5)
        self.pen_half = g("penalty_area_half_width", 20.16)
        self.stamina_max = g("stamina_max", 8000.0)


def move_cycles(ph, px, py, vx, vy, body, tx, ty, buf, limit):
    """Cycles for a player to get within `buf` of (tx, ty): turn until the
    body points within TURN_TOL of the target, then dash at full power.
    Player motion is the server's: v' = decay * (v + a), |v| <= vmax."""
    if math.hypot(tx - px, ty - py) <= buf:
        return 0
    facing = body
    decay, accel, vmax = ph.decay, ph.accel, ph.vmax
    tol = P["TURN_TOL"]
    for n in range(1, max(1, int(limit)) + 1):
        dx, dy = tx - px, ty - py
        dist = math.hypot(dx, dy)
        if dist <= buf:
            return n - 1
        if facing is not None:
            diff = _wrap(math.degrees(math.atan2(dy, dx)) - facing)
            if abs(diff) > tol:
                step = min(abs(diff), ph.moment / (1.0 + ph.inertia * math.hypot(vx, vy)))
                facing = _wrap(facing + (step if diff > 0.0 else -step))
                px += vx
                py += vy
                vx *= decay
                vy *= decay
                continue
            ax, ay = math.cos(math.radians(facing)), math.sin(math.radians(facing))
        else:
            ax, ay = dx / dist, dy / dist
        vx += accel * ax
        vy += accel * ay
        sp = math.hypot(vx, vy)
        if sp > vmax:
            vx *= vmax / sp
            vy *= vmax / sp
        px += vx
        py += vy
        vx *= decay
        vy *= decay
    return int(limit) + 1


def ball_path(ph, bx, by, vx, vy, horizon):
    """Ball positions for t = 0..horizon if nobody touches it. Stops at the
    touchline: a ball out of play cannot be won."""
    path = [(bx, by)]
    for _ in range(horizon):
        bx += vx
        by += vy
        vx *= ph.ball_decay
        vy *= ph.ball_decay
        if abs(bx) > ph.half or abs(by) > ph.width:
            break
        path.append((bx, by))
    return path


def intercept_time(ph, px, py, vx, vy, body, path, buf):
    """First t at which the player can be within `buf` of the free ball.
    The same function is used for every player, ours and theirs."""
    vmax = ph.vmax
    for t, (bx, by) in enumerate(path):
        d = math.hypot(bx - px, by - py)
        if d <= buf:
            return t
        if (d - buf) > vmax * t + 1e-6:
            continue                       # cannot be there yet, whatever he does
        if move_cycles(ph, px, py, vx, vy, body, bx, by, buf, t) <= t:
            return t
    # The ball stops (or leaves) before he gets there: time to its last point.
    bx, by = path[-1]
    return len(path) - 1 + move_cycles(ph, px, py, vx, vy, body, bx, by, buf, 60)


class Agent1(StarterAgent):
    """Q(a) = P(a) * V(success) + (1 - P(a)) * aversion * V(fail)."""

    def __init__(self):
        super().__init__()
        self._ph = None
        self._commit = None
        self._plan = None
        self._track = None
        self._adj = 0
        self._rate = [0, 0]
        self._av = None
        self._shot = None
        self._est = None
        self._run_y = None
        self._link_hold = None

    # ------------------------------------------------------------- entry

    def on_ball(self, agent) -> None:
        try:
            self._on_ball(agent)
        except Exception as exc:
            note(agent, "on-ball-error", msg=type(exc).__name__)
            Action.clear(agent)

    def off_ball(self, agent) -> None:
        try:
            self._off_ball(agent)
        except Exception as exc:
            note(agent, "off-ball-error", msg=type(exc).__name__)
            try:
                Action.go_to_point(agent, Tools.home_position(agent))
            except Exception:
                Action.turn_to_ball(agent)

    # ------------------------------------------------------- world, once

    def _prepare(self, agent):
        wm = agent.wm
        if self._ph is None:
            self._ph = Phys(agent.server_params)
        if getattr(self, "_pcycle", None) == wm.cycle:
            return
        self._pcycle = wm.cycle
        self._gk = Tools.get_opponent_goalie(agent)
        self._opps = [o for o in wm.opponents if o.uniform_number > 0]
        self._mates = _field(wm.teammates)
        self._av = None
        self._estimate(agent)
        self._update_marks(agent)
        self._resolve_cal(agent)

    # ------------------------------------------------- offside marks

    def _line(self, agent):
        """The offside line as the referee draws it: max(0, ball x, x of
        their second-last player, keeper included)."""
        xs = sorted((o.position.x() for o in self._opps), reverse=True)
        second = xs[1] if len(xs) > 1 else 0.0
        return max(0.0, agent.wm.ball.position.x(), second)

    def _update_marks(self, agent):
        """Team-mates beyond the line when one of us touches the ball are
        marked; a marked player who then touches it is offside. Marks clear
        when an unmarked team-mate or an opponent touches it, or play stops.
        Every process sees the same world, so all agree on the marks."""
        wm = agent.wm
        ph = self._ph
        marks = getattr(self, "_marks", set())
        last = getattr(self, "_mark_cycle", None)
        if last is None or wm.cycle != last + 1:
            marks = set()
        self._mark_cycle = wm.cycle
        if not P["OFFSIDE_MARKS"]:
            self._marks = set()
            return
        ball = wm.ball.position
        ours = [wm.self] + self._mates
        if wm.kickable_opponent_existance:
            marks = set()
        else:
            kickers = [p.uniform_number for p in ours if p.position.dist(ball) < ph.kick_r]
            if kickers and any(k not in marks for k in kickers):
                line = self._line(agent)
                marks = {p.uniform_number for p in ours
                         if p.uniform_number not in kickers and p.position.x() > line}
        self._marks = marks

    def _marked(self, unum):
        return unum in getattr(self, "_marks", ())

    # ------------------------------------------------ online calibration

    def _cal_p(self, kind, zone, prior):
        """Posterior mean of P(kept) with a Beta prior worth CAL_K matches
        of the calibrated table, updated by this player's own outcomes."""
        if not P["ONLINE_CAL"]:
            return prior
        kept, n = getattr(self, "_cal", {}).get((kind, zone), (0, 0))
        return (kept + P["CAL_K"] * prior) / (n + P["CAL_K"])

    def _cal_add(self, key, ok):
        cal = getattr(self, "_cal", None)
        if cal is None:
            cal = self._cal = {}
        k, n = cal.get(key, (0, 0))
        cal[key] = (k + (1 if ok else 0), n + 1)

    def _record(self, agent, kind):
        """Queue this on-ball decision; _resolve_cal scores it later."""
        wm = agent.wm
        pends = getattr(self, "_pends", None)
        if pends is None:
            pends = self._pends = []
        pends.append((kind, self._zone(wm.ball.position.x()), wm.cycle))
        if len(pends) > 60:
            del pends[0]

    def _resolve_cal(self, agent):
        """Same outcome rule as dev/calibrate.py: a decision is lost if an
        opponent controls the ball first; kept if a team-mate does, or this
        player still has it 4 cycles later. Unresolved after CAL_HORIZON
        cycles (restarts, ball out) it is dropped."""
        pends = getattr(self, "_pends", None)
        if not pends:
            return
        wm = agent.wm
        keep = []
        for kind, zone, c in pends:
            age = wm.cycle - c
            if age < 0 or age > P["CAL_HORIZON"]:
                continue
            if age < 2:
                keep.append((kind, zone, c))
            elif wm.kickable_opponent_existance:
                self._cal_add((kind, zone), False)
            elif wm.kickable_teammate_existance or (wm.self.is_kickable and age >= 4):
                self._cal_add((kind, zone), True)
            else:
                keep.append((kind, zone, c))
        self._pends = keep

    def _estimate(self, agent):
        """Shared reach estimator: cycles for every field player, ours and
        theirs, to reach the free ball. Every process computes the same
        numbers from the same full-state world."""
        wm = agent.wm
        ph = self._ph
        bx, by = _xy(wm.ball.position)
        vx, vy = _xy(wm.ball.velocity)
        path = ball_path(ph, bx, by, vx, vy, P["EST_HORIZON"])
        me = wm.self
        squad = []
        for pl in [me] + self._mates:
            px, py = _xy(pl.position)
            pvx, pvy = _xy(pl.velocity)
            body = float(pl.body_direction)
            t = intercept_time(ph, px, py, pvx, pvy, body, path, ph.kick_r)
            squad.append((float(t), pl.uniform_number, pl.position, pl.velocity, body))
        best_opp, best_unum = 999.0, 0
        pen_x = ph.half - ph.pen_len
        for o in self._opps:
            px, py = _xy(o.position)
            pvx, pvy = _xy(o.velocity)
            buf = ph.kick_r
            if o.is_goalie and bx > pen_x and abs(by) < ph.pen_half:
                buf = ph.catch_r
            t = intercept_time(ph, px, py, pvx, pvy, float(o.body_direction), path, buf)
            if t < best_opp or (t == best_opp and o.uniform_number < best_unum):
                best_opp, best_unum = float(t), o.uniform_number
        self._est = {"cycle": wm.cycle, "squad": squad, "opp": best_opp,
                     "opp_unum": best_unum, "path": path}

    def _squad(self, agent):
        return self._est["squad"]

    # ------------------------------------------------------------- ball

    def _on_ball(self, agent) -> None:
        self._prepare(agent)
        self._observe(agent)
        self._roles(agent)
        wm = agent.wm
        ph = self._ph
        me = wm.self.uniform_number
        # Two of us on the ball: the lower number plays it.
        for tm in self._mates:
            if tm.uniform_number < me and tm.position.dist(wm.ball.position) < ph.kick_r:
                note(agent, "leave")
                Action.turn_to_ball(agent)
                return
        ball = wm.ball.position
        # A ball heading into our goal is cleared on the first touch.
        if self._shot is not None and ball.x() < -ph.half + ph.pen_len:
            self._commit = None
            note(agent, "clear", why="shot")
            Action.clear(agent)
            return
        if P["POWER_SHOTS"] and self._continue_shot(agent, self._nearest_opp(wm)):
            self._commit = None
            return
        # In their box, a touch that already beats the keeper is taken.
        if ball.x() > ph.half - ph.pen_len:
            aimed = self._one_touch_goal(agent, Vector2D(ph.half, 0.0))
            if aimed is not None:
                self._commit = None
                note(agent, "shoot", x=round(ball.x(), 1), why="box")
                Action.kick_one_step(agent, aimed)
                self._arm(wm, 8, ball.x() + 8.0)
                return
        nearest = self._nearest_opp(wm)
        found = self._search(agent, nearest)
        held = self._commit_value(agent, nearest)
        keeping = held is not None
        if keeping:
            found = held
        if not found:
            self._commit = None
            self._fallback(agent, nearest)
            return
        q, kind, payload = found[0], found[1], found[2]
        qn = round(q, 2)
        if kind == "shoot":
            self._commit = None
            self._release_shot(agent, payload, nearest, qn)
            self._arm(wm, 8, ball.x() + 8.0)
            return
        if kind == "dribble":
            self._commit = None
            note(agent, "dribble", x=round(payload.x(), 1), q=qn,
                 p=round(found[3], 2) if found[3] is not None else None)
            Action.dribble(agent, payload)
            self._last_drib = (wm.cycle, (payload - wm.ball.position).th().degree())
            self._arm(wm, 6, payload.x())
            exposed = (round(payload.x(), 2), round(payload.y(), 2)) in getattr(self, "_dribx", ())
            self._record(agent, "dribx" if exposed else "dribble")
            return
        if kind == "hold":
            self._commit = None
            note(agent, "hold", q=qn, p=round(found[3], 2) if found[3] is not None else None)
            Action.hold(agent)
            self._record(agent, "hold")
            return
        if kind == "knock":
            self._commit = None
            target, arrive = payload
            note(agent, "knock", x=round(target.x(), 1), n=arrive, q=qn,
                 p=round(found[3], 2) if found[3] is not None else None)
            Action.kick(agent, target, arrive, accept_late=2)
            self._arm(wm, arrive, target.x())
            return
        if kind == "clear":
            self._commit = None
            note(agent, "clear", q=qn)
            self._do_clear(agent)
            self._arm(wm, 12, ball.x() + 18.0)
            return
        target, arrive = payload
        thru = getattr(self, "_through_cands", {}).get(
            (round(target.x(), 2), round(target.y(), 2), arrive))
        if keeping and self._commit is not None and len(self._commit) > 3:
            thru = self._commit[4]
        self._commit = (wm.cycle + P["COMMIT_CYCLES"], target, arrive,
                        "through" if thru is not None else "pass", thru)
        if thru is not None and not keeping:
            note(agent, "through", x=round(target.x(), 1), n=arrive, p=round(thru, 2))
        note(agent, "pass-hold" if keeping else "pass",
             x=round(target.x(), 1), n=arrive, q=qn,
             p=round(found[3], 2) if found[3] is not None else None)
        if not keeping:
            self._arm(wm, arrive, target.x())
            self._record(agent, "pass")
        Action.kick(agent, target, arrive, accept_late=P["PASS_LATE"])

    def _fallback(self, agent, nearest):
        """No candidate survived: carry it if there is room, else get rid of it."""
        wm = agent.wm
        ph = self._ph
        ball = wm.ball.position
        if ball.x() > ph.half - P["ONE_TOUCH_ZONE"]:
            aimed = self._one_touch_goal(agent, Vector2D(ph.half, 0.0))
            if aimed is not None:
                note(agent, "shoot", x=round(ball.x(), 1), why="fallback")
                Action.kick_one_step(agent, aimed)
                return
        played = self._to_runner(agent, ball)
        if played is not None:
            target, arrive = played
            self._commit = (wm.cycle + P["COMMIT_CYCLES"], target, arrive)
            note(agent, "pass", x=round(target.x(), 1), n=arrive, why="fallback")
            Action.kick(agent, target, arrive, accept_late=3)
            self._arm(wm, arrive, target.x())
            return
        tired = P["STAMINA_HARD"] and float(wm.self.stamina) < P["HARD_DRIB"]
        if ball.x() > -ph.half + ph.pen_len and nearest > 2.5 and not tired:
            dest = self._carry_point(agent, ball)
            if dest is not None:
                note(agent, "dribble", x=round(dest.x(), 1), why="fallback")
                Action.dribble(agent, dest)
                return
        note(agent, "clear", why="fallback")
        self._do_clear(agent)
        self._arm(wm, 12, ball.x() + 15.0)

    def _do_clear(self, agent):
        """SAFE_CLEAR: our own wide-and-long clearance in our half (the
        framework clear can send it back to the middle); else Action.clear."""
        ball = agent.wm.ball.position
        if P["SAFE_CLEAR"] and ball.x() < 0.0:
            target = self._clear_target(agent)
            if target is not None:
                Action.kick_one_step(agent, target)
                return
        Action.clear(agent)

    def _clear_target(self, agent):
        """Upfield or toward the ball's own touchline, never inward: the
        direction whose flight the opponents reach latest (shared race)."""
        ph = self._ph
        ball = agent.wm.ball.position
        side = 1.0 if ball.y() >= 0.0 else -1.0
        best, best_s = None, -1.0e9
        for ang in P["CLEAR_ANGLES"]:
            th = math.radians(ang * side)
            ux, uy = math.cos(th), math.sin(th)
            px, py = ball.x(), ball.y()
            v = P["CLEAR_SPEED"]
            margin = 99
            for t in range(1, 21):
                px += ux * v
                py += uy * v
                v *= ph.ball_decay
                if abs(py) > ph.width + 1.0:
                    break                            # out over the touchline: safe enough
                pos = Vector2D(px, py)
                for o in self._opps:
                    cyc = self._cycles(o.position, o.velocity, pos, P["OPP_BUF"],
                                       body=o.body_direction, limit=t + 6)
                    margin = min(margin, cyc - t)
            score = min(margin, 6) + 0.05 * (px - ball.x())
            if px < -ph.half + 28.0 and abs(py) < 15.0:
                score -= 10.0                        # still in front of our goal
            if score > best_s:
                best, best_s = Vector2D(ball.x() + 45.0 * ux, ball.y() + 45.0 * uy), score
        return best

    def _carry_point(self, agent, ball):
        """The clearest of a few short carries toward goal."""
        ph = self._ph
        base = (Vector2D(ph.half, 0.0) - ball).th().degree()
        best = None
        for off in (0.0, -30.0, 30.0, -60.0, 60.0):
            dest = ball + Vector2D.polar2vector(4.0, base + off)
            if not self._in_pitch(dest, 2.0):
                continue
            room = min((self._segment_dist(ball, dest, o.position) for o in self._opps),
                       default=20.0)
            if best is None or room > best[0]:
                best = (room, dest)
        return None if best is None else best[1]

    # -------------------------------------------------------- candidates

    def _search(self, agent, nearest):
        """Every candidate on one scale. Widen the sample while the budget holds."""
        found = []

        def keep(q, kind, payload, p=None, v_ok=None, v_bad=None):
            found.append((q, kind, payload, p, v_ok, v_bad))

        self._shots(agent, keep)
        self._cutback(agent, nearest, keep)
        self._cross(agent, keep)
        self._outlet(agent, nearest, keep)
        self._job_passes(agent, nearest, keep)
        self._direct_passes(agent, nearest, keep)
        self._lead_passes(agent, nearest, keep)
        self._through_balls(agent, nearest, keep)
        self._push(agent, nearest, keep)
        if P["KNOCK"]:
            self._knock_ons(agent, nearest, keep)
        if P["DRIB_ON"] and not (P["STAMINA_HARD"] and float(agent.wm.self.stamina) < P["HARD_DRIB"]):
            self._dribbles(agent, nearest, keep)
        self._basics(agent, nearest, keep)
        room = (agent.budget.decision_remaining_ms > 45
                and agent.budget.remaining_ms > 600)
        if room and (P["RING_ALWAYS"] or max((c[0] for c in found), default=-9.0) < 0.55):
            self._ring_passes(agent, nearest, keep)
        if agent.budget.decision_remaining_ms > 40:
            order = sorted(range(len(found)), key=lambda i: -found[i][0])
            for i in order[:P["CHAIN_K"] if P["CHAIN2"] else 5]:
                found[i] = (self._chain2(agent, found[i]) if P["CHAIN2"]
                            else self._with_next(agent, found[i]))
        if not found:
            return None
        # A slow ball under pressure: only a shot this touch can deliver.
        opp_reach = self._est["opp"]
        if self._ball_vec(agent).x() < 0.15 and (nearest < 2.0 or opp_reach <= 3):
            found = [c for c in found
                     if c[1] != "shoot" or isinstance(c[2], tuple)
                     or self._one_touch_goal(agent, c[2]) is not None]
        if not found:
            return None
        if P["IMIT"] and IMIT_W:
            # Ranker fitted offline (dev/imitate.py) to the reference team's
            # choices among the same candidates; blended with our own Q.
            ball = agent.wm.ball.position
            scored = [(self._imit_score(c, ball, nearest), c) for c in found]
            best = max(scored, key=lambda t: t[0])
            return best[1]
        found.sort(key=lambda c: -c[0])
        return found[0]

    def _imit_score(self, cand, ball, nearest):
        q, kind, payload, p, v_ok, v_bad = cand
        if kind in ("pass", "knock"):
            tgt = payload[0]
        elif kind == "shoot":
            tgt = payload[0] if isinstance(payload, tuple) else payload
        elif kind == "dribble":
            tgt = payload
        else:
            tgt = ball
        space = min((o.position.dist(tgt) for o in self._opps if not o.is_goalie), default=20.0)
        goal = Vector2D(self._ph.half, 0.0)
        f = {"k_" + kind: 1.0, "q": q, "p": p or 0.0, "v_ok": v_ok or 0.0, "v_bad": v_bad or 0.0,
             "gain": max(-20.0, min(30.0, tgt.x() - ball.x())) / 10.0,
             "closer": (ball.dist(goal) - tgt.dist(goal)) / 10.0,
             "space": min(space, 10.0) / 10.0, "dist": min(ball.dist(tgt), 40.0) / 10.0,
             "tx": tgt.x() / 52.5, "ty": abs(tgt.y()) / 34.0, "near": min(nearest, 10.0) / 10.0,
             "bx": ball.x() / 52.5}
        for k in ("space", "p", "gain"):
            f[kind + "_" + k] = f[k]
        s = sum(IMIT_W.get(k, 0.0) * v for k, v in f.items())
        return P["IMIT_LAMBDA"] * s + (1.0 - P["IMIT_LAMBDA"]) * P["IMIT_QSCALE"] * q

    def _shots(self, agent, keep):
        if P["POWER_SHOTS"]:
            return self._shots2(agent, keep)
        wm = agent.wm
        ph = self._ph
        ball = wm.ball.position
        if ball.x() < ph.half - P["SHOT_ZONE"]:
            return
        post = ph.goal_half - 0.85
        gk = self._gk
        opps = _field(wm.opponents)
        for f in (1.0, -1.0, 0.55, -0.55, 0.0, 0.25, -0.25):
            if agent.budget.decision_remaining_ms < 25:
                return
            target = Vector2D(ph.half, post * f)
            if any(self._segment_dist(ball, target, tm.position) < 0.95 for tm in self._mates):
                continue
            late = self._shot_late(agent, ball, target, gk, opps)
            if late is None:
                continue
            p = self._p_shot(late, ball.dist(target), abs(ball.y()) > ph.width * 0.4)
            v_bad = self._v_lose(agent, target)
            keep(self._q(agent, p, 1.0, v_bad), "shoot", target, p, 1.0, v_bad)

    def _shots2(self, agent, keep):
        """Shots at SHOT_N points across the goal mouth, each with two kick
        types: one touch now (the speed this kick_rate allows), or a 2-3 touch
        power shot at POWER_SPEED, allowed only if no opponent can challenge
        the ball before it is struck (the keeper gets those cycles too)."""
        wm = agent.wm
        ph = self._ph
        sp = agent.server_params
        ball = wm.ball.position
        if ball.x() < ph.half - P["SHOT_ZONE"]:
            return
        if ball.dist(Vector2D(ph.half, 0.0)) > P["SHOT_RANGE"]:
            return
        gk = self._gk
        field = [o for o in self._opps if not o.is_goalie]
        rate = self._kick_rate(agent)
        vel = self._ball_vec(agent)
        # Cycles before anyone of theirs can be within tackle reach of the ball.
        chal = min((self._cycles(o.position, o.velocity, ball, ph.tackle_d - 0.4,
                                 body=o.body_direction, limit=6) for o in self._opps),
                   default=99)
        lim = ph.goal_half - P["SHOT_POST_IN"]
        n = max(2, int(P["SHOT_N"]))
        for k in range(n):
            if agent.budget.decision_remaining_ms < 25:
                return
            y = -lim + 2.0 * lim * k / (n - 1)
            aim = Vector2D(ph.half, y)
            if any(self._segment_dist(ball, aim, tm.position) < 0.95 for tm in self._mates):
                continue
            ang = (aim - ball).th().degree()
            one = Tools.calc_max_velocity(AngleDeg(ang), rate, vel, sp).r() if rate > 0.0 else 0.0
            opts = []
            if one >= P["SHOT_MIN_SPEED"]:
                opts.append((one, 0, "one"))
            delay = 1 if one >= 1.5 else 2
            if chal > delay + 1 and P["POWER_SPEED"] > one + 0.3:
                opts.append((P["POWER_SPEED"], delay, "power"))
            open_ok = (P["SHOOT_OPEN"] and ball.dist(Vector2D(ph.half, 0.0)) <= P["SO_D"]
                       and self._free_angle(ball) >= P["SO_ANGLE"])
            for speed, d, kind in opts:
                p = self._goal_p(ball, ang, speed, d, gk, field)
                if open_ok and speed >= P["SO_SPEED"] and not self._shot_blocked(
                        ball, Vector2D.polar2vector(speed, ang), ph.ball_decay, 6):
                    # Struck on target at pace from <= SO_D m with an open
                    # angle, shots scored 0.9+ in our logs (both teams).
                    p = max(p, P["SO_P"])
                if p <= 0.0:
                    continue
                v_bad = self._v_lose(agent, aim)
                keep(self._q(agent, p, 1.0, v_bad), "shoot", (aim, kind, d), p, 1.0, v_bad)

    def _free_angle(self, ball):
        """Widest clear angle (deg) to the goal mouth past opponents within
        20 m, each hiding atan(1/dist) on either side."""
        ph = self._ph
        lo = math.degrees(math.atan2(-(ph.goal_half - 0.5) - ball.y(), ph.half - ball.x()))
        hi = math.degrees(math.atan2((ph.goal_half - 0.5) - ball.y(), ph.half - ball.x()))
        lo, hi = min(lo, hi), max(lo, hi)
        obs = []
        for o in self._opps:
            d = o.position.dist(ball)
            if d > 20.0 or d < 0.3:
                continue
            obs.append(((o.position - ball).th().degree(), math.degrees(math.atan2(1.0, max(1.0, d)))))
        best = 0.0
        a = lo
        while a <= hi + 1e-6:
            clear = min((abs(_wrap(a - oa)) - hide for oa, hide in obs), default=90.0)
            best = max(best, clear)
            a += 1.0
        return 2.0 * best

    def _goal_p(self, ball, ang, speed, delay, gk, field):
        """P(goal) of a shot leaving `ball` along `ang` at `speed` after
        `delay` cycles: 0 if a field player reaches the path first; else
        a table of how many cycles the keeper is late (anywhere along the
        path inside the box, or at the goal line), shrunk with distance."""
        ph = self._ph
        decay = ph.ball_decay
        px, py = ball.x(), ball.y()
        vx = speed * math.cos(math.radians(ang))
        vy = speed * math.sin(math.radians(ang))
        pen_x = ph.half - ph.pen_len
        margin = 99.0
        y_line = None
        blocked = False
        for n in range(1, 40):
            px += vx
            py += vy
            vx *= decay
            vy *= decay
            t = n + delay
            if px >= ph.half:
                back = (px - ph.half) / max(1e-6, vx / decay)
                y_line = py - (vy / decay) * back
                if abs(y_line) > ph.goal_half - 0.15:
                    return 0.0
                if gk is not None:
                    need = self._cycles(gk.position, gk.velocity, Vector2D(ph.half - 0.3, y_line),
                                        ph.catch_r, body=gk.body_direction, limit=t + 6)
                    margin = min(margin, need - t)
                break
            if abs(py) > ph.width or math.hypot(vx, vy) < 0.3:
                return 0.0
            pt = Vector2D(px, py)
            if n >= 2 and not blocked and self._someone_there(field, pt, t, 0.9):
                blocked = True
            if gk is not None and px > pen_x and abs(py) < ph.pen_half:
                need = self._cycles(gk.position, gk.velocity, pt, ph.catch_r,
                                    body=gk.body_direction, limit=t + 2)
                margin = min(margin, need - t)
        self._last_margin = margin
        if y_line is None:
            return 0.0
        if margin < 0:
            return P["P_GOAL_SAVED"]
        tab = P["P_GOAL_TABLE"]
        p = tab[min(int(margin), len(tab) - 1)]
        if blocked:
            p *= P["SHOT_BLOCKED_P"]
        dist = ball.dist(Vector2D(ph.half, y_line))
        if dist > P["SHOT_FAR"]:
            p *= max(0.2, 1.0 - P["SHOT_FAR_SLOPE"] * (dist - P["SHOT_FAR"]))
        return p

    def _shot_late(self, agent, ball, target, gk, opps):
        """Cycles the keeper is still short at the goal line. None if saved or blocked."""
        ph = self._ph
        sp = agent.server_params
        dist = ball.dist(target)
        if dist < 1.0 or dist > P["SHOT_RANGE"]:
            return None
        ang = (target - ball).th().degree()
        # One touch: the speed this kick_rate can really give the ball.
        got = Tools.calc_max_velocity(AngleDeg(ang), self._kick_rate(agent),
                                      self._ball_vec(agent), sp)
        speed = got.r()
        if speed <= 0.4:
            return None
        post = ph.goal_half - 0.35
        decay = ph.ball_decay
        pos = ball
        vel = Vector2D.polar2vector(speed, ang)
        pen_x = ph.half - ph.pen_len
        for n in range(1, 28):
            step = vel
            pos = pos + step
            vel = Vector2D(step.x() * decay, step.y() * decay)
            if pos.x() >= ph.half:
                if step.x() <= 0.05:
                    return None
                back = (pos.x() - ph.half) / step.x()
                y_line = pos.y() - step.y() * back
                if abs(y_line) > post:
                    return None
                if gk is None:
                    return 3.0
                need = self._cycles(gk.position, gk.velocity, Vector2D(ph.half - 0.4, y_line),
                                    ph.catch_r * 0.9, body=gk.body_direction, limit=n + 8)
                return (need - n) if need >= n else None
            if abs(pos.y()) > ph.width:
                return None
            if n > 2 and self._someone_there(opps, pos, n - 1, 0.8):
                return None
            if gk is not None and pos.x() > pen_x and abs(pos.y()) < ph.pen_half:
                # A keeper on the far side does not veto an early point on this
                # path; the goal-line check above still applies.
                far = (abs(gk.position.y()) > 3.5
                       and abs(gk.position.y() - pos.y()) > 5.0)
                if not far and self._cycles(gk.position, gk.velocity, pos, ph.catch_r * 1.1,
                                            body=gk.body_direction, limit=n + 2) <= n:
                    return None
        return None

    def _one_touch_goal(self, agent, target):
        """A point to kick at so that THIS touch crosses the goal line inside
        the posts, unblocked. None if no angle does."""
        rate = self._kick_rate(agent)
        if rate <= 0.0:
            return None
        ph = self._ph
        sp = agent.server_params
        ball = agent.wm.ball.position
        vel = self._ball_vec(agent)
        decay = ph.ball_decay
        post = ph.goal_half - 0.8
        aim = (target - ball).th().degree()
        best = None
        for deg in range(-80, 81, 5):
            got = Tools.calc_max_velocity(AngleDeg(aim + deg), rate, vel, sp)
            vx = got.x()
            if vx < 0.35:
                continue
            need = (ph.half - ball.x()) * (1.0 - decay) / vx
            if need >= 1.0 or need <= 0.0:
                continue
            y_line = ball.y() + got.y() * need / (1.0 - decay)
            if abs(y_line) > post:
                continue
            cycles = math.ceil(math.log(max(1e-6, 1.0 - need)) / math.log(decay))
            if cycles > 10 or self._shot_blocked(ball, got, decay, cycles):
                continue
            gk = self._gk
            if gk is not None and self._cycles(
                    gk.position, gk.velocity, Vector2D(ph.half - 0.4, y_line),
                    ph.catch_r * 0.9, body=gk.body_direction, limit=cycles + 2) <= cycles:
                continue                      # the keeper gets there first
            score = vx - 0.01 * abs(y_line)
            if best is None or score > best[0]:
                best = (score, aim + deg)
        if best is None:
            return None
        return ball + Vector2D.polar2vector(12.0, best[1])

    def _shot_blocked(self, ball, vel, decay, cycles):
        opps = [o for o in self._opps if not o.is_goalie]
        pos, step = ball, vel
        for i in range(1, min(int(cycles), 6) + 1):
            pos = pos + step
            step = Vector2D(step.x() * decay, step.y() * decay)
            if self._someone_there(opps, pos, i, 1.0):
                return True
        return False

    def _one_touch_nudge(self, agent, target):
        """The reachable touch that gets furthest toward the goal."""
        rate = self._kick_rate(agent)
        if rate <= 0.0:
            return None
        ph = self._ph
        ball = agent.wm.ball.position
        vel = self._ball_vec(agent)
        decay = ph.ball_decay
        aim = (target - ball).th().degree()
        best = None
        for deg in range(-80, 81, 5):
            got = Tools.calc_max_velocity(AngleDeg(aim + deg), rate, vel, agent.server_params)
            if got.x() < 0.25:
                continue
            y_end = ball.y() + got.y() / (1.0 - decay)
            if abs(y_end) > ph.width - 1.0:
                continue
            score = ball.x() + got.x() / (1.0 - decay) - 0.15 * abs(y_end)
            if best is None or score > best[0]:
                best = (score, aim + deg)
        if best is None:
            return None
        return ball + Vector2D.polar2vector(12.0, best[1])

    def _release_shot(self, agent, target, nearest, qn):
        """Put the shot through the posts on this touch when the kick can."""
        if isinstance(target, tuple):
            return self._release_shot2(agent, target, nearest, qn)
        ball = agent.wm.ball.position
        aimed = self._one_touch_goal(agent, target)
        if aimed is not None:
            note(agent, "shoot", x=round(ball.x(), 1), q=qn,
                 ang=round((aimed - ball).th().degree(), 0))
            Action.kick_one_step(agent, aimed)
            return
        vel = self._ball_vec(agent)
        dx, dy = target.x() - ball.x(), target.y() - ball.y()
        dist = math.hypot(dx, dy) or 1.0
        along = (vel.x() * dx + vel.y() * dy) / dist
        perp = math.sqrt(max(0.0, vel.r2() - along * along))
        if perp > 0.8:
            nudge = self._one_touch_nudge(agent, target)
            if nudge is not None:
                note(agent, "shoot", x=round(ball.x(), 1), q=qn, why="nudge")
                Action.kick_one_step(agent, nudge)
                return
        note(agent, "shoot", x=round(ball.x(), 1), q=qn, why="kick")
        if nearest < 2.0:
            Action.kick_one_step(agent, target)
        else:
            Action.kick(agent, target, 1, accept_late=1)

    def _power_arrive(self, dist):
        """arrive_in whose launch speed is just under POWER_SPEED."""
        for n in range(1, 40):
            s = self._launch(dist, n)
            if s is not None and s <= P["POWER_SPEED"]:
                return n
        return 1

    def _release_shot2(self, agent, payload, nearest, qn):
        aim, kind, delay = payload
        wm = agent.wm
        ball = wm.ball.position
        if kind == "one" or nearest < 1.0:
            note(agent, "shoot", x=round(ball.x(), 1), y=round(aim.y(), 1), q=qn, kind="one")
            Action.kick_one_step(agent, aim)
            self._shot_commit = None
            return
        n = self._power_arrive(ball.dist(aim))
        note(agent, "shoot", x=round(ball.x(), 1), y=round(aim.y(), 1), q=qn, kind="power", n=n)
        self._shot_commit = (wm.cycle + delay + 1, aim, n)
        Action.kick(agent, aim, n, accept_late=1)

    def _continue_shot(self, agent, nearest):
        """A power shot already being prepared is finished, not re-decided."""
        sc = getattr(self, "_shot_commit", None)
        wm = agent.wm
        if sc is None or wm.cycle > sc[0]:
            self._shot_commit = None
            return False
        until, aim, n = sc
        if nearest < 1.0:
            note(agent, "shoot-now", x=round(wm.ball.position.x(), 1))
            Action.kick_one_step(agent, aim)
            self._shot_commit = None
            return True
        note(agent, "shoot-hold", x=round(wm.ball.position.x(), 1))
        Action.kick(agent, aim, n, accept_late=1)
        return True

    def _direct_passes(self, agent, nearest, keep):
        for tm in self._mates:
            if agent.budget.decision_remaining_ms < 25:
                return
            self._score_pass(agent, tm, tm.position, nearest, keep, lead=False)

    def _lead_passes(self, agent, nearest, keep):
        goal = Vector2D(self._ph.half, 0.0)
        for tm in self._mates:
            if agent.budget.decision_remaining_ms < 30:
                return
            base = (goal - tm.position).th().degree()
            leads = ((6.0, 0.0), (10.0, 0.0), (8.0, 18.0), (8.0, -18.0),
                     (14.0, 0.0), (11.0, 30.0), (11.0, -30.0), (4.0, 0.0))
            if P["THROUGH"] and tm.position.x() > agent.wm.ball.position.x() + 3.0:
                leads = leads[:int(P["LEAD_N"])] + ((14.0, 0.0), (18.0, 0.0), (16.0, 20.0),
                                                    (16.0, -20.0))
            else:
                leads = leads[:int(P["LEAD_N"])]
            for dist, off in leads:
                point = tm.position + Vector2D.polar2vector(dist, base + off)
                self._score_pass(agent, tm, point, nearest, keep, lead=True)

    def _through_balls(self, agent, nearest, keep):
        """Balls into the space behind their last outfield line. For each
        onside, unmarked runner near the line: a few directions x speeds;
        simulate the whole ball path, take the first cycle the runner can
        reach it vs the first cycle any opponent can (keeper with his catch
        radius in the box). Kept only if the runner wins it behind the line."""
        self._through_cands = {}
        if not P["BEHIND"]:
            return
        wm = agent.wm
        ph = self._ph
        ball = wm.ball.position
        line = self._line(agent)
        if line > ph.half - 10.0 or agent.budget.decision_remaining_ms < 40:
            return
        bx, by = _xy(ball)
        pen_x = ph.half - ph.pen_len
        runners = [tm for tm in self._mates
                   if not self._marked(tm.uniform_number)
                   and ball.x() - 3.0 <= tm.position.x() <= line - 0.3]
        for tm in runners:
            rx0, ry0 = _xy(tm.position)
            rvx, rvy = _xy(tm.velocity)
            rbody = float(tm.body_direction)
            for ahead, dy in itertools.product(P["BEHIND_AHEADS"], P["BEHIND_DY"]):
                if agent.budget.decision_remaining_ms < 30:
                    return
                aim = Vector2D(min(line + ahead, ph.half - 6.0),
                               max(-16.0, min(16.0, ry0 + dy)))
                ang = (aim - ball).th().degree()
                if abs(_wrap(ang)) > 75.0:
                    continue
                for speed in P["BEHIND_SPEEDS"]:
                    vx = speed * math.cos(math.radians(ang))
                    vy = speed * math.sin(math.radians(ang))
                    path = ball_path(ph, bx, by, vx, vy, 40)
                    if len(path) < 4:
                        continue
                    tr = intercept_time(ph, rx0, ry0, rvx, rvy, rbody, path, ph.kick_r)
                    if tr < 2 or tr >= len(path):
                        continue
                    px, py = path[tr]
                    if px < line + P["BEHIND_MIN_GAIN"]:
                        continue
                    to = 99.0
                    for o in self._opps:
                        ox, oy = _xy(o.position)
                        ovx, ovy = _xy(o.velocity)
                        buf = ph.kick_r
                        if o.is_goalie:
                            buf = ph.catch_r
                        to = min(to, intercept_time(ph, ox, oy, ovx, ovy,
                                                    float(o.body_direction), path[:tr + 4], buf))
                    margin = to - tr
                    if margin < P["MARGIN_HARD"]:
                        continue
                    target = Vector2D(px, py)
                    if not self._in_pitch(target, 1.0):
                        continue
                    p = self._p_margin(margin)
                    space = min((o.position.dist(target) for o in self._opps), default=P["SPACE_CAP"])
                    v_ok = self._v_have(agent, target) + min(space, P["SPACE_CAP"]) * P["W_SPACE"]
                    v_bad = self._v_lose(agent, target)
                    self._through_cands[(round(px, 2), round(py, 2), tr)] = p
                    keep(self._q(agent, p, v_ok, v_bad), "pass", (target, tr), p, v_ok, v_bad)

    def _ring_passes(self, agent, nearest, keep):
        goal = Vector2D(self._ph.half, 0.0)
        for tm in self._mates:
            if agent.budget.decision_remaining_ms < 30:
                return
            facing = (goal - tm.position).th().degree()
            for point in Tools.points_around(tm.position, P["RING_R"], int(P["RING_N"]),
                                             start_deg=facing):
                self._score_pass(agent, tm, point, nearest, keep, lead=False)

    def _outlet(self, agent, nearest, keep):
        """The ball into the path of the teammate furthest up the pitch."""
        if nearest < 1.6:
            return
        wm = agent.wm
        ball = wm.ball.position
        mates = [tm for tm in self._mates
                 if ball.x() + 2.0 < tm.position.x() < wm.offside_line_x - 0.5]
        if not mates:
            return
        tm = max(mates, key=lambda p: (p.position.x(), -p.uniform_number))
        x = min(wm.offside_line_x - 1.2, max(tm.position.x() + 1.5, ball.x() + 6.0))
        y = max(-8.0, min(8.0, tm.position.y()))
        self._score_pass(agent, tm, Vector2D(x, y), nearest, keep, lead=True)

    def _job_passes(self, agent, nearest, keep):
        """Kick to the point a runner is already going to (or part way there)."""
        plan = self._plan
        if not plan:
            return
        ball = agent.wm.ball.position
        for unum, (name, point) in plan["jobs"].items():
            if (name not in ("run", "run2", "link") and not name.startswith("att")) or agent.budget.decision_remaining_ms < 25:
                continue
            tm = next((p for p in self._mates if p.uniform_number == unum), None)
            if tm is None:
                continue
            self._score_pass(agent, tm, point, nearest, keep, lead=True)
            if name != "run":
                continue
            for frac in (0.4, 0.7):
                x = tm.position.x() + frac * (point.x() - tm.position.x())
                y = tm.position.y() + frac * (point.y() - tm.position.y())
                if x >= ball.x() + 4.0:
                    self._score_pass(agent, tm, Vector2D(x, y), nearest, keep, lead=True)

    def _cutback(self, agent, nearest, keep):
        """From the byline area, roll the ball back toward the penalty spot."""
        ph = self._ph
        ball = agent.wm.ball.position
        if abs(ball.y()) < 12.0 or ball.x() < ph.half - 22.0 or not self._mates:
            return
        spot = Vector2D(max(ph.half - 18.0, min(ball.x() - 2.0, ph.half - 14.0)), 0.0)
        tm = min(self._mates, key=lambda p: p.position.dist(spot))
        self._score_pass(agent, tm, spot, nearest, keep, lead=True)

    def _cross(self, agent, keep):
        """Off the wing onto a teammate in or near the box."""
        wm = agent.wm
        ph = self._ph
        ball = wm.ball.position
        if ball.x() < ph.half - 24.0 or abs(ball.y()) < 14.0 or not self._mates:
            return
        opps = _field(wm.opponents)
        targets = [Vector2D(ph.half - 14.0, 0.0), Vector2D(ph.half - 10.0, 0.0)]
        for tm in self._mates:
            if tm.position.x() < ph.half - 30.0 or abs(tm.position.y()) > 14.0:
                continue
            if self._marked(tm.uniform_number):
                continue
            if tm.position.x() > wm.offside_line_x - 0.4 and tm.position.x() > ball.x():
                continue
            targets.append(tm.position)
            ahead = tm.position + Vector2D(6.0, 0.0)
            if ahead.x() < wm.offside_line_x - 0.6:
                targets.append(ahead)
        for target in targets:
            if not self._in_pitch(target, 1.0) or target.x() < ball.x() - 2.0:
                continue
            dist = ball.dist(target)
            if dist < 8.0 or dist > 40.0:
                continue
            mate_d = min(tm.position.dist(target) for tm in self._mates)
            opp_d = min((o.position.dist(target) for o in opps), default=30.0)
            if mate_d > 22.0 or self._offside_risk(wm, ball, target):
                continue
            arrive = self._min_ball_cycles(dist)
            if arrive is None or self._lane_taken(ball, target):
                continue
            margin = self._race_margin(agent, ball, target, arrive)
            if margin < self._margin_floor(agent, ball) or self._keeper_pass(agent, ball, target):
                continue
            v_ok = self._v_have(agent, target) + min(opp_d - mate_d, 8.0) * 0.015
            v_bad = self._v_lose(agent, target)
            p = self._p_margin(margin)
            keep(self._q(agent, p, v_ok, v_bad), "pass", (target, arrive), p, v_ok, v_bad)

    def _knock_ons(self, agent, nearest, keep):
        """KNOCK: one touch into the space toward goal, then sprint onto it.
        Only speeds this touch can give (one kick, no wind-up). Race: the
        first cycle I can reach the ball after the kick cycle vs the first
        cycle any opponent can get within tackle reach of it."""
        wm = agent.wm
        ph = self._ph
        ball = wm.ball.position
        if (nearest < P["KNOCK_MIN_OPP"] or ball.x() < P["KNOCK_X"]
                or agent.budget.decision_remaining_ms < 40):
            return
        if P["STAMINA_HARD"] and float(wm.self.stamina) < P["HARD_FLOOR"] + 300.0:
            return                      # a tired chaser walks (no sprint onto the ball)
        rate = self._kick_rate(agent)
        if rate <= 0.0:
            return
        sp = agent.server_params
        bvel = self._ball_vec(agent)
        bx, by = _xy(ball)
        me = wm.self
        mx, my = _xy(me.position)
        mvx, mvy = _xy(me.velocity)
        # During the kick cycle I cannot dash: I drift on my velocity.
        sx, sy = mx + mvx, my + mvy
        svx, svy = mvx * ph.decay, mvy * ph.decay
        body = float(me.body_direction)
        aim_y = max(-ph.goal_half, min(ph.goal_half, by))
        aim = Vector2D(ph.half - P["KNOCK_AIM_X"], 0.0) if abs(by) > ph.goal_half else Vector2D(ph.half, aim_y)
        if aim.x() <= bx + 2.0:
            aim = Vector2D(ph.half, aim_y)
        base = (aim - ball).th().degree()
        for off in P["KNOCK_DIRS"]:
            ang = base + off
            if abs(_wrap(ang)) > P["KNOCK_MAX_ANG"]:
                continue
            try:
                most = Tools.calc_max_velocity(AngleDeg(ang), rate, bvel, sp).r()
            except Exception:
                continue
            for speed in P["KNOCK_SPEEDS"]:
                if agent.budget.decision_remaining_ms < 30:
                    return
                if speed > most * 0.95:
                    break
                vx = speed * math.cos(math.radians(ang))
                vy = speed * math.sin(math.radians(ang))
                path = ball_path(ph, bx, by, vx, vy, 40)
                if len(path) < 5:
                    continue
                tr = 1 + intercept_time(ph, sx, sy, svx, svy, body, path[1:], ph.kick_r * 0.8)
                if tr < 3 or tr >= len(path):
                    continue
                px, py = path[tr]
                gained = px - bx
                if gained < P["KNOCK_MIN_GAIN"]:
                    continue
                target = Vector2D(px, py)
                if not self._in_pitch(target, 2.0) or self._keeper_pass(agent, ball, target):
                    continue
                to = 99.0
                for o in self._opps:
                    ox, oy = _xy(o.position)
                    ovx, ovy = _xy(o.velocity)
                    buf = ph.catch_r if o.is_goalie else P["KNOCK_OPP_BUF"]
                    to = min(to, intercept_time(ph, ox, oy, ovx, ovy, float(o.body_direction),
                                                path[:tr + 3], buf))
                margin = to - tr
                if margin < P["MARGIN_HARD"]:
                    continue
                p = self._p_margin(margin)
                if (P["EVADE"] and abs(_wrap(ang - (Vector2D(ph.half, 0.0) - ball).th().degree())) < 12.0
                        and nearest >= P["EVADE_NEAR"] and ball.x() > P["EVADE_X"]):
                    p *= P["EVADE_F"]
                v_ok = (self._v_have(agent, target)
                        + max(0.0, gained) * (P["W_GAIN"] + P["KNOCK_BONUS"]))
                v_bad = self._v_lose(agent, target)
                keep(self._q(agent, p, v_ok, v_bad), "knock", (target, tr), p, v_ok, v_bad)

    def _push_run(self, agent, nearest, keep):
        """Knock-and-run: kick the ball into the space toward goal so it
        arrives when we do, scored by the same race and values as a pass."""
        if nearest < P["PUSH_RUN_MIN_OPP"]:
            return
        wm = agent.wm
        ph = self._ph
        ball = wm.ball.position
        me = wm.self
        base = (Vector2D(ph.half, 0.0) - ball).th().degree()
        for dist in P["PUSH_RUN_LENS"]:
            for da in P["PUSH_RUN_ANGS"]:
                if agent.budget.decision_remaining_ms < 25:
                    return
                target = ball + Vector2D.polar2vector(dist, base + da)
                if not self._in_pitch(target, 2.0) or target.x() < ball.x() + 4.0:
                    continue
                if self._keeper_pass(agent, ball, target):
                    continue
                mine = self._cycles(me.position, me.velocity, target, 0.6,
                                    body=me.body_direction, limit=30)
                fastest = self._min_ball_cycles(dist)
                if fastest is None:
                    continue
                arrive = max(fastest, int(math.ceil(mine)))
                if self._launch(dist, arrive) is None:
                    continue
                margin = self._race_margin(agent, ball, target, arrive)
                if margin < self._margin_floor(agent, ball):
                    continue
                v_ok = self._v_have(agent, target)
                v_bad = self._v_lose(agent, target)
                p = self._p_margin(margin)
                keep(self._q(agent, p, v_ok, v_bad), "pass", (target, arrive), p, v_ok, v_bad)

    def _push(self, agent, nearest, keep):
        """Knock the ball into space ahead of ourselves."""
        if P["PUSH_RUN"]:
            self._push_run(agent, nearest, keep)
        if nearest < P["PUSH_MIN_OPP"]:
            return
        wm = agent.wm
        ph = self._ph
        ball = wm.ball.position
        me = wm.self
        ang = (Vector2D(ph.half, 0.0) - ball).th().degree()
        for dist in P["PUSH_LENS"]:
            target = ball + Vector2D.polar2vector(dist, ang)
            if P["SELF_OFFSIDE_CAP"] and target.x() > wm.offside_line_x - 1.0 and ball.x() > 0.0:
                target = Vector2D(wm.offside_line_x - 1.2, target.y())
            if not self._in_pitch(target, 1.5) or target.x() < ball.x() + 2.0:
                continue
            if self._lane_taken(ball, target):
                continue
            arrive = self._min_ball_cycles(ball.dist(target))
            mine = self._cycles(me.position, me.velocity, target, 0.5,
                                body=me.body_direction, limit=20)
            if arrive is None or mine > arrive + 1:
                continue
            margin = self._race_margin(agent, ball, target, arrive)
            if margin < self._margin_floor(agent, ball):
                continue
            v_ok = self._v_have(agent, target)
            v_bad = self._v_lose(agent, target)
            p = self._p_margin(margin)
            keep(self._q(agent, p, v_ok, v_bad), "pass", (target, arrive), p, v_ok, v_bad)

    def _dribbles(self, agent, nearest, keep):
        """Carries toward goal (and, under pressure, away from the presser)."""
        self._dribx = set()
        if nearest < P["DRIB_MIN_OPP"] and not P["SOFT_SEARCH"]:
            return
        wm = agent.wm
        ph = self._ph
        ball = wm.ball.position
        if ball.x() < -ph.half + ph.pen_len:
            return                     # a dribble in our box is a back-pass risk
        base = (Vector2D(ph.half, 0.0) - ball).th().degree()
        inward = 0.0
        if ball.y() > 4.0:
            inward = -P["DRIB_INWARD"]
        elif ball.y() < -4.0:
            inward = P["DRIB_INWARD"]
        lens = list(P["DRIB_LENS"])
        if nearest > P["DRIB_LONG_SPACE"]:
            lens.append(P["DRIB_LONG"])
            lens.extend(P["DRIVE_LENS"])
        offsets = [0.0, inward, inward * 0.5] if inward else [0.0, 25.0, -25.0]
        if P["EVADE"]:
            offsets += [o for o in (15.0, -15.0, 25.0, -25.0) if o not in offsets]
        if P["ESCAPE"] and self._opps:
            opp = min(self._opps, key=lambda o: o.position.dist(ball))
            away = (ball - opp.position).th().degree()
            for d in (0.0, 35.0, -35.0):
                offsets.append(_wrap(away + d - base))
        for length in lens:
            for extra in offsets:
                if agent.budget.decision_remaining_ms < 20:
                    return
                target = ball + Vector2D.polar2vector(length, base + extra)
                if not self._in_pitch(target, 2.0):
                    continue
                if (P["SELF_OFFSIDE_CAP"] and target.x() > wm.offside_line_x - 0.8
                        and ball.x() > 0.0):
                    target = Vector2D(min(target.x(), wm.offside_line_x - 1.0), target.y())
                lane = min((self._segment_dist(ball, target, o.position) for o in self._opps),
                           default=25.0)
                end = min((o.position.dist(target) for o in self._opps), default=25.0)
                room = min(lane, end)
                gained = target.x() - ball.x()
                zb = self._zone(ball.x())
                base_p = (self._cal_p("dribble", zb, P["P_DRIB_ZONE"][zb]) if P["CALIBRATED"]
                          else P["P_DRIB_BASE"])
                if room < P["DRIB_CLEAR"]:
                    if not P["SOFT_SEARCH"]:
                        continue
                    p = P["P_DRIB_TIGHT"] + (base_p - P["P_DRIB_TIGHT"]) * max(
                        0.0, room) / P["DRIB_CLEAR"]
                elif P["CALIBRATED"]:
                    p = base_p
                else:
                    # Calibrated on 650 dribbles vs full: kept 0.80-1.00 once the
                    # lane is clear, so P is high and rises slowly with room.
                    p = min(P["P_DRIB_MAX"], P["P_DRIB_BASE"]
                            + P["P_DRIB_SLOPE"] * (room - P["DRIB_CLEAR"]))
                if gained < 0.8 and not (P["SOFT_SEARCH"] and nearest < P["PRESSED"]):
                    continue
                if (P["EVADE"] and abs(extra) < 12.0 and nearest >= P["EVADE_NEAR"]
                        and ball.x() > P["EVADE_X"]):
                    # Straight at goal is where a ball-side blocker stands
                    # (kept 0.72 vs 0.85 at 15-60 deg with nobody within 5 m).
                    p *= P["EVADE_F"]
                if (P["DRIB_TACKLE_SAFE"] and ball.x() > P["DTS_X"]
                        and self._drib_exposed(ball, target, length)):
                    if P["DTS_LEARN"]:
                        # Exposed dribbles keep their own online posterior
                        # (prior: the zone table x DRIB_EXPOSED_F), so a team
                        # that does not tackle soon lifts the penalty.
                        prior = P["P_DRIB_ZONE"][zb] * P["DRIB_EXPOSED_F"]
                        px = self._cal_p("dribx", zb, prior)
                        p = min(0.97, p * px / max(0.05, base_p))
                        self._dribx.add((round(target.x(), 2), round(target.y(), 2)))
                    else:
                        p *= P["DRIB_EXPOSED_F"]
                v_ok = self._v_have(agent, target) + max(0.0, gained) * P["W_GAIN"]
                v_bad = self._v_lose(agent, target)
                q = self._q(agent, p, v_ok, v_bad)
                last = getattr(self, "_last_drib", None)
                if (P["DRIB_COMMIT"] > 0.0 and last is not None and wm.cycle - last[0] <= 2
                        and abs(_wrap((target - ball).th().degree() - last[1])) < 20.0):
                    q += P["DRIB_COMMIT"]       # keep running the same way: turning costs cycles
                keep(q, "dribble", target, p, v_ok, v_bad)

    def _drib_exposed(self, ball, target, length):
        """Can any opponent get within tackling range of the dribbled ball
        (which runs ~DRIB_LEAD ahead of us at DRIB_SPEED) before we pass it?"""
        v = target - ball
        d = max(0.1, v.r())
        ux, uy = v.x() / d, v.y() / d
        steps = max(1, int(length / P["DRIB_SPEED"]))
        for t in range(1, steps + 1, 2):
            s = min(length, P["DRIB_SPEED"] * t + P["DRIB_LEAD"])
            pt = Vector2D(ball.x() + ux * s, ball.y() + uy * s)
            for o in self._opps:
                if o.is_goalie:
                    continue
                if self._cycles(o.position, o.velocity, pt, P["DRIB_TACKLE_R"],
                                body=o.body_direction, limit=t + 3) <= t:
                    return True
        return False

    def _basics(self, agent, nearest, keep):
        ph = self._ph
        ball = agent.wm.ball.position
        if P["SOFT_SEARCH"]:
            in_box = ball.x() < -ph.half + ph.pen_len and abs(ball.y()) < ph.pen_half
            # A hold in our box is a kick the keeper may then catch: back-pass.
            # In our third a hold only waits; it is allowed while nobody is close.
            hold_ok = not (in_box and P["NO_BOX_HOLD"])
            if self._zone(ball.x()) == 0 and nearest < P["HOLD_OWN_MIN_D"]:
                hold_ok = False
            if hold_ok:
                # Hold: shield one cycle; P falls as the nearest opponent closes.
                p = max(P["P_HOLD_MIN"], min(P["P_HOLD_MAX"], P["P_HOLD_PER_M"] * nearest))
                if P["CALIBRATED"]:
                    zb = self._zone(ball.x())
                    p = min(p / P["P_HOLD_MAX"], 1.0) * self._cal_p("hold", zb, P["P_HOLD_ZONE"][zb])
                v_ok = self._v_have(agent, ball) * P["HOLD_V"]
                v_bad = self._v_lose(agent, ball)
                keep(self._q(agent, p, v_ok, v_bad), "hold", None, p, v_ok, v_bad)
            # Clear: we rarely keep it (measured 0.17), but it moves the
            # turnover upfield, which is worth it only near our goal.
            if ball.x() < P["CLEAR_MAX_X"]:
                spot = Vector2D(min(ph.half - 6.0, ball.x() + P["CLEAR_LEN"]),
                                20.0 if ball.y() >= 0.0 else -20.0)
                p = P["P_CLEAR"]
                v_ok = self._v_have(agent, spot)
                v_bad = self._v_lose(agent, spot)
                keep(self._q(agent, p, v_ok, v_bad), "clear", None, p, v_ok, v_bad)
            return
        # Under pressure in our third, a clearance is a candidate like any other.
        if nearest < 1.7 and ball.x() < -ph.half / 3.0:
            spot = Vector2D(min(ph.half - 6.0, ball.x() + 20.0),
                            20.0 if ball.y() >= 0.0 else -20.0)
            p = 0.42
            v_ok = self._v_have(agent, spot)
            v_bad = self._v_lose(agent, spot)
            keep(self._q(agent, p, v_ok, v_bad), "clear", None, p, v_ok, v_bad)
        # Nobody near: holding keeps the ball while support arrives.
        if nearest > 7.0 and 0.0 < ball.x() < 18.0:
            p = 0.9 if nearest > 10.0 else 0.75
            v_ok = self._v_have(agent, ball) * 0.98
            v_bad = self._v_lose(agent, ball)
            keep(self._q(agent, p, v_ok, v_bad), "hold", None, p, v_ok, v_bad)

    def _score_pass(self, agent, tm, target, nearest, keep, lead):
        if self._marked(tm.uniform_number):
            return                              # he would be called offside
        wm = agent.wm
        ph = self._ph
        ball = wm.ball.position
        if not self._in_pitch(target, 1.4) or self._keeper_pass(agent, ball, target):
            return
        dist = ball.dist(target)
        wing = ball.x() > ph.half - 24.0 and abs(target.y()) + 8.0 < abs(ball.y())
        if dist < P["PASS_MIN"] or dist > (P["PASS_MAX_WING"] if wing else P["PASS_MAX"]):
            return
        if target.x() < -ph.half + ph.pen_len + 2.0 or target.x() < ball.x() - 12.0:
            return
        if target.x() < ball.x() - 0.5 and ball.x() > P["BACK_LINE_X"]:
            return
        progress = target.x() - ball.x()
        inside = abs(ball.y()) - abs(target.y())
        # A short pass that gains nothing is kept only when pressed or cutting inside.
        if (progress < P["PASS_MIN_GAIN"] and nearest > P["PRESSED"]
                and inside < P["CUT_INSIDE"] and ball.x() > -ph.half + ph.pen_len):
            return
        if not self._onside(tm, ball, wm.offside_line_x):
            return
        if lead and tm.position.x() > wm.offside_line_x - 0.6 and tm.position.x() > 1.0:
            return
        if not lead and target.x() > wm.offside_line_x - 0.4 and tm.position.x() > ball.x():
            return
        if self._offside_risk(wm, ball, target):
            return
        if self._lane_taken(ball, target):
            return
        mate_c = self._cycles(tm.position, tm.velocity, target, P["RECV_BUF"],
                              body=tm.body_direction, limit=28)
        arrive = self._arrive(dist, mate_c)
        if arrive is None:
            return
        margin = self._race_margin(agent, ball, target, arrive)
        if margin < self._margin_floor(agent, ball):
            return
        if (P["NO_INWARD_OWN"] and ball.x() < P["INWARD_X"] and target.x() < -20.0
                and abs(ball.y()) - abs(target.y()) > P["INWARD_DY"]
                and margin < P["INWARD_SAFE"]):
            return                              # never across the face of our goal
        space = min((o.position.dist(target) for o in self._opps), default=P["SPACE_CAP"])
        v_ok = (self._v_have(agent, target) + min(space, P["SPACE_CAP"]) * P["W_SPACE"]
                + max(0.0, progress) * P["W_GAIN"])
        v_bad = self._v_lose(agent, target)
        p = self._p_margin(margin)
        keep(self._q(agent, p, v_ok, v_bad), "pass", (target, arrive), p, v_ok, v_bad)

    # ----------------------------------------------------- race and value

    def _arrive(self, dist, mate_c):
        """Fastest kick the receiver can meet whose speed at the point he can still stop."""
        ph = self._ph
        for n in range(max(1, int(mate_c) - 1), 30):
            speed = self._launch(dist, n)
            if speed is not None and speed * (ph.ball_decay ** n) <= P["STOP_SPEED"]:
                return n
        return None

    def _race_margin(self, agent, ball, target, arrive):
        """Cycles the fastest opponent is late along the flight. Negative if he wins."""
        ph = self._ph
        speed = self._launch(ball.dist(target), arrive)
        if speed is None:
            return -99
        delay = 0
        if P["PASS_1T"] and agent.wm.self.is_kickable and ball.dist(agent.wm.ball.position) < 0.01:
            # A speed this touch cannot give needs a 2-3 touch kick: the ball
            # leaves later, and a defender already in tackle range wins it.
            rate = self._kick_rate(agent)
            ang = (target - ball).th().degree()
            try:
                most = Tools.calc_max_velocity(AngleDeg(ang), rate, self._ball_vec(agent),
                                               agent.server_params).r() if rate > 0.0 else 0.0
            except Exception:
                most = 0.0
            if speed > most * 0.95:
                if self._nearest_opp(agent.wm) < P["PASS_1T_NEAR"]:
                    return -2
                delay = P["PASS_1T_DELAY"]
        vel = Vector2D.polar2vector(speed, (target - ball).th().degree())
        decay = ph.ball_decay
        pos = ball
        pen_x = ph.half - ph.pen_len
        worst = 99
        if delay:
            for opp in self._opps:
                cyc = self._cycles(opp.position, opp.velocity, ball, ph.tackle_d - 0.3,
                                   body=opp.body_direction, limit=delay + 2)
                worst = min(worst, cyc - delay)
            if worst < 0:
                return worst
        for t in range(1, arrive + 1):
            pos = pos + vel
            vel = Vector2D(vel.x() * decay, vel.y() * decay)
            for opp in self._opps:
                buf = P["OPP_BUF"]
                if opp.is_goalie and pos.x() > pen_x and abs(pos.y()) < ph.pen_half:
                    buf = P["KEEPER_BUF"]
                cyc = self._cycles(opp.position, opp.velocity, pos, buf,
                                   body=opp.body_direction, limit=t + delay + 8)
                worst = min(worst, cyc - t - delay)
                if worst < 0:
                    return worst
        return worst

    def _commit_value(self, agent, nearest):
        """The kick already in progress, or None when it should be re-decided."""
        commit = self._commit
        wm = agent.wm
        if commit is None or wm.cycle > commit[0] or nearest < 1.4:
            return None
        target, arrive = commit[1], commit[2]
        through = len(commit) > 3 and commit[3] == "through"
        why = self._commit_problem(agent, target, arrive, through)
        if why is not None:
            self._commit = None
            note(agent, "pass-drop", x=round(target.x(), 1), why=why)
            return None
        if through:
            p = commit[4]
        else:
            margin = self._race_margin(agent, wm.ball.position, target, arrive)
            p = self._p_margin(margin)
        v_ok = self._v_have(agent, target)
        v_bad = self._v_lose(agent, target)
        bonus = P["COMMIT"]
        if target.x() > wm.ball.position.x() + 6.0:
            bonus += P["COMMIT_FWD"]
        return (self._q(agent, p, v_ok, v_bad) + bonus, "pass", (target, arrive), p, v_ok, v_bad)

    def _commit_problem(self, agent, target, arrive, through=False):
        wm = agent.wm
        ball = wm.ball.position
        if not self._in_pitch(target, 1.0):
            return "pitch"
        if self._keeper_pass(agent, ball, target):
            return "keeper"
        if through:
            return None                 # judged on the full-path race when chosen
        if self._offside_risk(wm, ball, target, wm.self.position.dist(target)):
            return "offside"
        if self._race_margin(agent, ball, target, arrive) < 0:
            return "race"
        if self._lane_taken(ball, target):
            return "lane"
        return None

    def _chain2(self, agent, cand):
        """CHAIN2: a second ply of the action sequence (the chain-action idea
        from the HELIOS/agent2d papers, our own implementation). After the
        first action the ball and its new holder are at the target; other
        players stay where they are, the race margins of the second action are
        cut by CHAIN_LAG per cycle the first action takes. The value of
        arriving there is the best of keeping it (V_have), a shot (xG) and a
        pass to a team-mate, discounted by CHAIN_GAMMA."""
        q, kind, payload, p, v_ok, v_bad = cand
        if kind not in ("pass", "dribble", "knock") or p is None or v_ok is None:
            return cand
        if agent.budget.decision_remaining_ms < 35:
            return cand
        if kind == "dribble":
            target, t1 = payload, int(max(1.0, payload.dist(agent.wm.ball.position) / P["DRIB_SPEED"]))
        else:
            target, t1 = payload[0], int(payload[1])
        me = agent.wm.self
        recv = None
        if kind == "pass":
            recv = min(self._mates, key=lambda m: m.position.dist(target), default=None)
        holder_unum = recv.uniform_number if recv is not None else me.uniform_number
        lag = int(P["CHAIN_LAG"] * t1)
        best = 0.0
        for tm in [me] + self._mates:
            if tm.uniform_number == holder_unum or tm.is_goalie or self._marked(tm.uniform_number):
                continue
            dest = tm.position
            dist = target.dist(dest)
            if dist < P["PASS_MIN"] or dist > P["PASS_MAX"] or dest.x() < target.x() - 12.0:
                continue
            if dest.x() > agent.wm.offside_line_x - 0.5 and dest.x() > target.x():
                continue
            if self._lane_taken(target, dest):
                continue
            arrive = self._arrive(dist, 1)
            if arrive is None:
                continue
            m2 = self._race_margin(agent, target, dest, arrive) - lag
            if m2 < P["MARGIN_HARD"]:
                continue
            p2 = self._p_table(m2)
            q2 = self._q(agent, p2, self._v_have(agent, dest), self._v_lose(agent, dest))
            best = max(best, q2)
        best = max(best, self._xg(target))
        v2 = max(v_ok, P["CHAIN_GAMMA"] * best)
        if v2 <= v_ok:
            return cand
        return (self._q(agent, p, v2, v_bad), kind, payload, p, v2, v_bad)

    def _with_next(self, agent, cand):
        q, kind, payload, p, v_ok, v_bad = cand
        if kind not in ("pass", "dribble", "knock") or p is None or v_ok is None:
            return cand
        target = payload[0] if kind in ("pass", "knock") else payload
        extra = self._next_value(agent, target)
        if extra <= 0.0:
            return cand
        v2 = v_ok + extra
        return (self._q(agent, p, v2, v_bad), kind, payload, p, v2, v_bad)

    def _next_value(self, agent, target):
        """What the receiver can do next, discounted. Distance checks only."""
        if agent.budget.decision_remaining_ms < 25:
            return 0.0
        nearest = min((o.position.dist(target) for o in self._opps), default=20.0)
        pressure = min(1.0, max(0.0, (6.0 - nearest) / 6.0))
        best = 0.20 if self._finish_from(agent, target) else 0.0
        wm = agent.wm
        for tm in self._mates:
            if tm.position.dist(target) < 5.0 or tm.position.x() < target.x() - 1.0:
                continue
            if not self._onside(tm, target, wm.offside_line_x):
                continue
            gap = min((o.position.dist(tm.position) for o in self._opps), default=15.0)
            gap -= tm.position.dist(target) * 0.15
            if gap < 2.0:
                continue
            best = max(best, 0.06 + min(0.10, (tm.position.x() - target.x()) / 80.0))
        return 0.45 * (1.0 - 0.65 * pressure) * best

    def _finish_from(self, agent, origin):
        """Whether a shot from `origin` beats the keeper to a post."""
        ph = self._ph
        if origin.x() < ph.half - 18.0 or abs(origin.y()) > 14.0:
            return False
        gk = self._gk
        for y in (ph.goal_half - 1.0, -(ph.goal_half - 1.0)):
            target = Vector2D(ph.half, y)
            dist = origin.dist(target)
            if dist > 22.0 or dist < 1.0:
                continue
            cycles = self._min_ball_cycles(dist)
            if cycles is None:
                continue
            if gk is None:
                return cycles <= 12
            need = self._cycles(gk.position, gk.velocity, Vector2D(ph.half - 0.4, y),
                                ph.catch_r, body=gk.body_direction, limit=cycles + 4)
            if need >= cycles:
                return True
        return False

    def _aversion(self, wm):
        if self._av is not None and self._av[0] == wm.cycle:
            return self._av[1]
        diff = wm.our_team_score - wm.their_team_score
        t = min(1.0, max(0.0, wm.cycle / 1500.0))
        a = 1.0 + P["AV_LEAD"] * diff + P["AV_LATE"] * diff * max(0.0, t - P["AV_LATE_T"])
        a = max(P["AV_MIN"], min(P["AV_MAX"], a))
        self._av = (wm.cycle, a)
        return a

    def _q(self, agent, p, v_ok, v_bad):
        p = max(0.0, min(1.0, p))
        return p * v_ok + (1.0 - p) * self._aversion(agent.wm) * v_bad

    def _vl_interp(self, table, x, k):
        """Linear in x between 15 m bin centres (-45 .. +45), row = k."""
        f = max(0.0, min(6.0, (x + 45.0) / 15.0))
        i = min(5, int(f))
        w = f - i
        return table[i][k] * (1.0 - w) + table[i + 1][k] * w

    def _v_have(self, agent, p):
        ph = self._ph
        x = max(-ph.half, min(ph.half, p.x()))
        if P["VLEARN"]:
            # Learned from 364 replays vs full (dev/vtable.py): P(we score
            # first) - P(they score first) within 12 s of our touch at x, by
            # how many of their field players are goal-side of the ball.
            k = sum(1 for o in self._opps if not o.is_goalie and o.position.x() > x)
            v = self._vl_interp(VL_HAVE, x, min(4, k)) * P["VL_SCALE"] + P["VL_OFFSET"]
            return max(v, P["XG_GAMMA"] * self._xg(p))
        if P["VALUE"] == "possession":   # "hybrid" uses the territory value here
            central = max(0.0, 1.0 - abs(p.y()) / ph.width)
            central *= max(0.0, (x - ph.half * 0.35) / (ph.half * 0.65))
            finish = P["V_FINISH"] if x > ph.half - 18.0 and self._finish_from(agent, p) else 0.0
            return (P["V_TERR"] * (x + ph.half) / (2.0 * ph.half)
                    + P["V_CENTRAL"] * central + finish)
        progress = (x + ph.half) / (2.0 * ph.half)
        central = max(0.0, 1.0 - abs(p.y()) / ph.width)
        central *= max(0.0, (x - ph.half * 0.35) / (ph.half * 0.65))
        finish = P["V_FINISH"] if x > ph.half - 18.0 and self._finish_from(agent, p) else 0.0
        if P["XG_VALUE"]:
            terr = P["V_BASE"] + P["V_PROGRESS"] * progress
            return max(min(terr, P["T_CAP"]), P["XG_GAMMA"] * self._xg(p))
        v = P["V_BASE"] + P["V_PROGRESS"] * progress + P["V_CENTRAL"] * central + finish
        # A state can never be worth more than the goal it leads to: cap it,
        # so that a good shot beats keeping the ball at the same spot.
        return min(v, P["V_HAVE_CAP"])

    def _ball_cycles(self, dist, speed):
        """Cycles for a ball kicked at `speed` to travel `dist` (inf if never)."""
        ph = self._ph
        arg = 1.0 - dist * (1.0 - ph.ball_decay) / max(1e-6, speed)
        if arg <= 0.0:
            return 99
        return math.ceil(math.log(arg) / math.log(ph.ball_decay))

    def _xg(self, p):
        """Expected goals of a power shot from p: travel time to the better
        post vs the time the keeper needs to get there, through the same
        margin table as the shot model, halved per defender on the line."""
        ph = self._ph
        if p.x() < ph.half - P["XG_RANGE"]:
            return 0.0
        gk = self._gk
        lim = ph.goal_half - P["SHOT_POST_IN"]
        best = 0.0
        for ya in (lim, -lim, 0.0):
            aim = Vector2D(ph.half, ya)
            d = p.dist(aim)
            if d > P["SHOT_RANGE"] or d < 0.5:
                continue
            n = self._ball_cycles(d, P["POWER_SPEED"])
            if gk is not None:
                gd = gk.position.dist(Vector2D(ph.half - 0.5, ya))
                need = max(0.0, gd - ph.catch_r) / P["XG_KEEPER_SPEED"] + P["XG_TURN"]
                margin = need - n
            else:
                margin = 5.0
            if margin < 0.0:
                xg = P["P_GOAL_SAVED"]
            else:
                tab = P["P_GOAL_TABLE"]
                xg = tab[min(int(margin), len(tab) - 1)]
            for o in self._opps:
                if o.is_goalie or o.position.dist(p) < 1.0:
                    continue
                if self._segment_dist(p, aim, o.position) < 1.2:
                    xg *= P["XG_BLOCK"]
            if d > P["SHOT_FAR"]:
                xg *= max(0.2, 1.0 - P["SHOT_FAR_SLOPE"] * (d - P["SHOT_FAR"]))
            best = max(best, xg)
        return best

    def _v_lose(self, agent, p):
        ph = self._ph
        x = max(-ph.half, min(ph.half, p.x()))
        if P["VLEARN"]:
            # Learned: P(they score within 12 s) after winning the ball from us
            # at x, by whether 0-1 or 2+ of our field players are goal-side.
            k = sum(1 for m in [agent.wm.self] + self._mates
                    if not m.is_goalie and m.position.x() < x)
            return -self._vl_interp(VL_LOSE, x, 0 if k <= 1 else 1) * P["VL_LOSE_SCALE"]
        if P["VALUE"] in ("possession", "hybrid"):
            third = ph.half / 3.0
            if x < -third:                    # our third: up to a goal at our line
                f = (-third - x) / (ph.half - third)
                return -(P["L_OWN_EDGE"] + (P["L_OWN_GOAL"] - P["L_OWN_EDGE"]) * f)
            if x > third:                     # their third: we are pushed up
                return -P["L_HIGH"]
            return -P["L_MID"]
        return P["V_LOSE_BASE"] + P["V_LOSE_OWN"] * max(0.0, -x) / ph.half

    def _zone(self, x):
        third = self._ph.half / 3.0
        return 0 if x < -third else (2 if x > third else 1)

    def _p_margin(self, margin):
        """P(pass kept) from the race margin: the calibrated table, scaled by
        this player's own pass record in this match (online calibration)."""
        if not P["CALIBRATED"]:
            return self._p_formula(margin)
        p = self._p_table(margin)
        if P["ONLINE_CAL"]:
            f = self._cal_p("pass", 1, P["P_PASS_PRIOR"]) / P["P_PASS_PRIOR"]
            p = max(P["P_LOST_MIN"], min(0.97, p * f))
        return p

    def _p_table(self, margin):
        m = margin - P["ADJ_MARGIN"] * max(0, self._adj)
        tab = P["P_PASS_TABLE"]
        if m < 0.0:
            return max(P["P_LOST_MIN"], tab[0] + P["P_LOST_SLOPE"] * m)
        i = int(m)
        if i >= len(tab) - 1:
            return tab[-1]
        return tab[i] + (tab[i + 1] - tab[i]) * (m - i)

    def _p_formula(self, margin):
        """The original hand-shaped curve (CALIBRATED = False)."""
        m = margin - P["ADJ_MARGIN"] * max(0, self._adj)
        if m < 0.0:
            if P["SOFT_SEARCH"]:
                return max(P["P_LOST_MIN"], P["P_LOST"] + P["P_LOST_SLOPE"] * m)
            return P["P_LOST"]
        return min(P["P_MIN"] + P["P_SPAN"],
                   P["P_MIN"] + P["P_SPAN"] * (1.0 - math.exp(-P["P_SLOPE"] * m)))

    def _p_shot(self, late, dist, wide):
        p = min(0.90, 0.22 + 0.68 * (1.0 - math.exp(-0.5 * max(0.0, late))))
        if dist > 24.0:
            p *= 0.70
        elif dist > 18.0:
            p *= 0.85
        if wide:
            p *= 0.60
        if self._adj > 0:
            p *= max(0.70, 1.0 - 0.10 * self._adj)
        return p

    def _margin_floor(self, agent, ball):
        if P["SOFT_SEARCH"]:
            return P["MARGIN_HARD"]
        a = self._aversion(agent.wm)
        if ball.x() < -12.0:
            floor = 2
        elif a < 0.85:
            floor = 0
        else:
            floor = 1
        if a > 1.25:
            floor += 1
        return floor + max(0, int(self._adj))

    def _keeper_pass(self, agent, ball, target):
        """A ball back into our box, or near our keeper, risks a back-pass free kick."""
        if target.x() > ball.x() - 0.5:
            return False
        ph = self._ph
        if target.x() < -ph.half + ph.pen_len and abs(target.y()) < ph.pen_half:
            return True
        for p in agent.wm.teammates:
            if p.uniform_number > 0 and p.is_goalie and p.position.dist(target) < 8.0:
                return True
        return False

    def _observe(self, agent):
        """Online risk: raise the margin floor when our passes keep failing."""
        track = self._track
        if track is None or not P["ADAPT"]:
            return
        wm = agent.wm
        cyc, arrive, tx, our, their = track
        if wm.cycle < cyc + arrive + 2:
            return
        self._track = None
        if wm.cycle > cyc + arrive + 12:
            return
        if wm.our_team_score > our:
            bad = False
        elif wm.their_team_score > their or wm.kickable_opponent_existance:
            bad = True
        elif wm.self.is_kickable or wm.kickable_teammate_existance:
            bad = False
        else:
            bad = wm.ball.position.x() < tx - 8.0
        self._rate[1] += 1
        if bad:
            self._rate[0] += 1
        if self._rate[1] >= 4:
            fail = self._rate[0] / float(self._rate[1])
            if fail > 0.5:
                self._adj = min(2, self._adj + 1)
            elif fail < 0.2:
                self._adj = max(-1, self._adj - 1)
            self._rate = [0, 0]

    def _arm(self, wm, arrive, target_x):
        self._track = (wm.cycle, max(1, int(arrive)), target_x,
                       wm.our_team_score, wm.their_team_score)

    # --------------------------------------------------------- off ball

    def _trap_point(self, agent, plan):
        """TRAP (after HELIOS2023's ball-trap choice): among the points of the
        free ball's path I reach before any opponent can reach the path, the
        one with the most spare cycles before an opponent gets there, slightly
        preferring upfield. None when that is the earliest point anyway."""
        if agent.wm.kickable_opponent_existance or agent.budget.decision_remaining_ms < 30:
            return None
        ph = self._ph
        path = self._est["path"]
        first_opp = int(self._est["opp"])
        me = agent.wm.self
        mx, my = _xy(me.position)
        mvx, mvy = _xy(me.velocity)
        body = float(me.body_direction)
        best = None
        t0 = None
        for t in range(1, min(len(path), first_opp)):
            px, py = path[t]
            if abs(py) > ph.width - 1.0 or abs(px) > ph.half - 1.0:
                break
            if move_cycles(ph, mx, my, mvx, mvy, body, px, py, ph.kick_r * 0.8, t) > t:
                continue
            if t0 is None:
                t0 = t
            if t - t0 > P["TRAP_MAX_WAIT"]:
                break
            spare = 99
            for o in self._opps:
                ox, oy = _xy(o.position)
                ovx, ovy = _xy(o.velocity)
                c = move_cycles(ph, ox, oy, ovx, ovy, float(o.body_direction), px, py,
                                ph.tackle_d, t + 12)
                spare = min(spare, c - t)
            score = min(spare, P["TRAP_SPARE_CAP"]) + P["TRAP_X_W"] * px - P["TRAP_T_W"] * t
            if best is None or score > best[0]:
                best = (score, t, spare, Vector2D(px, py))
        if best is None or t0 is None or best[1] == t0:
            return None
        return best[3], best[1], best[2]

    def _off_ball(self, agent) -> None:
        self._prepare(agent)
        self._observe(agent)
        plan = self._roles(agent)
        if self._tackle(agent, plan):
            return
        self._follow(agent, plan)

    def _follow(self, agent, plan):
        wm = agent.wm
        me = wm.self.uniform_number
        if plan.get("second") == me:
            note(agent, "intercept2", me=round(plan["reach"], 1), opp=plan["opp"])
            Action.intercept(agent)
            return
        if plan["intercept"] and me == plan["chaser"]:
            ratio = wm.self.stamina / self._ph.stamina_max
            tired = (ratio < P["TIRED"] and wm.ball.position.x() < -15.0
                     and plan["opp"] <= 1)
            if not tired and P["STAMINA_HARD"] and float(wm.self.stamina) < P["HARD_FLOOR"]:
                # Action.intercept always sprints: walk to the meeting point instead.
                path = self._est["path"]
                t = int(min(len(path) - 1, max(0.0, plan["reach"])))
                note(agent, "intercept-tired", me=round(plan["reach"], 1), opp=plan["opp"])
                self._go(agent, Vector2D(path[t][0], path[t][1]), urgent=True, thr=0.5)
                return
            if not tired:
                trap = self._trap_point(agent, plan) if P["TRAP"] else None
                if trap is not None:
                    note(agent, "trap", x=round(trap[0].x(), 1), t=trap[1], m=trap[2])
                    Action.go_to_point(agent, trap[0], max_dash_power=100.0, distance_threshold=0.5)
                    return
                note(agent, "intercept", me=round(plan["reach"], 1), opp=plan["opp"])
                Action.intercept(agent)
                return
        name, point = plan["jobs"].get(me, ("cover", self._defense_tasks(agent, 1)[0][1]))
        if self._marked(me) and P["MARK_RETREAT"]:
            # Marked offside: get back onside and stay off the ball.
            line = self._line(agent)
            if point.x() > line - P["ONSIDE_MARGIN"]:
                point = self._clamp(line - P["ONSIDE_MARGIN"], point.y())
            name = "onside"
        note(agent, name, x=round(point.x(), 1))
        ratio = wm.self.stamina / self._ph.stamina_max
        ball = wm.ball.position
        near_ball = wm.self.position.dist(ball) < 16.0
        urgent = ((name in ("run", "run2") and ratio > 0.25)
                  or ((name == "link" or name.startswith("att")) and plan["mode"] == "attack"
                      and ratio > 0.40 and point.x() > wm.self.position.x() + 4.0)
                  or (name == "press" and ratio > 0.40 and near_ball)
                  or (name == "cover" and ball.x() < 5.0 and ratio > 0.30)
                  or (name in ("near", "far", "screen", "safety", "rest2")
                      and ball.x() < -12.0 and ratio > 0.30))
        if (P["RECOVER"] and plan["mode"] == "defend" and ratio > 0.30
                and wm.self.position.x() > ball.x() - 2.0):
            urgent = True                     # caught upfield: get back goal-side
        if name == "press" and plan["mode"] == "defend" and ratio > 0.30:
            urgent = True
        if name.startswith(("man", "form", "cpress")) and plan["mode"] == "defend" and ratio > 0.30:
            urgent = True
        if (urgent and P["URGENT_D"] < 900.0 and plan["mode"] == "defend"
                and name.startswith("man") and point.dist(ball) > P["URGENT_D"]
                and wm.self.position.x() < ball.x() - 2.0):
            urgent = False                      # goal-side, man far from the ball: jog, stay fresh
        if name in ("cbguard", "cbscreen", "p3cover", "p3guard", "p3mark") and plan["mode"] == "defend" and ratio > 0.30:
            urgent = True
        thr = {"cover": 0.4, "far": 0.4, "near": 0.4, "safety": 1.6, "rest2": 1.6, "link": 1.4,
               "press": 0.5, "mark1": 0.7, "mark2": 0.7, "sweep": 0.8,
               "cbguard": 0.6, "cbscreen": 0.5, "p3cover": 0.6, "p3guard": 0.6, "p3mark": 0.6}.get(
                   name, 0.6 if name.startswith(("man", "form")) else 1.3)
        critical = (plan["mode"] == "defend" and ball.x() < -self._ph.half / 3.0
                    and (name == "press" or name.startswith(("man", "form"))))
        self._go(agent, point, urgent=urgent, thr=thr, critical=critical)

    def _roles(self, agent):
        """The team plan. Identical on every process: the same estimator,
        deterministic tie-breaks by uniform number, and hysteresis on the
        previous cycle's plan (which every process also computed)."""
        wm = agent.wm
        ph = self._ph
        squad = self._squad(agent)
        ball = wm.ball.position
        opp = self._est["opp"]
        have = bool(wm.kickable_teammate_existance) or bool(wm.self.is_kickable)
        if have:
            self._last_have = wm.cycle            # same on every process: shared world
        loose = not have and not wm.kickable_opponent_existance
        prev = self._plan if self._plan and self._plan["cycle"] == wm.cycle - 1 else None
        # A team-mate marked offside must not touch the ball: never the chaser.
        pool = [p for p in squad if not self._marked(p[1])] or squad
        fresh = min(pool, key=lambda p: (p[0], p[1]))
        chaser = fresh
        if prev is not None:
            old = next((p for p in pool if p[1] == prev["chaser"]), None)
            if old is not None and old[0] <= fresh[0] + P["CHASE_HYST"]:
                chaser = old
        incoming = self._incoming(agent)
        self._shot = incoming
        shot = incoming is not None and incoming[0] <= chaser[0] + 2.0
        in_box = ball.x() < -ph.half + ph.pen_len + 8.0
        contest = loose and chaser[0] <= max(P["CONTEST_MIN"], opp + P["CONTEST_M"])
        their_ball = bool(wm.kickable_opponent_existance) and not have
        loose_deep = (not have and ball.x() < 8.0
                      and not (ball.x() > -8.0 and chaser[0] + 1 < opp))
        forward = (self._ball_vec(agent).x() > 0.2 and not have
                   and not wm.kickable_opponent_existance and ball.x() > -8.0)
        if shot or (loose_deep and not forward):
            attacking = False
        elif forward:
            attacking = True
        else:
            attacking = have or chaser[0] < opp
            if prev is not None and abs(chaser[0] - opp) < 3.0 and ball.x() >= 8.0:
                attacking = prev["mode"] == "attack"
        if P["MODE_SAFE"] and attacking and ball.x() < P["MODE_SAFE_X"]:
            field_have = bool(wm.self.is_kickable) or any(
                t.position.dist(ball) < ph.kick_r for t in self._mates)
            if wm.kickable_opponent_existance or opp <= 1 or not field_have:
                attacking = False               # contested (or only our keeper): keep the marks
        if shot:
            do_intercept = chaser[0] <= 5.0
        elif their_ball and ball.x() < 5.0:
            do_intercept = P["CHASE_THEIR_BALL"]
        else:
            do_intercept = (in_box and loose) or (ball.x() >= -28.0 and contest)
        if have:
            do_intercept = False
        outlet = None
        if not attacking and ball.x() >= P["OUTLET_X"]:
            pool = [p for p in squad if p[1] != chaser[1]]
            if pool:
                outlet = max(pool, key=lambda p: (p[2].x(), -p[1]))
                if prev and prev.get("outlet") is not None:
                    old_o = next((p for p in pool if p[1] == prev["outlet"]), None)
                    if old_o is not None and old_o[2].x() >= outlet[2].x() - 3.0:
                        outlet = old_o
        skip = set()
        if do_intercept:
            skip.add(chaser[1])
        # A close race for a free ball: the second-fastest unmarked player goes too.
        second = None
        if (P["SECOND_CHASE"] and do_intercept and loose
                and abs(chaser[0] - opp) <= P["SECOND_MARGIN"]):
            rest = [p for p in pool if p[1] != chaser[1]]
            if rest:
                cand = min(rest, key=lambda p: (p[0], p[1]))
                if cand[0] <= opp + 1.0:
                    second = cand[1]
                    skip.add(second)
        jobs = {}
        if outlet is not None:
            skip.add(outlet[1])
            jobs[outlet[1]] = ("run", self._run_point(agent))
        free = [p for p in squad if p[1] not in skip] or squad
        self._chasing = do_intercept            # DEF_P3D: the chaser is the presser
        if attacking:
            jobs.update(self._attack_jobs(agent, squad, chaser[1] if do_intercept else None))
        else:
            mapping, _cost = self._assign(free, self._defense_tasks(agent, len(free)),
                                          prev["jobs"] if prev is not None else None)
            jobs.update(mapping)
        plan = {"cycle": wm.cycle, "until": wm.cycle + 3,
                "mode": "attack" if attacking else "defend",
                "chaser": chaser[1], "reach": chaser[0], "opp": opp,
                "intercept": do_intercept, "second": second,
                "outlet": None if outlet is None else outlet[1], "jobs": jobs}
        plan = self._stick(agent, prev, plan, free)
        if P["UNMARK"] and plan["mode"] == "attack":
            self._unmark_jobs(agent, plan, have)
        self._plan = plan
        return plan

    def _unmark_jobs(self, agent, plan, have):
        """UNMARK (after CYRUS's unmarking idea, our own implementation):
        each support player moves to the spot near his role point where a
        firm pass from the ball's next holder would reach him before any
        opponent, preferring the spot worth most. Computed inside the shared
        plan, so every process (the passer too) agrees on it."""
        if agent.budget.decision_remaining_ms < 60:
            return
        wm = agent.wm
        ph = self._ph
        if have:
            src = wm.ball.position
        else:
            path = self._est["path"]
            t = int(min(len(path) - 1, max(0.0, plan["reach"])))
            src = Vector2D(path[t][0], path[t][1])
        names = ("link", "run") if P["UNMARK_RUN"] else ("link",)
        squad = {p[1]: p for p in self._squad(agent)}
        taken = [p[2] for u, p in squad.items()
                 if plan["jobs"].get(u, ("", None))[0] not in names]
        prev = getattr(self, "_unmark_prev", {})
        out = {}
        for unum in sorted(plan["jobs"]):
            name, point = plan["jobs"][unum]
            if name not in names or point is None or unum not in squad or self._marked(unum):
                continue
            me = squad[unum]
            best, best_s = None, -1.0e9
            cands = [point]
            for r in P["UNMARK_R"]:
                for k in range(8):
                    cands.append(point + Vector2D.polar2vector(r, 45.0 * k))
            if unum in prev:
                cands.append(prev[unum])
            for c in cands:
                s = self._unmark_score(agent, src, c, me, taken)
                if s is None:
                    continue
                if unum in prev and c.dist(prev[unum]) < 0.5:
                    s += P["UNMARK_HYST"]
                if s > best_s:
                    best, best_s = c, s
            if best is not None:
                plan["jobs"][unum] = (name, best)
                out[unum] = best
                taken.append(best)
        self._unmark_prev = out

    def _unmark_score(self, agent, src, c, me, taken):
        ph = self._ph
        wm = agent.wm
        if not self._in_pitch(c, 2.0):
            return None
        if c.x() > wm.offside_line_x - 0.8 and c.x() > src.x() and c.x() > 0.0:
            return None
        if c.x() < -ph.half + ph.pen_len + 2.0:
            return None
        dist = src.dist(c)
        if dist < P["UNMARK_MIN_D"] or dist > P["PASS_MAX"]:
            return None
        if any(t.dist(c) < P["UNMARK_SPREAD"] for t in taken):
            return None
        if self._lane_taken(src, c):
            return None
        arrive = self._arrive(dist, 1)
        if arrive is None:
            return None
        margin = self._race_margin(agent, src, c, arrive)
        if margin < P["UNMARK_MARGIN"]:
            return None
        p = self._p_margin(margin)
        space = min((o.position.dist(c) for o in self._opps), default=P["SPACE_CAP"])
        travel = self._cycles(me[2], me[3], c, 0.8, body=me[4], limit=25)
        return (p * (self._v_have(agent, c) + min(space, P["SPACE_CAP"]) * P["W_SPACE"])
                - P["UNMARK_TRAVEL"] * travel)

    def _attack_jobs(self, agent, squad, busy):
        ball = agent.wm.ball.position
        if busy is None:
            busy = min(squad, key=lambda p: (p[2].dist(ball), p[1]))[1]
        free = [p for p in squad if p[1] != busy] or squad
        if P["ATT_FORM"] and ball.x() < P["ATT_FORM_X"]:
            jobs = self._attack_form(agent, free, ball)
            if jobs:
                return jobs
        ordered = sorted(free, key=lambda p: (p[2].x(), p[1]))
        safety_pt = self._safety_point(agent)
        jobs = {ordered[0][1]: ("safety", safety_pt)}
        if P["REST2"] and ball.x() > P["REST2_X"] and len(ordered) >= 3:
            # A second rest defender behind the first, on the other side:
            # 16 of 40 goals vs full came with none of us goal-side at the shot.
            jobs[ordered[1][1]] = ("rest2", self._rest2_point(agent))
        run_pt = self._run_point(agent)
        if ordered[-1][1] != ordered[0][1]:
            jobs[ordered[-1][1]] = ("run", run_pt)
        link = self._link_point(agent)
        if link is not None and abs(link.y() - run_pt.y()) < 8.0:
            link = self._clamp(link.x(), 12.0 if run_pt.y() <= 0.0 else -12.0)
        for p in free:
            if p[1] not in jobs:
                jobs[p[1]] = ("link", link)
        if P["ALLIN"] and ball.x() > P["ALLIN_X"] and len(ordered) >= 3:
            # All-in: the rest defender becomes a second runner on the other lane.
            jobs[ordered[0][1]] = ("run2", self._run2_point(agent))
        return jobs

    def _run2_point(self, agent):
        run_pt = self._run_point(agent)
        y = -run_pt.y() if abs(run_pt.y()) >= 5.0 else (-9.0 if agent.wm.ball.position.y() >= 0.0 else 9.0)
        return self._clamp(run_pt.x() - P["RUN2_BACK"], y)

    def _attack_form(self, agent, free, ball):
        """ATT_FORM: support players take the reference team's attacking
        spots for this ball position, except the spot nearest the ball (the
        carrier's); onside; assigned by the same permutation search."""
        wm = agent.wm
        spots = self._form_spots(ball, FORM_ATT)
        if len(spots) < 4:
            return None
        spots.sort(key=lambda q: -q.dist(ball))
        tasks = []
        line = self._line(agent)
        jobs_run = {}
        if P["ATT_FORM_RUN"] and len(free) >= 2:
            # Keep our runner on the line (balls in behind score our goals);
            # the others take the learned spots, minus the carrier's and the
            # most advanced one (the runner's).
            runner = max(free, key=lambda p: (p[2].x(), -p[1]))
            jobs_run[runner[1]] = ("run", self._run_point(agent))
            free = [p for p in free if p[1] != runner[1]]
            spots = spots[:-1]
            spots.remove(max(spots, key=lambda q: q.x()))
        for k, q in enumerate(spots[:len(free)]):
            if q.x() > line - 1.0 and q.x() > 0.0:
                q = self._clamp(line - 1.0, q.y())
            tasks.append(("att%d" % k, q, 1.0))
        mapping, _cost = self._assign(free, tasks, None)
        mapping.update(jobs_run)
        return mapping

    def _stick(self, agent, prev, plan, free):
        """Keep last cycle's role per player unless the new plan is clearly cheaper."""
        if prev is None or agent.wm.cycle > prev.get("until", 0):
            return plan
        if prev["mode"] != plan["mode"]:
            return plan
        if plan["mode"] == "attack" and prev["chaser"] != plan["chaser"]:
            return plan
        if plan["intercept"] and plan["chaser"] in prev["jobs"]:
            return plan
        if plan["mode"] == "attack":
            far_y = -6.0 if agent.wm.ball.position.y() >= 0.0 else 6.0
            points = {"run": self._run_point(agent), "safety": self._safety_point(agent),
                      "run2": self._run2_point(agent),
                      "rest2": self._rest2_point(agent),
                      "link": self._link_point(agent), "cover": self._mouth(0.0),
                      "far": self._mouth(far_y)}
        else:
            points = {name: point for name, point, _w in self._defense_tasks(agent, len(free))}
            if plan.get("outlet") is not None:
                points["run"] = self._run_point(agent)
        unums = {p[1] for p in self._squad(agent)}
        jobs = {}
        for unum, (name, _point) in prev["jobs"].items():
            if name not in points or unum not in unums or points[name] is None:
                return plan
            jobs[unum] = (name, points[name])
        if self._job_cost(agent, plan["jobs"]) + 3.0 < self._job_cost(agent, jobs):
            return plan
        plan["jobs"] = jobs
        plan["until"] = prev["until"]
        plan["outlet"] = prev.get("outlet")
        return plan

    def _job_cost(self, agent, jobs):
        squad = {p[1]: p for p in self._squad(agent)}
        cost = 0.0
        for unum, (name, point) in jobs.items():
            pl = squad.get(unum)
            if pl is None or point is None:
                return 1.0e6
            cyc = self._cycles(pl[2], pl[3], point, 0.8, body=pl[4], limit=25)
            cost += P["ROLE_WEIGHT"].get(name, 1.0) * cyc
            if name == "cover":
                cost += cyc
        return cost

    def _assign(self, players, tasks, prev_jobs=None):
        """Brute force over permutations: <= 4! = 24, so this is exact.
        Keeping last cycle's task (same name) is discounted by ASSIGN_HYST
        cycles, so a marker stays with his man unless a swap clearly pays."""
        if not tasks or not players:
            return {}, 0.0
        players = sorted(players, key=lambda p: p[1])
        best_key, best_map = None, {}
        for perm in itertools.permutations(players, min(len(tasks), len(players))):
            cost, mapping = 0.0, {}
            for pl, (name, point, weight) in zip(perm, tasks):
                cyc = self._cycles(pl[2], pl[3], point, 0.8, body=pl[4], limit=25)
                if prev_jobs and prev_jobs.get(pl[1], ("",))[0] == name:
                    cyc = max(0.0, cyc - P["ASSIGN_HYST"])
                cost += weight * cyc
                if name == "cover":
                    cost += cyc
                mapping[pl[1]] = (name, point)
            key = (round(cost, 3), tuple(pl[1] for pl in perm))
            if best_key is None or key < best_key:
                best_key, best_map = key, mapping
        return best_map, best_key[0]

    # ------------------------------------------------------ role points

    def _incoming(self, agent):
        """(cycles, y) until the free ball crosses our goal line inside the posts."""
        ph = self._ph
        px, py = _xy(agent.wm.ball.position)
        vx, vy = _xy(agent.wm.ball.velocity)
        if vx >= -0.08:
            return None
        post = ph.goal_half + 0.8
        for n in range(1, 30):
            if px + vx <= -ph.half:
                t = (-ph.half - px) / vx
                y_line = py + t * vy
                return (n - 1 + t, y_line) if abs(y_line) <= post else None
            px += vx
            py += vy
            vx *= ph.ball_decay
            vy *= ph.ball_decay
            if abs(py) > ph.width - 0.3:
                return None
        return None

    def _mouth(self, y):
        ph = self._ph
        lim = ph.goal_half - 0.6
        return Vector2D(-ph.half + 1.8, max(-lim, min(lim, y)))

    def _defense_tasks(self, agent, n):
        if n <= 0:
            return []
        ph = self._ph
        ball = agent.wm.ball.position
        goal = Vector2D(-ph.half, 0.0)
        W = P["ROLE_WEIGHT"]
        inc = self._shot
        if inc is not None:
            # A shot is coming: one on the shot line where he beats the ball,
            # one on the cutback, then press and the near post.
            cover = self._shot_meet(agent, inc)
            ang = (goal - ball).th().degree()
            raw = ball + Vector2D.polar2vector(1.5, ang)
            press = self._clamp(min(raw.x(), ball.x() - 1.5), raw.y())
            near = Vector2D(-ph.half + 1.0, 6.0 if ball.y() >= 0.0 else -6.0)
            tasks = [("cover", cover, W["cover"])]
            screen = self._cutback_mark(agent, ball, goal)
            if screen is not None:
                tasks.append(("screen", screen, W["screen"]))
            tasks.append(("press", press, W["press"]))
            tasks.append(("near", near, W["near"]))
            return tasks[:max(1, n)]
        if P["DEF_FORM"]:
            return self._defense_form(agent, n)
        if P["DEF_P3D"]:
            return self._defense_p3d(agent, n)
        if P["DEF_MAN"]:
            return self._defense_man(agent, n)
        if P["DEF2"]:
            return self._defense_tasks2(agent, n)
        # A line 8 m goal-side of the ball: cover on the ball-goal ray,
        # screen level with the ball, one wide, one pressing.
        cover_x = min(ball.x() - 8.0, agent.wm.offside_line_x - 1.0)
        span = -ph.half - ball.x()
        ray_y = ball.y() + (cover_x - ball.x()) / span * (0.0 - ball.y()) if abs(span) > 1.0 else 0.0
        cover = self._clamp(cover_x, max(-12.0, min(12.0, ray_y)))
        screen = self._clamp(cover_x, max(-12.0, min(12.0, ball.y())))
        near = self._clamp(cover_x, -12.0 if ball.y() >= 0.0 else 12.0)
        ang = (goal - ball).th().degree()
        raw = ball + Vector2D.polar2vector(2.4, ang)
        press = self._clamp(min(raw.x(), ball.x() - 1.5), raw.y())
        tasks = [("cover", cover, W["cover"]), ("screen", screen, W["screen"])]
        if ball.x() < -ph.half + ph.pen_len + 8.0:
            tasks += [("near", near, W["near"]), ("press", press, W["press"])]
        else:
            tasks += [("press", press, W["press"]), ("near", near, W["near"])]
        return tasks[:max(1, n)]

    def _form_spots(self, p, table=None):
        """FORM_DEF (or another table) interpolated bilinearly between cell centres."""
        table = FORM_DEF if table is None else table
        ph = self._ph
        cw, ch = 2.0 * ph.half / 15.0, 2.0 * ph.width / 8.0
        fx = max(0.0, min(14.0, (p.x() + ph.half) / cw - 0.5))
        fy = max(0.0, min(7.0, (p.y() + ph.width) / ch - 0.5))
        ix, iy = min(13, int(fx)), min(6, int(fy))
        wx, wy = fx - ix, fy - iy
        out = []
        for r in range(4):
            x = y = wsum = 0.0
            for dx, dy, w in ((0, 0, (1 - wx) * (1 - wy)), (1, 0, wx * (1 - wy)),
                              (0, 1, (1 - wx) * wy), (1, 1, wx * wy)):
                cellv = table.get((ix + dx, iy + dy))
                if cellv is None or w <= 0.0:
                    continue
                x += cellv[r][0] * w
                y += cellv[r][1] * w
                wsum += w
            if wsum > 0.0:
                out.append(self._clamp(x / wsum, y / wsum))
        return out

    def _defense_form(self, agent, n):
        """DEF_FORM: stand where the reference team stands for this ball
        position. FORM_PRESS: our jockey on the holder replaces the spot
        nearest him. Spots nearest the ball are dropped first when the chaser
        is busy (he is going there anyway)."""
        ph = self._ph
        goal = Vector2D(-ph.half, 0.0)
        hpos, holder = self._holder_point(agent)
        spots = self._form_spots(hpos)
        if len(spots) < 4:
            return self._defense_man(agent, n)
        spots.sort(key=lambda q: -q.dist(hpos))
        tasks = []
        if P["FORM_PRESS"]:
            spots = spots[:-1]
            v = goal - hpos
            r = max(0.1, v.r())
            d = min(P["PRESS_D"], r * 0.5)
            tasks.append(("press", self._clamp(hpos.x() + v.x() / r * d, hpos.y() + v.y() / r * d),
                          P["W_HOLDER"]))
        for k, q in enumerate(spots):
            tasks.append(("form%d" % k, q, P["W_MAN"]))
        return tasks[:max(1, n)]

    def _holder_point(self, agent):
        """Where they have the ball: the holder, or the point where their
        fastest player meets the free ball (shared estimator)."""
        ph = self._ph
        wm = agent.wm
        ball = wm.ball.position
        best = None
        for o in self._opps:
            d = o.position.dist(ball)
            if d < ph.kick_r and (best is None or d < best[0]):
                best = (d, o)
        if best is not None:
            return ball, best[1]
        path = self._est["path"]
        t = int(min(len(path) - 1, max(0.0, self._est["opp"])))
        x, y = path[t]
        return Vector2D(x, y), None

    def _defense_man(self, agent, n):
        """Goal-side man marking. Each of their field players is a task: a
        point between him (where he will be in MAN_LEAD cycles) and the
        centre of our goal. The holder's marker jockeys PRESS_D goal-side of
        the ball instead. A man too far from our goal to matter is not
        marked; that task becomes a sweeper on the ball-goal line. Tasks are
        ordered by danger (distance to our goal), so with fewer free players
        the least dangerous men are dropped first."""
        ph = self._ph
        goal = Vector2D(-ph.half, 0.0)
        hpos, holder = self._holder_point(agent)
        hold_unum = holder.uniform_number if holder is not None else None
        tasks = []
        sweeper_needed = False
        lead = P["MAN_LEAD"]
        tight = self._pred_receiver(agent, hpos, hold_unum) if P["PRED_MARK"] else None
        for o in _field(agent.wm.opponents):
            ox, oy = _xy(o.position)
            vx, vy = _xy(o.velocity)
            if o.uniform_number == hold_unum:
                aim = hpos
                if P["PRESS_LEAD"] > 0.0:
                    bvx, bvy = _xy(agent.wm.ball.velocity)
                    aim = Vector2D(hpos.x() + bvx * P["PRESS_LEAD"], hpos.y() + bvy * P["PRESS_LEAD"])
                v = goal - aim
                r = max(0.1, v.r())
                d = min(P["PRESS_D"], r * 0.5)
                pt = self._clamp(aim.x() + v.x() / r * d, aim.y() + v.y() / r * d)
                if P["BLOCK"]:
                    pt = self._block_point(agent, hpos, goal)
                tasks.append((hpos.dist(goal) - 100.0, o.uniform_number,
                              ("press", pt, P["W_HOLDER"])))
                continue
            if P["LEAD_RUN"]:
                k = lead                       # a running man keeps running
            else:
                k = (1.0 - ph.decay ** lead) / (1.0 - ph.decay)   # inertia only
            px, py = ox + vx * k, oy + vy * k
            pos = Vector2D(px, py)
            r = pos.dist(goal)
            if r > P["SWEEP_DIST"]:
                sweeper_needed = True
                continue
            d = min(P["MAN_D"], r * P["MAN_FRAC"]) if r > 1.0 else 0.0
            if P["BOX_TIGHT"] and r < P["BOX_R"] and hpos.x() < P["BOX_BALL_X"]:
                d = min(P["BOX_D"], r * P["BOX_FRAC"]) if r > 1.0 else 0.0
            if tight is not None and o.uniform_number == tight:
                d = min(P["PM_D"], r * 0.1) if r > 1.0 else 0.0
            v = goal - pos
            if P["SHOTLINE"] and r < P["SL_R"]:
                # Stand on his line to the post our keeper leaves open: a
                # first-time shot (86% of full's on-target shots score) has to
                # go through the marker.
                v = self._open_post(agent) - pos
                d = min(P["SL_D"], r * 0.25)
            pt = self._clamp(pos.x() + v.x() / max(r, 0.1) * d, pos.y() + v.y() / max(r, 0.1) * d)
            if P["LANE_W"] > 0.0:
                # Blend toward his passing lane: LANE_F of the way from him to the ball.
                lx = pos.x() + (hpos.x() - pos.x()) * P["LANE_F"]
                ly = pos.y() + (hpos.y() - pos.y()) * P["LANE_F"]
                w = P["LANE_W"]
                pt = self._clamp(pt.x() * (1.0 - w) + lx * w, pt.y() * (1.0 - w) + ly * w)
            if P["OTRAP"] and hpos.x() > P["OTRAP_BALL_X"] and pt.x() < P["OTRAP_LINE"]:
                # Trap line: with the ball outside our box nobody of ours
                # drops behind it, so a man waiting deeper is offside.
                pt = self._clamp(P["OTRAP_LINE"], pt.y())
            tasks.append((r, o.uniform_number, ("man%d" % o.uniform_number, pt, P["W_MAN"])))
        tasks.sort(key=lambda t: (t[0], t[1]))
        out = [t[2] for t in tasks]
        if (P["CPRESS"] and holder is not None and hpos.x() > P["CP_X"]
                and agent.wm.cycle - getattr(self, "_last_have", -999) <= P["CP_CYCLES"]):
            # Counter-press: just lost it upfield; a second player blocks the
            # new holder's path while the first jockeys him.
            out.insert(1, ("cpress", self._block_point(agent, hpos, goal), P["W_HOLDER"]))
        if P["DOUBLE_TEAM"] and holder is not None and hpos.x() < P["DT_X"]:
            # Second defender on the holder's line to goal, DT_D behind the
            # jockey: the dribble that beats the first runs into the second.
            v = goal - hpos
            r = max(0.1, v.r())
            d = min(P["DT_D"], r * 0.6)
            out.insert(1, ("dcover", self._clamp(hpos.x() + v.x() / r * d,
                                                 hpos.y() + v.y() / r * d), P["W_HOLDER"]))
        if holder is None:
            # Loose ball they will win: someone takes the point goal-side of it.
            v = goal - hpos
            r = max(0.1, v.r())
            d = min(P["PRESS_D"], r * 0.5)
            out.insert(0, ("press", self._clamp(hpos.x() + v.x() / r * d,
                                                hpos.y() + v.y() / r * d), P["W_HOLDER"]))
        if P["CB_SCREEN"] and hpos.x() < P["CBS_X"] and abs(hpos.y()) > P["CBS_Y"]:
            side = 1.0 if hpos.y() >= 0.0 else -1.0
            spot = Vector2D(P["CBS_SPOT_X"], side * P["CBS_SPOT_Y"])
            v = spot - hpos
            r = max(0.1, v.r())
            k = min(P["CBS_D"], r * 0.5)
            screen = self._clamp(hpos.x() + v.x() / r * k, hpos.y() + v.y() / r * k)
            out.insert(min(P["CBS_RANK"], len(out)), ("cbscreen", screen, P["W_CBS"]))
        if (P["CUTBACK_GUARD"] and hpos.x() < P["CBG_ZONE_X"]
                and abs(hpos.y()) > P["CBG_ZONE_Y"]):
            side = 1.0 if hpos.y() >= 0.0 else -1.0
            guard = self._clamp(P["CBG_X"], side * P["CBG_Y"])
            out.insert(min(P["CBG_RANK"], len(out)), ("cbguard", guard, P["W_CBG"]))
        if P["ALWAYS_SWEEP"] and not sweeper_needed:
            gx = min(P["SWEEP_X"], goal.x() + (hpos.x() - goal.x()) * 0.35)
            sw = self._clamp(gx, hpos.y() * 0.25)
            out.insert(min(P["SWEEP_RANK"], len(out)), ("sweep", sw, P["W_SWEEP"] + 0.6))
        if sweeper_needed or len(out) < n:
            depth = min(P["SWEEP_DEPTH"], hpos.dist(goal) * 0.5)
            v = goal - hpos
            r = max(0.1, v.r())
            sweep = self._clamp(hpos.x() + v.x() / r * depth, (hpos.y() + v.y() / r * depth) * 0.5)
            out.append(("sweep", sweep, P["W_SWEEP"]))
        while len(out) < n:
            k = len(out)
            out.append(("zone%d" % k, self._clamp(-ph.half + 12.0, (-1) ** k * 6.0), 0.6))
        if P["OTRAP"] and hpos.x() > P["OTRAP_BALL_X"]:
            out = [(nm, self._clamp(P["OTRAP_LINE"], pt.y()) if (pt.x() < P["OTRAP_LINE"]
                                                                and not nm.startswith("press")) else pt, w)
                   for nm, pt, w in out]
        return out[:max(1, n)]

    def _open_post(self, agent):
        ph = self._ph
        gk = next((t for t in agent.wm.teammates if t.uniform_number > 0 and t.is_goalie), None)
        gy = gk.position.y() if gk is not None else 0.0
        y = -(ph.goal_half - 1.0) if gy > 0.0 else (ph.goal_half - 1.0)
        return Vector2D(-ph.half, y)

    def _block_point(self, agent, hpos, goal):
        """BLOCK: stand in the dribbler's path. 6 cycles before full took the
        ball off our carrier (374 steals, 40 matches), the winner was ahead
        of the ball along its path in 58% of cases, a median 5.3 m away. The
        path is the ball's direction of travel blended with his line to our
        goal; the block point is BLOCK_D ahead of the ball on it."""
        bvx, bvy = _xy(agent.wm.ball.velocity)
        sp_ = math.hypot(bvx, bvy)
        gx, gy = goal.x() - hpos.x(), goal.y() - hpos.y()
        gr = max(0.1, math.hypot(gx, gy))
        ux, uy = gx / gr, gy / gr
        if sp_ > 0.2:
            w = P["BLOCK_VEL_W"]
            ux, uy = ux * (1.0 - w) + bvx / sp_ * w, uy * (1.0 - w) + bvy / sp_ * w
            n = max(1e-6, math.hypot(ux, uy))
            ux, uy = ux / n, uy / n
        d = min(P["BLOCK_D"], gr * 0.5)
        return self._clamp(hpos.x() + ux * d, hpos.y() + uy * d)

    def _pred_receiver(self, agent, hpos, hold_unum):
        """PRED_MARK: their most dangerous pass target. For each of their
        field players (not the holder): P(a firm pass from the ball beats all
        of our field players to him) x how dangerous his spot is (distance to
        our goal, centrality). Uniform number of the worst, or None."""
        ph = self._ph
        if hpos.x() > P["PM_BALL_X"]:
            return None
        goal = Vector2D(-ph.half, 0.0)
        ours = [(p[2], p[3], p[4]) for p in self._squad(agent)]
        best, best_d = None, P["PM_MIN"]
        for o in _field(agent.wm.opponents):
            if o.uniform_number == hold_unum:
                continue
            pos = o.position
            dg = pos.dist(goal)
            if dg > P["PM_RANGE"]:
                continue
            v = ((P["PM_RANGE"] - dg) / P["PM_RANGE"]) ** 1.5
            if abs(pos.y()) > 12.0:
                v *= 0.6
            dist = hpos.dist(pos)
            if dist < 3.0 or dist > 35.0:
                continue
            arrive = self._min_ball_cycles(dist)
            speed = self._launch(dist, arrive) if arrive is not None else None
            if speed is None:
                continue
            ux, uy = (pos.x() - hpos.x()) / dist, (pos.y() - hpos.y()) / dist
            bx, by, sp_ = hpos.x(), hpos.y(), speed
            margin = 99
            for t in range(1, arrive + 1):
                bx += ux * sp_
                by += uy * sp_
                sp_ *= ph.ball_decay
                pt = Vector2D(bx, by)
                for (mp, mv, mb) in ours:
                    c = self._cycles(mp, mv, pt, P["OPP_BUF"], body=mb, limit=t + 4)
                    margin = min(margin, c - t)
            tab = P["P_PASS_TABLE"]           # no per-player adjustment: every process agrees
            if margin < 0:
                pk = max(P["P_LOST_MIN"], tab[0] + P["P_LOST_SLOPE"] * margin)
            else:
                pk = tab[min(int(margin), len(tab) - 1)]
            danger = pk * v if margin > -3 else 0.0
            if danger > best_d:
                best, best_d = o.uniform_number, danger
        return best

    def _defense_p3d(self, agent, n):
        """Plan-2 prototype defence (zonal). The presser attacks where the
        ball will be in P3D_LEAD cycles, P3D_PRESS_D goal-side of it; the
        cover stands behind him on the ball-goal line; the guard holds that
        line 9-18 m from goal, or the cut-back spot while the ball is wide in
        our third; one marker goes goal-side of the most dangerous other man
        (nearest our goal)."""
        ph = self._ph
        wm = agent.wm
        goal = Vector2D(-ph.half, 0.0)
        hpos, holder = self._holder_point(agent)
        to_goal = goal - hpos
        dist = max(0.1, to_goal.r())
        ux, uy = to_goal.x() / dist, to_goal.y() / dist
        bx, by = _xy(wm.ball.position)
        bvx, bvy = _xy(wm.ball.velocity)
        lead = P["P3D_LEAD"]
        nx, ny = bx + bvx * lead, by + bvy * lead
        press = self._clamp(nx + ux * P["P3D_PRESS_D"], ny + uy * P["P3D_PRESS_D"])
        dc = min(5.0, dist * 0.3)
        cover = self._clamp(hpos.x() + ux * dc, hpos.y() + uy * dc)
        if hpos.x() < P["CBG_ZONE_X"] + 3.0 and abs(hpos.y()) > P["CBG_ZONE_Y"]:
            side = 1.0 if hpos.y() >= 0.0 else -1.0
            guard = self._clamp(P["CBG_X"], side * P["CBG_Y"])
        else:
            k = max(9.0, min(18.0, dist - 10.0))
            guard = self._clamp(goal.x() - ux * k, goal.y() - uy * k)
        hold_unum = holder.uniform_number if holder is not None else None
        rest = [o for o in _field(wm.opponents)
                if o.uniform_number != hold_unum and o.position.dist(hpos) > 3.0]
        if rest:
            o = min(rest, key=lambda o: (o.position.dist(goal), o.uniform_number))
            v = goal - o.position
            r = max(0.1, v.r())
            mark = self._clamp(o.position.x() + v.x() / r * 2.0, o.position.y() + v.y() / r * 2.0)
        else:
            mark = self._clamp(-ph.half + 15.0, 0.0)
        tasks = [("press", press, 1.6), ("p3cover", cover, 1.0),
                 ("p3guard", guard, 1.1), ("p3mark", mark, 1.0)]
        if getattr(self, "_chasing", False):
            tasks = tasks[1:]                   # the chaser already goes for the ball
        return tasks[:max(1, n)]

    def _defense_tasks2(self, agent, n):
        """Press goal-side of the holder, cover behind the presser on the same
        line, and mark the two men nearest our goal goal-side. Every point is
        between the ball and our goal, so a dribble or pass toward goal runs
        into a body. Cover and marks never stand higher than LINE_MAX."""
        ph = self._ph
        goal = Vector2D(-ph.half, 0.0)
        hpos, holder = self._holder_point(agent)
        to_goal = goal - hpos
        dist = max(0.1, to_goal.r())
        u = Vector2D(to_goal.x() / dist, to_goal.y() / dist)
        cap = P["LINE_MAX"]

        def capped(p):
            return self._clamp(min(p.x(), cap), p.y())

        if hpos.x() <= P["PRESS_X_MAX"]:
            d = min(P["PRESS_D"], dist * 0.5)
            press = self._clamp(hpos.x() + u.x() * d, hpos.y() + u.y() * d)
        else:
            press = capped(Vector2D(cap, hpos.y() * 0.5))
        d = min(P["COVER_D"], dist * 0.6)
        cover = capped(Vector2D(hpos.x() + u.x() * d, hpos.y() + u.y() * d))
        hold_unum = holder.uniform_number if holder is not None else None
        cands = []
        for o in _field(agent.wm.opponents):
            if o.uniform_number == hold_unum or o.position.dist(hpos) < 1.5:
                continue
            if o.position.x() > hpos.x() + P["MARK_AHEAD"]:
                continue
            cands.append((o.position.dist(goal), o.uniform_number, o))
        cands.sort(key=lambda c: (c[0], c[1]))
        marks = []
        for _d, _u, o in cands[:2]:
            v = goal - o.position
            r = max(0.1, v.r())
            k = min(P["MARK_D"], r * 0.5)
            marks.append(capped(Vector2D(o.position.x() + v.x() / r * k,
                                         o.position.y() + v.y() / r * k)))
        # Not enough men to mark: hold zonal slots on the ball-goal corridor.
        side = 1.0 if hpos.y() >= 0.0 else -1.0
        while len(marks) < 2:
            k = len(marks)
            depth = 0.45 if k == 0 else 0.30
            p = Vector2D(goal.x() + (hpos.x() - goal.x()) * depth,
                         (hpos.y() * depth) + (-side if k == 0 else side) * 5.0)
            marks.append(capped(p))
        tasks = [("press", press, P["W_PRESS"]), ("cover", cover, P["W_COVER"]),
                 ("mark1", marks[0], P["W_MARK"]), ("mark2", marks[1], P["W_MARK"])]
        return tasks[:max(1, n)]

    def _shot_meet(self, agent, inc):
        """The point on the shot line our deepest player reaches before the ball."""
        ph = self._ph
        ball = agent.wm.ball.position
        lim = ph.goal_half - 0.8
        end_x, end_y = -ph.half + 0.6, max(-lim, min(lim, inc[1]))
        deep = min(self._squad(agent), key=lambda pl: (pl[2].x(), pl[1]))
        best, closest = None, None
        for i in range(2, 9):
            t = i / 8.0
            x = ball.x() + t * (end_x - ball.x())
            y = ball.y() + t * (end_y - ball.y())
            if x > ball.x() - 1.2:
                continue
            point = self._clamp(x, max(-lim, min(lim, y)))
            dist = point.dist(deep[2])
            if closest is None or dist < closest[0]:
                closest = (dist, point)
            ball_c = max(1.0, float(inc[0]) * t)
            if dist > ball_c * 0.9 + 1.0:
                continue
            late = self._cycles(deep[2], deep[3], point, 1.1, body=deep[4], limit=14) - ball_c
            if best is None or late < best[0]:
                best = (late, point)
        if best is not None:
            return best[1]
        return closest[1] if closest is not None else Vector2D(end_x, end_y)

    def _cutback_mark(self, agent, ball, goal):
        """Goal-side of the free opponent nearest the middle (not the carrier)."""
        opps = _field(agent.wm.opponents)
        if len(opps) < 2:
            return None
        carrier = min(opps, key=lambda o: (o.position.dist(ball), o.uniform_number))
        rest = [o for o in opps if o.uniform_number != carrier.uniform_number]
        mark = min(rest, key=lambda o: (abs(o.position.y()), o.uniform_number))
        point = mark.position + Vector2D.polar2vector(2.0, (goal - mark.position).th().degree())
        if point.x() >= mark.position.x() - 0.3:
            return None
        return self._clamp(point.x(), point.y())

    def _run_point(self, agent):
        """The forward's run: just onside, in the lane furthest from defenders."""
        wm = agent.wm
        ph = self._ph
        ball = wm.ball.position
        opps = _field(wm.opponents)
        prev_y = self._run_y
        best_y, best_cost = 0.0, 1.0e9
        for y in (0.0, -6.0, 6.0, -12.0, 12.0, -4.0, 4.0):
            cost = abs(y) * 0.08
            if prev_y is not None and y * prev_y > 0.0:
                cost -= 2.5                       # keep the same side
            for opp in opps:
                if opp.position.x() < ball.x() - 2.0:
                    continue
                gap = abs(opp.position.y() - y)
                if gap < 8.0:
                    cost += 3.0 if gap < 3.5 else 1.2
            if cost < best_cost:
                best_y, best_cost = y, cost
        self._run_y = best_y
        if P["RUN_ONSIDE"] and ball.x() > 0.0 and wm.offside_line_x <= ball.x() + 0.5:
            # The ball itself is the offside line (a break): ahead of it is
            # offside, so trail it, across the goal mouth from the carrier.
            side = -1.0 if ball.y() > 0.0 else 1.0
            y = max(-P["RUN_SQ_Y"], min(P["RUN_SQ_Y"], ball.y() + side * P["RUN_SQ_DY"]))
            return self._clamp(min(ball.x() - P["RUN_TRAIL"], ph.half - 6.0), y)
        x = min(wm.offside_line_x - 1.15, ball.x() + 18.0, ph.half - 2.0)
        return self._clamp(max(x, ball.x() + 8.0), best_y)

    def _safety_point(self, agent):
        """The rest defender: behind the ball, goal-side of their deepest forward."""
        wm = agent.wm
        ph = self._ph
        ball = wm.ball.position
        x = min(ball.x() - 16.0, 0.0 if not P["REST_FOLLOW"] else ball.x() - 16.0)
        if ball.x() < 0.0:
            x = min(x, ball.x() - 8.0)
        deepest = min((o.position.x() for o in _field(wm.opponents)), default=x + 3.0)
        x = max(min(x, deepest - 3.0), -ph.half + 14.0)
        return self._clamp(x, max(-8.0, min(8.0, ball.y() * 0.35)))

    def _rest2_point(self, agent):
        ph = self._ph
        sp_ = self._safety_point(agent)
        x2 = max(min(sp_.x() - P["REST2_DX"], -4.0), -ph.half + 16.0)
        y2 = -P["REST2_Y"] if sp_.y() >= 0.0 else P["REST2_Y"]
        return self._clamp(x2, y2)

    def _link_point(self, agent):
        """A short option beside the ball, on the side with more room."""
        wm = agent.wm
        ph = self._ph
        ball = wm.ball.position
        if ball.x() > ph.half - 26.0 and abs(ball.y()) > 12.0:
            return self._clamp(min(wm.offside_line_x - 1.0, ph.half - 12.0), 0.0)
        opps = _field(wm.opponents)

        def point_for(side):
            y = ball.y() * 0.35 + side * 6.0
            if abs(y - ball.y()) < 6.0:
                y = ball.y() + side * 6.0
            return self._clamp(min(wm.offside_line_x - 1.2, ball.x() + 12.0),
                               max(-20.0, min(20.0, y)))

        hold = self._link_hold
        if hold is not None and wm.cycle <= hold[0]:
            return point_for(hold[1])
        best, best_score = None, -1.0e9
        for side in (-1.0, 1.0):
            point = point_for(side)
            clear = min((o.position.dist(point) for o in opps), default=20.0)
            lane = min((self._segment_dist(ball, point, o.position) for o in opps), default=20.0)
            clear = min(clear, lane * 2.0)
            if clear > best_score:
                best, best_score = point, clear
        if best is not None:
            self._link_hold = (wm.cycle + 10, 1.0 if best.y() >= 0.0 else -1.0)
        return best

    def _to_runner(self, agent, ball):
        """A pass to the furthest onside teammate ahead, if he wins the race."""
        wm = agent.wm
        best = None
        for tm in self._mates:
            if tm.position.x() < ball.x() + 8.0 or tm.position.x() > wm.offside_line_x - 1.0:
                continue
            if self._marked(tm.uniform_number):
                continue
            if best is None or tm.position.x() > best.position.x():
                best = tm
        if best is None:
            return None
        target = self._clamp(min(wm.offside_line_x - 1.2, best.position.x() + 2.0),
                             best.position.y())
        if target.x() < ball.x() + 4.0 or self._keeper_pass(agent, ball, target):
            return None
        dist = ball.dist(target)
        if dist < 5.0 or dist > 32.0:
            return None
        mate_c = self._cycles(best.position, best.velocity, target, P["RECV_BUF"],
                              body=best.body_direction, limit=28)
        arrive = self._arrive(dist, mate_c)
        if arrive is None or self._race_margin(agent, ball, target, int(arrive)) < 1:
            return None
        return target, int(arrive)

    # ----------------------------------------------------------- tackle

    def _tackle(self, agent, plan):
        """Tackle only when it is worth it and foul-free.

        tackle_probability is already 0 for a ball behind us (tackle_back_dist
        = 0), so p > 0 means the ball is in the forward arc. A normal tackle
        is called a foul (p = foul_detect_probability) when the holder is
        nearer to us than the ball, in front of us, and facing the ball
        (referee.cpp); then we do not tackle.
        """
        wm = agent.wm
        ph = self._ph
        if wm.kickable_teammate_existance:
            return False
        if self._commit is not None and wm.cycle <= self._commit[0]:
            return False                         # our own kick is still leaving
        me = wm.self
        ball = wm.ball.position
        p = float(me.tackle_probability)
        if p <= 0.0:
            return False
        if ball.x() < -ph.half + P["NO_TACKLE_DEPTH"]:
            return False                         # the keeper's ball: back-pass risk
        bvx, _bvy = _xy(wm.ball.velocity)
        if bvx > 0.3 and me.position.x() < ball.x() - 0.3:
            return False                         # a ball rolling away upfield is ours
        holder = None
        for o in self._opps:
            if o.position.dist(ball) < ph.kick_r:
                if holder is None or o.position.dist(ball) < holder.position.dist(ball):
                    holder = o
        in_box = ball.x() < -ph.half + ph.pen_len and abs(ball.y()) < ph.pen_half
        mine = next((r[0] for r in self._est["squad"] if r[1] == me.uniform_number), 99.0)
        if holder is None and not in_box and self._est["opp"] > mine:
            return False                         # a loose ball we win: intercept it
        if P["TAC_FOUL"] and holder is not None:
            in_pa = (ball.x() < -ph.half + ph.pen_len + 1.0
                     and abs(ball.y()) < ph.pen_half + 1.0)
            fp = float(getattr(me, "foul_probability", 0.0) or 0.0)
            carded = int(getattr(me, "card", 0) or 0) != 0
            no_card = me.position.dist(ball) < me.position.dist(holder.position)
            danger = (ball.x() < P["TF_X_MAX"] and abs(ball.y()) < P["TF_MAX_Y"]
                      and holder.position.dist(Vector2D(-ph.half, 0.0)) < P["TF_GOAL_D"])
            if (not in_pa and not carded and (no_card or not P["TF_NO_CARD_GEOM"])
                    and danger and fp >= P["TF_NEED"]):
                direction = self._tackle_direction(agent)
                note(agent, "foul-tackle", p=round(fp, 2), dir=round(direction, 0))
                Action.tackle(agent, direction, foul=True)
                return True
        if (holder is not None and self._foul_geometry(me, ball, holder)
                and ball.x() <= P["TACKLE_BEHIND_X"]):
            note(agent, "tackle-skip", why="foul-geometry", p=round(p, 2))
            return False
        reward = 0.85 if in_box else 0.40
        miss = 0.90 if in_box else 0.35
        card = int(getattr(me, "card", 0) or 0)
        need = (P["TACKLE_NEED_BOX"] if in_box else P["TACKLE_NEED"])
        if not in_box and ball.x() < 0.0:
            need = min(need, P["TACKLE_NEED_OWN"])
        if card:
            need += P["TACKLE_NEED_CARD"]
        ev = p * reward - (1.0 - p) * miss
        floor = P["TACKLE_FLOOR_BOX"] if in_box else P["TACKLE_FLOOR"]
        if p < need or ev <= floor:
            return False
        direction = self._tackle_direction(agent)
        note(agent, "tackle", p=round(p, 2), ev=round(ev, 2), dir=round(direction, 0))
        Action.tackle(agent, direction, foul=False)
        return True

    def _foul_geometry(self, me, ball, holder):
        """The referee's dangerous-tackle test: holder nearer than the ball,
        in front of us, facing the ball."""
        d_ball = me.position.dist(ball)
        d_holder = me.position.dist(holder.position)
        if d_holder >= d_ball:
            return False
        rel = _wrap((holder.position - me.position).th().degree() - float(me.body_direction))
        if abs(rel) > 90.0:
            return False
        facing = _wrap((ball - holder.position).th().degree() - float(holder.body_direction))
        return abs(facing) < 90.0

    def _tackle_direction(self, agent):
        """Tackle power falls linearly from straight ahead to 0 straight back
        (max_back_tackle_power = 0), so choose the relative direction that
        pushes the ball furthest upfield, with some credit for going wide."""
        body = float(agent.wm.self.body_direction)
        ball = agent.wm.ball.position
        out = P["TACKLE_OUT"] and ball.x() < 0.0
        side = 1.0 if ball.y() >= 0.0 else -1.0
        best_d, best_s = 0.0, -1.0e9
        for d in range(-150, 151, 15):
            f = 1.0 - abs(d) / 180.0
            th = math.radians(body + d)
            vx, vy = f * math.cos(th), f * math.sin(th)
            s = vx + (0.6 * side * vy if out else 0.35 * abs(vy))
            if s > best_s:
                best_d, best_s = float(d), s
        return best_d

    # ------------------------------------------------------------ utils

    def _go(self, agent, target, urgent, thr, critical=False):
        wm = agent.wm
        if wm.self.position.dist(target) <= thr:
            Action.turn_to_ball(agent)
            return
        Action.go_to_point(agent, target, max_dash_power=self._power(agent, urgent, critical),
                           distance_threshold=thr,
                           dodge=False if wm.ball.position.x() < -18.0 else self._nearest_opp(wm) < 2.3)

    def _power(self, agent, urgent, critical=False):
        me = agent.wm.self
        if P["STAMINA_GOV"]:
            st = float(me.stamina)
            sustain = 45.0 * float(getattr(me, "recovery", 1.0) or 1.0)
            if critical:
                floor = P["HARD_FLOOR"] if P["STAMINA_HARD"] else P["RESERVE"] * 0.6
                return 100.0 if st > floor else sustain
            if st <= P["RESERVE"]:
                return sustain
            top = 100.0 if urgent else 70.0
            if st >= P["FULL_ABOVE"]:
                return top
            f = (st - P["RESERVE"]) / (P["FULL_ABOVE"] - P["RESERVE"])
            return sustain + (top - sustain) * f
        ratio = me.stamina / self._ph.stamina_max
        if urgent:
            return 100.0 if ratio > 0.45 else (70.0 if ratio > 0.28 else 45.0)
        return 70.0 if ratio > 0.55 else (50.0 if ratio > 0.35 else 30.0)

    def _cycles(self, pos, vel, point, buf, body=None, limit=40):
        px, py = _xy(pos)
        vx, vy = _xy(vel) if vel is not None else (0.0, 0.0)
        tx, ty = _xy(point)
        try:
            facing = float(body) if body is not None else None
        except (TypeError, ValueError):
            facing = None
        return move_cycles(self._ph, px, py, vx, vy, facing, tx, ty, buf, limit)

    def _someone_there(self, players, pos, cycle, buf):
        for p in players:
            if self._cycles(p.position, p.velocity, pos, buf,
                            body=p.body_direction, limit=cycle + 1) <= cycle:
                return True
        return False

    def _launch(self, dist, arrive):
        ph = self._ph
        n = max(1, int(arrive))
        denom = 1.0 - ph.ball_decay ** n
        if denom <= 1e-8:
            return None
        speed = dist * (1.0 - ph.ball_decay) / denom
        if speed > ph.ball_max * 0.995 or speed < 0.25:
            return None
        return speed

    def _min_ball_cycles(self, dist):
        for n in range(1, 30):
            if self._launch(dist, n) is not None:
                return n
        return None

    def _onside(self, tm, ball, offside):
        if tm.position.x() <= ball.x() + 0.4 or tm.position.x() <= 0.8:
            return True
        return tm.position.x() < offside - 0.55

    def _offside_risk(self, wm, ball, target, mine=None):
        """The teammate nearest `target` (and nearer than `mine`) would be offside."""
        recv = min(self._mates, key=lambda p: p.position.dist(target), default=None)
        if recv is None or (mine is not None and recv.position.dist(target) >= mine):
            return False
        return not self._onside(recv, ball, wm.offside_line_x)

    def _ball_vec(self, agent):
        x, y = _xy(agent.wm.ball.velocity)
        return Vector2D(x, y)

    def _kick_rate(self, agent):
        try:
            return float(getattr(agent.wm.self, "kick_rate", 0.0) or 0.0)
        except (TypeError, ValueError):
            return 0.0

    def _nearest_opp(self, wm):
        return min((o.dist_from_self for o in wm.opponents if o.uniform_number > 0),
                   default=100.0)

    def _in_pitch(self, point, margin=1.0):
        ph = self._ph
        return abs(point.x()) < ph.half - margin and abs(point.y()) < ph.width - margin

    def _clamp(self, x, y):
        ph = self._ph
        return Vector2D(max(-ph.half + 1.5, min(ph.half - 1.5, x)),
                        max(-ph.width + 1.5, min(ph.width - 1.5, y)))

    def _lane_taken(self, ball, target, gap=1.2):
        """A field opponent standing on the straight line of the pass."""
        abx, aby = target.x() - ball.x(), target.y() - ball.y()
        ab2 = abx * abx + aby * aby
        if ab2 < 1.0:
            return False
        for opp in self._opps:
            if opp.is_goalie or self._segment_dist(ball, target, opp.position) >= gap:
                continue
            t = ((opp.position.x() - ball.x()) * abx + (opp.position.y() - ball.y()) * aby) / ab2
            if 0.08 < t < 0.92:
                return True
        return False

    def _segment_dist(self, a, b, p):
        abx, aby = b.x() - a.x(), b.y() - a.y()
        ab2 = abx * abx + aby * aby
        if ab2 < 1e-6:
            return p.dist(a)
        t = max(0.0, min(1.0, ((p.x() - a.x()) * abx + (p.y() - a.y()) * aby) / ab2))
        return math.hypot(p.x() - (a.x() + t * abx), p.y() - (a.y() + t * aby))


class Agent2(StarterAgent):
    def on_ball(self, agent) -> None:
        return None

    def off_ball(self, agent) -> None:
        return None
