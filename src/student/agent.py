# COL333 Assignment 3: decision-making for our four field players.
#
# On the ball, the player scores every option by expected value and plays
# the best one:
#     Q(a) = P(a) * V(if it works) + (1 - P(a)) * aversion * V(if we lose the ball)
#   * Options: shots (one touch, or a 2-3 touch power shot when nobody can
#     challenge first), passes (direct, into space, through balls, cut-backs,
#     crosses), knock-ons (one touch into space, then a sprint onto it),
#     dribbles, kicks into open space, holding the ball and clearances.
#   * P(pass) comes from a race: how many cycles the fastest opponent is late
#     to the ball's path. P(shot) comes from simulating the shot against the
#     defenders and the keeper. P(dribble) and P(hold) depend on the zone.
#     All of them were fitted on logged matches and each player keeps
#     updating them during the match.
#   * V(have the ball at p) = max(territory, 0.9 * xG(p)), so no position is
#     worth more than the goal it can lead to. V(lose) is how likely the
#     opponent is to score after winning the ball there.
#
# Off the ball, every player computes the same team plan from the same
# full-state world, so the four processes agree without talking:
#   * one shared reach estimate picks exactly one chaser;
#   * in defence, goal-side man marking (each attacker has a defender between
#     him and our goal) plus formation slots for the spare players, with roles
#     assigned by trying every permutation;
#   * in attack, a forward runs in behind and the others take the slots of a
#     barycentric (Delaunay) formation;
#   * offside is tracked the way the referee does it;
#   * a stamina governor keeps every player above the level where the server
#     cuts his recovery for the rest of the half.
#
# Tackles only in front of the player and never in the referee's foul
# geometry; a tactical foul only on a dangerous carrier in our half by a
# player without a card. Physics constants come from server_params, and every
# tunable number lives in the P table below.

import itertools
import math

from pyrusgeom.angle_deg import AngleDeg
from pyrusgeom.geom_2d import Vector2D
from src.student.interface import StarterAgent, Action, Tools, note


P = {
    # Value of the ball (a goal is 1): having it at a spot, and losing it there.
    "V_BASE": 0.04, "V_PROGRESS": 0.62, "V_CENTRAL": 0.10, "V_FINISH": 0.45,
    "V_LOSE_BASE": -0.05, "V_LOSE_OWN": -0.92,
    # Pass scoring: a small bonus for space around the receiver and for ground gained.
    "W_SPACE": 0.012, "SPACE_CAP": 8.0, "W_GAIN": 0.02,
    # Which passes are considered.
    "PASS_MIN": 5.0, "PASS_MAX": 26.0, "PASS_MAX_WING": 38.0,
    # A pass gaining less than PASS_MIN_GAIN metres is only played when we are
    # pressed (nearest opponent within PRESSED) or when it cuts inside.
    "PASS_MIN_GAIN": 4.0,
    "PRESSED": 4.0,
    "CUT_INSIDE": 6.0,
    # Beyond this x we do not pass backwards (except just after our own restarts).
    "BACK_LINE_X": -22.0,
    # A receiver can still control a ball that arrives slower than this (m/cycle).
    "STOP_SPEED": 1.1,
    "RECV_BUF": 0.7,
    # Race margin -> probability, used when the fitted table is switched off.
    "P_LOST": 0.30, "P_MIN": 0.28, "P_SPAN": 0.64, "P_SLOPE": 0.55, "ADJ_MARGIN": 0.8,
    # How close an opponent must get to the ball's path to take it (keeper: in his box).
    "OPP_BUF": 1.05, "KEEPER_BUF": 1.85,
    # Shooting distances.
    "SHOT_RANGE": 32.0, "SHOT_ZONE": 36.0, "ONE_TOUCH_ZONE": 24.0,
    # Dribble candidates and their probabilities.
    "DRIB_LENS": (5.0, 8.0), "DRIB_LONG": 12.0, "DRIB_LONG_SPACE": 5.0,
    "DRIB_CLEAR": 2.2, "DRIB_INWARD": 40.0, "DRIB_MIN_OPP": 1.15,
    "P_DRIB_BASE": 0.82, "P_DRIB_SLOPE": 0.015, "P_DRIB_MAX": 0.95,
    # Keep a kick that is already under way unless something clearly better appears.
    "COMMIT": 0.07, "COMMIT_FWD": 0.12, "COMMIT_CYCLES": 3,
    # Risk aversion: play safer when leading, more so late in the match.
    "AV_LEAD": 0.12, "AV_LATE": 0.40, "AV_LATE_T": 0.35, "AV_MIN": 0.55, "AV_MAX": 1.8,
    # Ask for a bigger pass margin when our recent kicks keep getting intercepted.
    "ADAPT": True,
    # Chaser choice and the movement model used for every player.
    "CHASE_HYST": 2.0, "EST_HORIZON": 45, "TURN_TOL": 12.0,
    "TIRED": 0.25,
    # How much each off-ball role matters when roles are assigned.
    "ROLE_WEIGHT": {"cover": 2.2, "screen": 1.4, "near": 1.3, "far": 1.6,
                    "press": 0.9, "run": 1.0, "safety": 1.0, "link": 0.6},
    # Tackles: required success probability, expected-gain floor, and never
    # close to our own goal line (our keeper could then pick up our touch).
    "TACKLE_NEED": 0.72, "TACKLE_NEED_BOX": 0.85, "TACKLE_NEED_CARD": 0.05,
    "TACKLE_FLOOR": 0.16, "TACKLE_FLOOR_BOX": 0.02,
    "NO_TACKLE_DEPTH": 9.0,
    # Defensive geometry: where the presser, cover and markers stand.
    "DEF2": True,
    "PRESS_D": 1.2,
    "COVER_D": 6.0,
    "MARK_D": 1.8,
    "MARK_AHEAD": 8.0,
    "LINE_MAX": 60.0,
    "PRESS_X_MAX": 60.0,
    "RECOVER": True,
    "W_PRESS": 1.6, "W_COVER": 1.8, "W_MARK": 1.2,
    # Goal-side man marking: every attacker near enough to matter has a defender
    # between him and our goal; the ball holder's marker jockeys instead of diving in.
    "DEF_MAN": True,
    "MAN_D": 3.5,
    "MAN_FRAC": 0.30,
    "MAN_LEAD": 3.0,
    "SWEEP_DIST": 50.0,
    "SWEEP_DEPTH": 10.0,
    "W_MAN": 1.3, "W_HOLDER": 1.6, "W_SWEEP": 0.8,
    # Project a marked player at constant speed instead of to where he coasts.
    "LEAD_RUN": False,
    # Offside as the referee sees it: team-mates beyond the line when one of us
    # touches the ball may not play it next, and they walk back onside.
    "OFFSIDE_MARKS": True, "ONSIDE_MARGIN": 1.5,
    "MARK_RETREAT": True,
    # Each player updates P(we keep the ball) from his own outcomes in this match
    # (Beta prior from the fitted tables, worth CAL_K observations).
    "ONLINE_CAL": True, "CAL_K": 15.0, "CAL_HORIZON": 40, "P_PASS_PRIOR": 0.65,
    # The ball carrier cannot be offside, so his own dribbles ignore the offside line.
    "SELF_OFFSIDE_CAP": False,
    # Having the ball is worth less than a good shot; holding it only buys time.
    "V_HAVE_CAP": 0.65,
    "HOLD_V": 0.90,
    # Shots: one touch now, or a 2-3 touch power shot when nobody can challenge first.
    # Goal probability by how many cycles the keeper is late (fitted on real shots).
    "POWER_SHOTS": True,
    "POWER_SPEED": 2.7, "SHOT_N": 9, "SHOT_POST_IN": 0.7, "SHOT_MIN_SPEED": 1.2,
    "P_GOAL_TABLE": (0.10, 0.85, 0.93, 0.93, 0.93),
    "P_GOAL_SAVED": 0.03, "SHOT_BLOCKED_P": 0.45,
    "SHOT_FAR": 18.0, "SHOT_FAR_SLOPE": 0.08,
    # Long drives at goal and kicks into open space ahead.
    "DRIVE_LENS": (15.0, 20.0),
    "PUSH_LENS": (5.0, 8.0, 12.0, 16.0), "PUSH_MIN_OPP": 4.0,
    # Through balls and balls in behind their last defender.
    "THROUGH": True,
    "BEHIND": True, "BEHIND_AHEADS": (12.0,), "BEHIND_DY": (-5.0, 0.0, 5.0),
    "BEHIND_SPEEDS": (2.0, 2.6), "BEHIND_MIN_GAIN": 2.0,
    # Optional, off: rest defender follows their deepest attacker past halfway.
    "REST_FOLLOW": False,
    # Value of having the ball near goal: max(territory, discounted xG from our own
    # shot model), so no position is worth more than the goal it can lead to.
    "XG_VALUE": True, "T_CAP": 0.45, "XG_GAMMA": 0.9, "XG_BLOCK": 0.5,
    "XG_KEEPER_SPEED": 0.9, "XG_TURN": 1.0, "XG_RANGE": 30.0,
    # Options that did not help in testing; kept switched off.
    "SECOND_CHASE": False, "SECOND_MARGIN": 2.0,
    "DOUBLE_TEAM": False, "DT_X": -10.0, "DT_D": 5.0,
    "LANE_W": 0.0, "LANE_F": 0.25,
    "ASSIGN_HYST": 0.0,
    # Extra pass targets on a small ring around each team-mate, used when nothing
    # else looks good.
    "RING_N": 8, "RING_R": 3.0, "RING_ALWAYS": False, "LEAD_N": 4,
    # Never hold the ball inside our own box (back-pass risk).
    "NO_BOX_HOLD": True,
    "HOLD_OWN_MIN_D": 0.0,
    # While defending with the ball beyond this x, one player stays up as an outlet.
    "OUTLET_X": 8.0,
    # Optional, off: a fixed sweeper in front of goal.
    "ALWAYS_SWEEP": False,
    "SWEEP_X": -40.0,
    "SWEEP_RANK": 2,
    # Do not chase a ball they already control in our half; the marker jockeys.
    "CHASE_THEIR_BALL": False,
    # Stamina governor: the server cuts recovery for the rest of the half once
    # stamina drops below 2400, so dash power ramps down from FULL_ABOVE to a
    # sustainable level at RESERVE.
    "STAMINA_GOV": True, "RESERVE": 2700.0, "FULL_ABOVE": 4000.0,
    # Score every option with a continuous probability instead of throwing risky
    # ones away (filtering left nothing under pressure, so we just cleared).
    "SOFT_SEARCH": True,
    "MARGIN_HARD": -3,
    "P_LOST_SLOPE": 0.07,
    "P_LOST_MIN": 0.06,
    "P_HOLD_PER_M": 0.22, "P_HOLD_MIN": 0.15, "P_HOLD_MAX": 0.90,
    "P_CLEAR": 0.17, "CLEAR_LEN": 25.0, "CLEAR_MAX_X": 10.0,
    "P_DRIB_TIGHT": 0.20,
    "ESCAPE": True,
    # Probabilities fitted on logged matches: a pass is kept by race margin
    # 0, 1, ..., 5+ cycles; dribbles and holds by zone (our third, midfield, theirs).
    "CALIBRATED": True,
    "P_PASS_TABLE": (0.25, 0.33, 0.62, 0.78, 0.86, 0.91),
    "P_DRIB_ZONE": (0.95, 0.74, 0.42),
    "P_HOLD_ZONE": (0.97, 0.87, 0.62),
    # Value model choice, and loss values used by the alternative models.
    "VALUE": "territory",
    "V_TERR": 0.06,
    "L_MID": 0.22, "L_HIGH": 0.30, "L_OWN_EDGE": 0.35, "L_OWN_GOAL": 1.0,
    # Defensive variants that did not help in testing; switched off.
    "CUTBACK_GUARD": False, "CBG_X": -38.0, "CBG_Y": 6.0, "CBG_RANK": 1,
    "CBG_ZONE_X": -18.0, "CBG_ZONE_Y": 12.0, "W_CBG": 1.3,
    "PRESS_LEAD": 0.0,
    "DEF_P3D": False, "P3D_LEAD": 2.0, "P3D_PRESS_D": 0.6,
    # Below HARD_FLOOR the chaser walks to the ball instead of sprinting, and
    # only critical runs keep full power.
    "STAMINA_HARD": True, "HARD_FLOOR": 2600.0, "HARD_DRIB": 0.0,
    # Own-third safety variants that did not help in testing; switched off.
    "SAFE_CLEAR": False, "CLEAR_ANGLES": (0.0, 20.0, 40.0, 60.0), "CLEAR_SPEED": 2.6,
    "TACKLE_OUT": False,
    "NO_INWARD_OWN": False, "INWARD_X": -25.0, "INWARD_DY": 6.0, "INWARD_SAFE": 4,
    "MODE_SAFE": False, "MODE_SAFE_X": -20.0,
    "BOX_TIGHT": False, "BOX_R": 22.0, "BOX_D": 1.5, "BOX_FRAC": 0.10, "BOX_BALL_X": -20.0,
    "CB_SCREEN": False, "CBS_X": -40.0, "CBS_Y": 8.0, "CBS_D": 4.0,
    "CBS_SPOT_X": -40.0, "CBS_SPOT_Y": 2.0, "CBS_RANK": 1, "W_CBS": 1.4,
    # Optional, off: knock the ball ahead and race onto it.
    "PUSH_RUN": False, "PUSH_RUN_LENS": (8.0, 12.0, 16.0, 20.0), "PUSH_RUN_ANGS": (0.0, 20.0, -20.0),
    "PUSH_RUN_MIN_OPP": 3.0,
    # Tactical foul on a dangerous ball carrier: in our half, central, within
    # TF_GOAL_D of our goal, outside our box, and only by a player without a card.
    # The referee only sees about half of them, and a yellow needs a frontal foul.
    "TAC_FOUL": True, "TF_NEED": 0.55, "TF_X_MAX": 0.0, "TF_GOAL_D": 40.0,
    "TF_NO_CARD_GEOM": False,
    "TF_MAX_Y": 18.0,
    # In their half, a dribble whose path a defender reaches first is 'exposed'
    # and gets its own lower probability, learned during the match.
    "DRIB_TACKLE_SAFE": True, "DRIB_TACKLE_R": 1.5, "DRIB_SPEED": 0.8,
    "DRIB_LEAD": 1.2, "DRIB_EXPOSED_F": 0.55,
    "DTS_X": 0.0,
    "DTS_LEARN": True,
    # Knock-on: one touch into space toward goal, then a sprint onto it. A dribbling
    # player is slower than a chasing defender; a knock-on is not.
    "KNOCK": True, "KNOCK_DIRS": (0.0, 20.0, -20.0), "KNOCK_SPEEDS": (1.0, 1.3, 1.6, 1.9),
    "KNOCK_MIN_OPP": 2.0, "KNOCK_X": -10.0, "KNOCK_MIN_GAIN": 4.0, "KNOCK_OPP_BUF": 1.4,
    "KNOCK_AIM_X": 12.0,
    "KNOCK_BONUS": 0.0,
    # Optional, off: a breakaway run that trails the ball to stay onside.
    "RUN_ONSIDE": False, "RUN_TRAIL": 1.5, "RUN_SQ_DY": 9.0, "RUN_SQ_Y": 7.0,
    # Restarts. Our code only runs in open play, so what we control is the play
    # right after the kick. The options below that are off did not help in testing.
    "KO_FIX": False, "KO_T": 80, "KO_SWEEP": 62.0, "KO_MAN_D": 3.5,
    # A free ball rolling forward only counts as our attack if we win the race to it.
    "FWD_FIX": True,
    "FAR_MARK": False, "FAR_SWEEP": 62.0,
    "RS_MARK": False, "RS_T": 40, "RS_LOST": 2.0, "RS_X": 0.0,
    # After our kick-in, free kick, corner or goal kick: for RS_KT cycles backward
    # passes are allowed and losing the ball weighs RS_AV times more.
    "RS_KEEP": True, "RS_KT": 40, "RS_AV": 1.4,
    "KO_PRESS": False,
    "RS_SUP": False,
    "REST_KEEP": False, "REST_ST": 5000.0, "REST_X": 20.0, "REST_AV": 1.4,
    "REST_JOG": False,
    "WIDE_JOCKEY": False, "WJ_Y": 12.0, "WJ_X": 0.0, "WJ_REF_Y": 16.0,
    "BOX_NOCHASE": False,
    "FIX_SCREEN": False,
    "RS_FAR": False,
    # Barycentric (Delaunay) formation, the way HELIOS positions players: for a
    # ball inside a triangle of sampled ball positions, each slot is the weighted
    # blend of the three samples' slots. FORM_ZONE: defenders not needed for
    # marking take formation slots. FORM_ATT: in attack, the players other than the
    # forward take the centre-back and half slots.
    "FORM_ZONE": True, "FORM_ATT": True,
    # The framework's 5-a-side diamond (centre back, two halves, centre forward).
    # Each sample: ball x, y, then x, y of the centre back, left half, right half
    # and centre forward.
    "FORM_PTS": (
        (54.5, -36.0, -0.72, -12.0, 33.12, -27.0, 38.22, -3.5, 46.28, -14.0),
        (54.5, 36.0, -0.84, -1.08, 38.22, 3.5, 33.12, 27.0, 46.28, 14.0),
        (0.0, 0.0, -15.53, -5.42, 2.83, -10.81, 2.83, 10.81, 9.41, -3.12),
        (54.5, 0.0, 2.74, -6.07, 40.73, -3.77, 40.73, 3.77, 45.6, -1.65),
        (36.57, -12.09, -1.25, -9.96, 27.73, -14.57, 32.4, 1.86, 38.1, -8.45),
        (36.57, 12.09, 0.52, -3.2, 32.4, -1.86, 27.73, 14.57, 38.1, 8.45),
        (48.51, -15.92, 0.51, -10.77, 34.83, -14.95, 39.34, -1.01, 43.86, -8.86),
        (48.51, 15.92, 3.07, -3.38, 39.34, 1.01, 34.83, 14.95, 43.86, 8.86),
        (42.76, 0.0, 0.98, -5.97, 35.57, -5.84, 35.57, 5.84, 40.72, -2.36),
        (48.66, -5.01, 1.54, -7.25, 37.7, -7.4, 39.2, 2.37, 43.57, -4.31),
        (48.66, 5.01, 2.33, -5.02, 39.2, -2.37, 37.7, 7.4, 43.57, 4.31),
        (50.57, -6.78, 1.66, -7.71, 38.2, -8.13, 40.06, 1.43, 44.4, -4.93),
        (50.57, 6.78, 2.75, -4.77, 40.06, -1.43, 38.2, 8.13, 44.4, 4.93),
        (52.49, -17.1, 0.95, -10.96, 36.71, -15.3, 40.72, -1.59, 45.39, -8.87),
        (52.49, 17.1, 3.74, -3.5, 40.72, 1.59, 36.71, 15.3, 45.39, 8.87),
        (52.49, -7.96, 1.82, -7.99, 38.78, -8.58, 40.75, 0.8, 45.16, -5.26),
        (52.49, 7.96, 3.1, -4.66, 40.75, -0.8, 38.78, 8.58, 45.16, 5.26),
        (49.25, -9.29, 1.25, -8.48, 37.01, -10.02, 39.69, 0.74, 43.96, -6.11),
        (49.25, 9.29, 2.73, -4.33, 39.69, -0.74, 37.01, 10.02, 43.96, 6.11),
        (46.74, 0.0, 1.62, -6.08, 37.73, -4.99, 37.73, 4.99, 42.56, -2.13),
        (42.61, -5.6, 0.5, -7.52, 34.21, -9.06, 36.27, 3.21, 40.91, -5.04),
        (42.61, 5.6, 1.36, -4.72, 36.27, -3.21, 34.21, 9.06, 40.91, 5.04),
        (45.86, -3.54, 1.23, -6.89, 36.61, -7.09, 37.8, 3.47, 42.32, -3.85),
        (45.86, 3.54, 1.78, -5.23, 37.8, -3.47, 36.61, 7.09, 42.32, 3.85),
        (46.89, -6.49, 1.14, -7.7, 36.48, -8.62, 38.57, 2.07, 42.89, -5.11),
        (46.89, 6.49, 2.17, -4.7, 38.57, -2.07, 36.48, 8.62, 42.89, 5.11),
        (38.63, 0.0, 0.18, -5.93, 32.73, -6.84, 32.73, 6.84, 38.61, -2.57),
        (39.22, -5.75, -0.15, -7.62, 31.8, -9.98, 34.05, 3.87, 39.22, -5.35),
        (39.22, 5.75, 0.71, -4.57, 34.05, -3.87, 31.8, 9.98, 39.22, 5.35),
        (30.37, -15.92, -3.06, -11.84, 21.07, -17.96, 27.44, 1.55, 34.7, -10.66),
        (30.37, 15.92, -0.92, -2.05, 27.44, -1.55, 21.07, 17.96, 34.7, 10.66),
        (0.0, -36.0, -17.18, -19.96, -7.37, -25.18, -4.81, -1.58, 14.62, -20.6),
        (0.0, 36.0, -16.68, 6.05, -4.81, 1.58, -7.37, 25.18, 14.62, 20.6),
        (44.53, -22.41, -0.79, -13.56, 30.42, -20.33, 36.76, -1.94, 42.36, -11.75),
        (44.53, 22.41, 2.77, -2.31, 36.76, 1.94, 30.42, 20.33, 42.36, 11.75),
        (44.09, -29.78, -1.7, -16.43, 28.49, -25.4, 35.1, -2.94, 42.31, -14.34),
        (44.09, 29.78, 3.08, -1.45, 35.1, 2.94, 28.49, 25.4, 42.31, 14.34),
        (29.19, -34.36, -5.36, -18.8, 19.03, -27.25, 26.04, -3.11, 34.81, -17.65),
        (29.19, 34.36, -0.74, 0.94, 26.04, 3.11, 19.03, 27.25, 34.81, 17.65),
        (33.03, -31.26, -4.18, -17.73, 20.92, -26.07, 28.24, -2.72, 36.65, -16.3),
        (33.03, 31.26, 0.28, 0.08, 28.24, 2.72, 20.92, 26.07, 36.65, 16.3),
        (23.0, -5.16, -4.35, -7.68, 15.33, -13.53, 18.29, 8.05, 29.04, -6.0),
        (23.0, 5.16, -3.76, -4.1, 18.29, -8.05, 15.33, 13.53, 29.04, 6.0),
        (28.16, 0.0, -2.39, -5.82, 22.61, -9.6, 22.61, 9.6, 32.25, -1.0),
        (34.65, -5.75, -1.13, -7.7, 27.93, -11.15, 30.34, 4.95, 36.7, -5.66),
        (34.65, 5.75, -0.31, -4.4, 30.34, -4.95, 27.93, 11.15, 36.7, 5.66),
        (19.91, -28.6, -7.44, -17.45, 11.6, -24.14, 21.83, -1.79, 28.57, -16.62),
        (19.91, 28.6, -4.43, 1.6, 21.83, 1.79, 11.6, 24.14, 28.57, 16.62),
        (14.3, -11.06, -8.06, -10.45, 5.05, -17.13, 13.68, 6.13, 22.95, -9.41),
        (14.3, 11.06, -7.15, -1.87, 13.68, -6.13, 5.05, 17.13, 22.95, 9.41),
        (11.35, -25.07, -10.43, -16.57, 3.25, -22.2, 16.29, -0.28, 22.04, -15.92),
        (11.35, 25.07, -8.68, 1.89, 16.29, 0.28, 3.25, 22.2, 22.04, 15.92),
        (9.58, 0.0, -9.77, -5.58, 5.26, -12.1, 5.26, 12.1, 17.81, -1.03),
        (18.58, 0.0, -5.66, -5.71, 11.95, -11.59, 11.95, 11.59, 25.23, -0.34),
        (3.83, -20.2, -13.84, -14.96, -3.05, -19.66, 10.11, 2.0, 15.55, -14.21),
        (3.83, 20.2, -13.2, 1.74, 10.11, -2.0, -3.05, 19.66, 15.55, 14.21),
        (6.19, -10.32, -11.99, -10.37, -0.16, -16.34, 9.32, 6.62, 16.23, -9.25),
        (6.19, 10.32, -11.54, -1.49, 9.32, -6.62, -0.16, 16.34, 16.23, 9.25),
        (10.47, -29.78, -11.25, -18.18, 3.65, -23.76, 14.34, -1.54, 21.84, -17.79),
        (10.47, 29.78, -9.28, 3.0, 14.34, 1.54, 3.65, 23.76, 21.84, 17.79),
        (13.27, -33.18, -10.4, -19.06, 7.31, -25.26, 15.53, -2.38, 24.21, -18.79),
        (13.27, 33.18, -7.76, 3.2, 15.53, 2.38, 7.31, 25.26, 24.21, 18.79),
        (-16.96, -30.52, -23.33, -18.45, -16.33, -22.81, -14.1, -0.07, 0.06, -9.81),
        (-16.96, 30.52, -23.18, 4.34, -14.1, 0.07, -16.33, 22.81, 0.06, 9.81),
        (-4.28, -16.81, -12.71, -15.79, -3.79, -19.5, -3.98, 5.9, 5.59, -8.48),
        (-4.28, 16.81, -14.88, 3.68, -3.98, -5.9, -3.79, 19.5, 5.59, 8.48),
        (-7.08, -27.57, -15.15, -19.34, -6.54, -22.94, -6.22, 1.56, 6.91, -10.52),
        (-7.08, 27.57, -16.57, 4.96, -6.22, -1.56, -6.54, 22.94, 6.91, 10.52),
        (-7.96, -31.41, -15.89, -20.09, -7.45, -24.07, -6.86, 0.18, 8.36, -10.67),
        (-7.96, 31.41, -17.14, 5.03, -6.86, -0.18, -7.45, 24.07, 8.36, 10.67),
        (-23.89, -34.21, -31.05, -17.31, -22.94, -23.29, -19.22, -1.39, -3.41, -8.93),
        (-23.89, 34.21, -29.37, 4.33, -19.22, 1.39, -22.94, 23.29, -3.41, 8.93),
        (-54.5, 0.0, -47.53, -3.17, -41.64, -8.61, -41.64, 8.61, -30.03, 4.57),
        (-19.61, -5.46, -26.74, -7.22, -18.04, -13.11, -17.58, 8.75, -8.99, -3.01),
        (-19.61, 5.46, -27.37, -1.07, -17.58, -8.75, -18.04, 13.11, -8.99, 3.01),
        (-7.96, -7.37, -15.64, -9.85, -7.34, -15.32, -7.25, 9.27, 0.76, -4.5),
        (-7.96, 7.37, -17.18, -0.07, -7.25, -9.27, -7.34, 15.32, 0.76, 4.5),
        (-5.31, 0.0, -14.82, -4.5, -4.86, -12.66, -4.86, 12.66, 2.2, -0.09),
        (-2.06, -11.35, -11.37, -12.91, -1.72, -17.72, -2.03, 8.39, 6.06, -6.47),
        (-2.06, 11.35, -13.56, 2.16, -2.03, -8.39, -1.72, 17.72, 6.06, 6.47),
        (-3.39, -5.9, -12.7, -8.99, -3.04, -15.36, -3.16, 10.48, 4.7, -3.75),
        (-3.39, 5.9, -14.14, -0.58, -3.16, -10.48, -3.04, 15.36, 4.7, 3.75),
        (-9.44, -24.77, -16.56, -18.28, -8.86, -21.71, -8.23, 2.36, 3.59, -10.02),
        (-9.44, 24.77, -17.92, 4.5, -8.23, -2.36, -8.86, 21.71, 3.59, 10.02),
        (-12.39, -12.39, -18.61, -12.64, -11.58, -16.74, -11.06, 6.74, -2.1, -6.61),
        (-12.39, 12.39, -20.37, 1.72, -11.06, -6.74, -11.58, 16.74, -2.1, 6.61),
        (-16.37, -15.78, -22.13, -13.78, -15.41, -17.57, -14.35, 5.07, -4.48, -7.55),
        (-16.37, 15.78, -23.54, 2.52, -14.35, -5.07, -15.41, 17.57, -4.48, 7.55),
        (-19.91, -18.28, -25.82, -14.13, -18.77, -18.12, -17.16, 3.88, -6.47, -7.96),
        (-19.91, 18.28, -26.7, 3.02, -17.16, -3.88, -18.77, 18.12, -6.47, 7.96),
        (-32.73, -29.19, -39.69, -13.44, -30.22, -20.74, -26.1, -0.09, -12.0, -7.92),
        (-32.73, 29.19, -38.23, 4.58, -26.1, 0.09, -30.22, 20.74, -12.0, 7.92),
        (-24.03, -17.55, -30.55, -12.75, -22.45, -17.38, -20.54, 3.87, -9.46, -7.39),
        (-24.03, 17.55, -31.07, 2.95, -20.54, -3.87, -22.45, 17.38, -9.46, 7.39),
        (-31.26, 0.0, -39.65, -2.16, -27.38, -9.85, -27.38, 9.85, -18.33, 1.17),
        (-29.34, -15.33, -36.56, -10.26, -26.82, -15.97, -24.81, 4.35, -13.3, -6.21),
        (-29.34, 15.33, -36.79, 2.72, -24.81, -4.35, -26.82, 15.97, -13.3, 6.21),
        (-37.01, -33.03, -42.77, -12.81, -33.61, -21.66, -28.64, -1.11, -13.43, -7.26),
        (-37.01, 33.03, -40.82, 4.62, -28.64, 1.11, -33.61, 21.66, -13.43, 7.26),
        (-54.5, -36.0, -46.24, -10.29, -43.89, -21.18, -38.36, -1.28, -22.8, -4.37),
        (-54.5, 36.0, -44.48, 1.69, -38.36, 1.28, -43.89, 21.18, -22.8, 4.37),
        (-48.66, -22.71, -46.06, -8.98, -40.32, -17.03, -36.69, 1.74, -22.29, -5.05),
        (-48.66, 22.71, -45.54, 2.25, -36.69, -1.74, -40.32, 17.03, -22.29, 5.05),
        (-39.52, -28.16, -43.82, -11.32, -35.11, -19.75, -30.74, 0.19, -16.44, -6.95),
        (-39.52, 28.16, -42.6, 4.34, -30.74, -0.19, -35.11, 19.75, -16.44, 6.95),
        (-39.22, -22.12, -43.64, -10.02, -34.57, -17.6, -31.14, 1.89, -17.55, -6.43),
        (-39.22, 22.12, -43.11, 3.81, -31.14, -1.89, -34.57, 17.6, -17.55, 6.43),
        (-41.58, -7.22, -45.59, -4.05, -35.13, -11.83, -33.99, 6.61, -21.98, -1.47),
        (-41.58, 7.22, -45.51, 0.6, -33.99, -6.61, -35.13, 11.83, -21.98, 1.47),
        (-34.06, -7.37, -41.55, -5.15, -29.99, -12.46, -28.91, 6.92, -17.91, -2.58),
        (-34.06, 7.37, -41.6, 0.8, -28.91, -6.92, -29.99, 12.46, -17.91, 2.58),
        (-48.22, -9.88, -46.9, -4.98, -39.23, -12.38, -37.64, 5.54, -24.49, -1.57),
        (-48.22, 9.88, -46.74, 0.12, -37.64, -5.54, -39.23, 12.38, -24.49, 1.57),
        (15.33, -21.38, -8.43, -14.97, 4.93, -21.15, 18.46, 0.94, 24.72, -14.15),
        (15.33, 21.38, -6.57, 0.58, 18.46, -0.94, 4.93, 21.15, 24.72, 14.15),
    ),
    # Delaunay triangles over the sample ball positions (indices into FORM_PTS).
    "FORM_TRI": (
        (105, 95, 109), (31, 68, 70), (31, 37, 60), (37, 31, 0), (99, 31, 70), (68, 62, 70),
        (62, 92, 70), (92, 62, 88), (77, 80, 2), (100, 98, 71), (104, 98, 100),
        (102, 104, 100), (102, 100, 72), (112, 102, 72), (38, 32, 61), (32, 38, 1),
        (32, 100, 71), (77, 76, 74), (111, 107, 72), (107, 105, 109), (105, 107, 111),
        (3, 13, 0), (35, 37, 0), (37, 35, 39), (46, 37, 39), (29, 46, 39), (37, 46, 60),
        (14, 3, 1), (38, 36, 1), (36, 38, 40), (38, 47, 40), (47, 30, 40), (47, 38, 61),
        (92, 73, 95), (95, 73, 109), (73, 77, 74), (101, 105, 111), (99, 101, 72),
        (101, 111, 72), (103, 101, 99), (101, 103, 105), (90, 92, 95), (105, 90, 95),
        (103, 90, 105), (92, 90, 70), (62, 82, 88), (82, 62, 68), (98, 91, 71), (91, 98, 104),
        (91, 93, 71), (108, 112, 72), (107, 108, 72), (69, 32, 71), (93, 63, 71), (63, 69, 71),
        (69, 63, 83), (55, 57, 49), (52, 57, 2), (57, 52, 49), (87, 93, 74), (79, 57, 55),
        (81, 77, 2), (81, 76, 77), (81, 79, 76), (57, 81, 2), (79, 81, 57), (15, 13, 3),
        (33, 13, 6), (33, 29, 39), (35, 33, 39), (13, 33, 0), (33, 35, 0), (42, 30, 49),
        (4, 44, 29), (4, 33, 6), (33, 4, 29), (14, 16, 3), (114, 55, 49), (30, 114, 49),
        (47, 114, 30), (86, 92, 88), (86, 73, 92), (82, 86, 88), (110, 94, 74), (94, 73, 74),
        (73, 94, 109), (94, 107, 109), (94, 108, 107), (108, 94, 110), (97, 103, 99),
        (97, 90, 103), (97, 99, 70), (90, 97, 70), (58, 31, 60), (46, 58, 60), (50, 58, 46),
        (113, 50, 46), (113, 29, 48), (113, 46, 29), (54, 58, 50), (54, 113, 48),
        (113, 54, 50), (58, 54, 31), (91, 96, 93), (96, 110, 74), (93, 96, 74), (67, 55, 32),
        (69, 67, 32), (67, 69, 83), (63, 89, 83), (89, 87, 83), (89, 63, 93), (87, 89, 93),
        (76, 85, 74), (85, 87, 74), (87, 85, 83), (11, 15, 3), (13, 17, 6), (15, 17, 13),
        (11, 17, 15), (17, 11, 24), (52, 53, 49), (53, 42, 49), (53, 52, 48), (4, 27, 44),
        (44, 27, 26), (5, 21, 7), (21, 23, 25), (5, 34, 30), (30, 34, 40), (34, 36, 40),
        (34, 5, 7), (14, 34, 7), (34, 14, 1), (36, 34, 1), (42, 45, 30), (45, 5, 30),
        (16, 12, 3), (18, 14, 7), (18, 16, 14), (18, 12, 16), (12, 18, 25), (21, 18, 7),
        (18, 21, 25), (114, 51, 55), (51, 114, 47), (56, 54, 48), (52, 56, 48), (56, 52, 2),
        (80, 56, 2), (66, 82, 68), (31, 66, 68), (54, 66, 31), (66, 64, 82), (64, 66, 54),
        (106, 102, 112), (108, 106, 112), (102, 106, 104), (106, 108, 110), (96, 106, 110),
        (106, 91, 104), (106, 96, 91), (79, 65, 76), (65, 85, 76), (85, 65, 83), (65, 79, 55),
        (65, 67, 83), (67, 65, 55), (19, 9, 3), (9, 11, 3), (11, 9, 24), (53, 43, 42),
        (43, 45, 42), (43, 44, 26), (45, 43, 26), (20, 27, 4), (20, 4, 6), (17, 20, 6),
        (20, 17, 24), (23, 8, 19), (21, 8, 23), (27, 8, 26), (20, 8, 27), (28, 21, 5),
        (45, 28, 5), (28, 45, 26), (8, 28, 26), (28, 8, 21), (23, 10, 25), (10, 12, 25),
        (10, 23, 19), (10, 19, 3), (12, 10, 3), (55, 59, 32), (51, 59, 55), (32, 59, 61),
        (59, 47, 61), (59, 51, 47), (75, 80, 77), (73, 75, 77), (84, 86, 82), (64, 84, 82),
        (75, 84, 64), (86, 84, 73), (84, 75, 73), (9, 22, 24), (22, 9, 19), (22, 20, 24),
        (8, 22, 19), (22, 8, 20), (41, 53, 48), (41, 43, 53), (29, 41, 48), (44, 41, 29),
        (43, 41, 44), (75, 78, 80), (78, 75, 64), (78, 56, 80), (78, 64, 54), (56, 78, 54),
    ),
}
P["ROLE_WEIGHT"].update({"mark1": 1.2, "mark2": 1.0})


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
        self.ballDecay = g("ball_decay", 0.94)
        self.ballMax = g("ball_speed_max", 3.0)
        self.decay = g("player_decay", 0.4)
        self.vmax = g("player_speed_max", 1.05)
        self.accel = g("max_dash_power", 100.0) * g("dash_power_rate", 0.006)
        self.moment = g("max_moment", 180.0)
        self.inertia = g("inertia_moment", 5.0)
        self.kickR = g("kickable_area", 1.085)
        self.catchR = g("catchable_area", 1.3)
        self.tackleD = g("tackle_dist", 2.0)
        self.half = g("pitch_half_length", 52.5)
        self.width = g("pitch_half_width", 34.0)
        self.goalHalf = g("goal_width", 14.02) / 2.0
        self.penLen = g("penalty_area_length", 16.5)
        self.penHalf = g("penalty_area_half_width", 20.16)
        self.staminaMax = g("stamina_max", 8000.0)


def moveCycles(ph, px, py, vx, vy, body, tx, ty, buf, limit):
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


def ballPath(ph, bx, by, vx, vy, horizon):
    """Ball positions for t = 0..horizon if nobody touches it. Stops at the
    touchline: a ball out of play cannot be won."""
    path = [(bx, by)]
    for _ in range(horizon):
        bx += vx
        by += vy
        vx *= ph.ballDecay
        vy *= ph.ballDecay
        if abs(bx) > ph.half or abs(by) > ph.width:
            break
        path.append((bx, by))
    return path


def interceptTime(ph, px, py, vx, vy, body, path, buf):
    """First t at which the player can be within `buf` of the free ball.
    The same function is used for every player, ours and theirs."""
    vmax = ph.vmax
    for t, (bx, by) in enumerate(path):
        d = math.hypot(bx - px, by - py)
        if d <= buf:
            return t
        if (d - buf) > vmax * t + 1e-6:
            continue                       # cannot be there yet, whatever he does
        if moveCycles(ph, px, py, vx, vy, body, bx, by, buf, t) <= t:
            return t
    # The ball stops (or leaves) before he gets there: time to its last point.
    bx, by = path[-1]
    return len(path) - 1 + moveCycles(ph, px, py, vx, vy, body, bx, by, buf, 60)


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
        self._runY = None
        self._linkHold = None
        self._rs = None
        self._rsLast = None
        self._rsLsp = None


    def on_ball(self, agent) -> None:
        try:
            self._onBall(agent)
        except Exception as exc:
            note(agent, "on-ball-error", msg=type(exc).__name__)
            Action.clear(agent)

    def off_ball(self, agent) -> None:
        try:
            self._offBall(agent)
        except Exception as exc:
            note(agent, "off-ball-error", msg=type(exc).__name__)
            try:
                Action.go_to_point(agent, Tools.home_position(agent))
            except Exception:
                Action.turn_to_ball(agent)


    def _prepare(self, agent):
        wm = agent.wm
        if self._ph is None:
            self._ph = Phys(agent.server_params)
        if getattr(self, "_pcycle", None) == wm.cycle:
            return
        self._pcycle = wm.cycle
        self._keepPhase = False
        self._rest = False
        self._gk = Tools.get_opponent_goalie(agent)
        self._opps = [o for o in wm.opponents if o.uniform_number > 0]
        self._mates = _field(wm.teammates)
        self._av = None
        self._estimate(agent)
        self._updateMarks(agent)
        self._resolveCal(agent)
        self._watchRestart(agent)


    def _watchRestart(self, agent):
        """The first PlayOn cycle after a stoppage opens a restart
        phase. The kick happened in the last set-play cycle, so the spot is
        one step back along the ball's velocity; the taker's side is the one
        nearest that spot. Same world, same answer on every process."""
        wm = agent.wm
        ph = self._ph
        last = self._rsLast
        lsp = getattr(wm, "last_set_play_start_time", None)
        fresh = (last is None or wm.cycle > last + 1
                 or (lsp is not None and self._rsLsp is not None and lsp != self._rsLsp))
        self._rsLast = wm.cycle
        self._rsLsp = lsp
        ball = wm.ball.position
        if fresh:
            vel = wm.ball.velocity
            spot = Vector2D(ball.x() - vel.x() / ph.ballDecay, ball.y() - vel.y() / ph.ballDecay)
            ax, ay = abs(spot.x()), abs(spot.y())
            if spot.r() < 2.5:
                kind = "kickoff"
            elif ax > ph.half - 2.5 and ay > ph.width - 5.0:
                kind = "corner"
            elif ay > ph.width - 2.0:
                kind = "kickin"
            elif ax > ph.half - 9.0 and ay < 12.0:
                kind = "goalkick"
            else:
                kind = "freekick"
            ours = [wm.self] + [t for t in wm.teammates if t.uniform_number > 0]
            nearUs = min((p.position.dist(spot) for p in ours), default=99.0)
            nearThem = min((o.position.dist(spot) for o in wm.opponents
                             if o.uniform_number > 0), default=99.0)
            self._rs = {"c0": wm.cycle, "kind": kind, "ours": nearUs < nearThem, "open": True}
            note(agent, "restart", kind=kind, ours=nearUs < nearThem,
                 x=round(spot.x(), 1), y=round(spot.y(), 1))
        rs = self._rs
        if rs is None or not rs["open"]:
            return
        if rs["ours"]:
            if wm.kickable_opponent_existance:
                rs["open"] = False
        elif wm.self.is_kickable or any(t.position.dist(ball) < ph.kickR for t in self._mates):
            rs["open"] = False

    def _phase(self, agent, ours, kinds, t):
        """In an open restart phase of these kinds, taken by us (ours) or them."""
        rs = self._rs
        return (rs is not None and rs["open"] and rs["ours"] == ours
                and rs["kind"] in kinds and agent.wm.cycle - rs["c0"] <= t)


    def _line(self, agent):
        """The offside line as the referee draws it: max(0, ball x, x of
        their second-last player, keeper included)."""
        xs = sorted((o.position.x() for o in self._opps), reverse=True)
        second = xs[1] if len(xs) > 1 else 0.0
        return max(0.0, agent.wm.ball.position.x(), second)

    def _updateMarks(self, agent):
        """Team-mates beyond the line when one of us touches the ball are
        marked; a marked player who then touches it is offside. Marks clear
        when an unmarked team-mate or an opponent touches it, or play stops.
        Every process sees the same world, so all agree on the marks."""
        wm = agent.wm
        ph = self._ph
        marks = getattr(self, "_marks", set())
        last = getattr(self, "_markCycle", None)
        if last is None or wm.cycle != last + 1:
            marks = set()
        self._markCycle = wm.cycle
        if not P["OFFSIDE_MARKS"]:
            self._marks = set()
            return
        ball = wm.ball.position
        ours = [wm.self] + self._mates
        if wm.kickable_opponent_existance:
            marks = set()
        else:
            kickers = [p.uniform_number for p in ours if p.position.dist(ball) < ph.kickR]
            if kickers and any(k not in marks for k in kickers):
                line = self._line(agent)
                marks = {p.uniform_number for p in ours
                         if p.uniform_number not in kickers and p.position.x() > line}
        self._marks = marks

    def _marked(self, unum):
        return unum in getattr(self, "_marks", ())


    def _calP(self, kind, zone, prior):
        """Posterior mean of P(kept): a Beta prior from the fitted table, worth
        CAL_K observations, updated by this player's own outcomes."""
        if not P["ONLINE_CAL"]:
            return prior
        kept, n = getattr(self, "_cal", {}).get((kind, zone), (0, 0))
        return (kept + P["CAL_K"] * prior) / (n + P["CAL_K"])

    def _calAdd(self, key, ok):
        cal = getattr(self, "_cal", None)
        if cal is None:
            cal = self._cal = {}
        k, n = cal.get(key, (0, 0))
        cal[key] = (k + (1 if ok else 0), n + 1)

    def _record(self, agent, kind):
        """Queue this on-ball decision; _resolveCal scores it later."""
        wm = agent.wm
        pends = getattr(self, "_pends", None)
        if pends is None:
            pends = self._pends = []
        pends.append((kind, self._zone(wm.ball.position.x()), wm.cycle))
        if len(pends) > 60:
            del pends[0]

    def _resolveCal(self, agent):
        """Outcome rule: a decision is lost if an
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
                self._calAdd((kind, zone), False)
            elif wm.kickable_teammate_existance or (wm.self.is_kickable and age >= 4):
                self._calAdd((kind, zone), True)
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
        path = ballPath(ph, bx, by, vx, vy, P["EST_HORIZON"])
        me = wm.self
        squad = []
        for pl in [me] + self._mates:
            px, py = _xy(pl.position)
            pvx, pvy = _xy(pl.velocity)
            body = float(pl.body_direction)
            t = interceptTime(ph, px, py, pvx, pvy, body, path, ph.kickR)
            squad.append((float(t), pl.uniform_number, pl.position, pl.velocity, body))
        bestOpp, bestUnum = 999.0, 0
        penX = ph.half - ph.penLen
        for o in self._opps:
            px, py = _xy(o.position)
            pvx, pvy = _xy(o.velocity)
            buf = ph.kickR
            if o.is_goalie and bx > penX and abs(by) < ph.penHalf:
                buf = ph.catchR
            t = interceptTime(ph, px, py, pvx, pvy, float(o.body_direction), path, buf)
            if t < bestOpp or (t == bestOpp and o.uniform_number < bestUnum):
                bestOpp, bestUnum = float(t), o.uniform_number
        self._est = {"cycle": wm.cycle, "squad": squad, "opp": bestOpp,
                     "opp_unum": bestUnum, "path": path}

    def _squad(self, agent):
        return self._est["squad"]


    def _onBall(self, agent) -> None:
        self._prepare(agent)
        self._observe(agent)
        self._roles(agent)
        wm = agent.wm
        ph = self._ph
        me = wm.self.uniform_number
        # Two of us on the ball: the lower number plays it.
        for tm in self._mates:
            if tm.uniform_number < me and tm.position.dist(wm.ball.position) < ph.kickR:
                note(agent, "leave")
                Action.turn_to_ball(agent)
                return
        ball = wm.ball.position
        # A ball heading into our goal is cleared on the first touch.
        if self._shot is not None and ball.x() < -ph.half + ph.penLen:
            self._commit = None
            note(agent, "clear", why="shot")
            Action.clear(agent)
            return
        if P["POWER_SHOTS"] and self._continueShot(agent, self._nearestOpp(wm)):
            self._commit = None
            return
        # In their box, a touch that already beats the keeper is taken.
        if ball.x() > ph.half - ph.penLen:
            aimed = self._oneTouchGoal(agent, Vector2D(ph.half, 0.0))
            if aimed is not None:
                self._commit = None
                note(agent, "shoot", x=round(ball.x(), 1), why="box")
                Action.kick_one_step(agent, aimed)
                self._arm(wm, 8, ball.x() + 8.0)
                return
        nearest = self._nearestOpp(wm)
        self._keepPhase = P["RS_KEEP"] and self._phase(
            agent, True, ("kickin", "freekick", "corner", "goalkick"), P["RS_KT"])
        self._rest = (P["REST_KEEP"] and not self._keepPhase
                      and float(wm.self.stamina) < P["REST_ST"] and ball.x() < P["REST_X"])
        if self._rest:
            self._keepPhase = True
        if self._keepPhase:
            self._av = None
        found = self._search(agent, nearest)
        held = self._commitValue(agent, nearest)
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
            self._releaseShot(agent, payload, nearest, qn)
            self._arm(wm, 8, ball.x() + 8.0)
            return
        if kind == "dribble":
            self._commit = None
            note(agent, "dribble", x=round(payload.x(), 1), q=qn,
                 p=round(found[3], 2) if found[3] is not None else None)
            Action.dribble(agent, payload)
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
            self._doClear(agent)
            self._arm(wm, 12, ball.x() + 18.0)
            return
        target, arrive = payload
        thru = getattr(self, "_throughCands", {}).get(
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
        Action.kick(agent, target, arrive, accept_late=2)

    def _fallback(self, agent, nearest):
        """No candidate survived: carry it if there is room, else get rid of it."""
        wm = agent.wm
        ph = self._ph
        ball = wm.ball.position
        if ball.x() > ph.half - P["ONE_TOUCH_ZONE"]:
            aimed = self._oneTouchGoal(agent, Vector2D(ph.half, 0.0))
            if aimed is not None:
                note(agent, "shoot", x=round(ball.x(), 1), why="fallback")
                Action.kick_one_step(agent, aimed)
                return
        played = self._toRunner(agent, ball)
        if played is not None:
            target, arrive = played
            self._commit = (wm.cycle + P["COMMIT_CYCLES"], target, arrive)
            note(agent, "pass", x=round(target.x(), 1), n=arrive, why="fallback")
            Action.kick(agent, target, arrive, accept_late=3)
            self._arm(wm, arrive, target.x())
            return
        tired = P["STAMINA_HARD"] and float(wm.self.stamina) < P["HARD_DRIB"]
        if ball.x() > -ph.half + ph.penLen and nearest > 2.5 and not tired:
            dest = self._carryPoint(agent, ball)
            if dest is not None:
                note(agent, "dribble", x=round(dest.x(), 1), why="fallback")
                Action.dribble(agent, dest)
                return
        note(agent, "clear", why="fallback")
        self._doClear(agent)
        self._arm(wm, 12, ball.x() + 15.0)

    def _doClear(self, agent):
        """SAFE_CLEAR: our own wide-and-long clearance in our half (the
        framework clear can send it back to the middle); else Action.clear."""
        ball = agent.wm.ball.position
        if P["SAFE_CLEAR"] and ball.x() < 0.0:
            target = self._clearTarget(agent)
            if target is not None:
                Action.kick_one_step(agent, target)
                return
        Action.clear(agent)

    def _clearTarget(self, agent):
        """Upfield or toward the ball's own touchline, never inward: the
        direction whose flight the opponents reach latest (shared race)."""
        ph = self._ph
        ball = agent.wm.ball.position
        side = 1.0 if ball.y() >= 0.0 else -1.0
        best, bestS = None, -1.0e9
        for ang in P["CLEAR_ANGLES"]:
            th = math.radians(ang * side)
            ux, uy = math.cos(th), math.sin(th)
            px, py = ball.x(), ball.y()
            v = P["CLEAR_SPEED"]
            margin = 99
            for t in range(1, 21):
                px += ux * v
                py += uy * v
                v *= ph.ballDecay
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
            if score > bestS:
                best, bestS = Vector2D(ball.x() + 45.0 * ux, ball.y() + 45.0 * uy), score
        return best

    def _carryPoint(self, agent, ball):
        """The clearest of a few short carries toward goal."""
        ph = self._ph
        base = (Vector2D(ph.half, 0.0) - ball).th().degree()
        best = None
        for off in (0.0, -30.0, 30.0, -60.0, 60.0):
            dest = ball + Vector2D.polar2vector(4.0, base + off)
            if not self._inPitch(dest, 2.0):
                continue
            room = min((self._segmentDist(ball, dest, o.position) for o in self._opps),
                       default=20.0)
            if best is None or room > best[0]:
                best = (room, dest)
        return None if best is None else best[1]


    def _search(self, agent, nearest):
        """Every candidate on one scale. Widen the sample while the budget holds."""
        found = []

        def keep(q, kind, payload, p=None, vOk=None, vBad=None):
            found.append((q, kind, payload, p, vOk, vBad))

        self._shots(agent, keep)
        self._cutback(agent, nearest, keep)
        self._cross(agent, keep)
        self._outlet(agent, nearest, keep)
        self._jobPasses(agent, nearest, keep)
        self._directPasses(agent, nearest, keep)
        self._leadPasses(agent, nearest, keep)
        self._throughBalls(agent, nearest, keep)
        self._push(agent, nearest, keep)
        if P["KNOCK"]:
            self._knockOns(agent, nearest, keep)
        if not (P["STAMINA_HARD"] and float(agent.wm.self.stamina) < P["HARD_DRIB"]):
            self._dribbles(agent, nearest, keep)
        self._basics(agent, nearest, keep)
        room = (agent.budget.decision_remaining_ms > 45
                and agent.budget.remaining_ms > 600)
        if room and (P["RING_ALWAYS"] or max((c[0] for c in found), default=-9.0) < 0.55):
            self._ringPasses(agent, nearest, keep)
        if agent.budget.decision_remaining_ms > 40:
            order = sorted(range(len(found)), key=lambda i: -found[i][0])
            for i in order[:5]:
                found[i] = self._withNext(agent, found[i])
        if not found:
            return None
        # A slow ball under pressure: only a shot this touch can deliver.
        oppReach = self._est["opp"]
        if self._ballVec(agent).x() < 0.15 and (nearest < 2.0 or oppReach <= 3):
            found = [c for c in found
                     if c[1] != "shoot" or isinstance(c[2], tuple)
                     or self._oneTouchGoal(agent, c[2]) is not None]
        if not found:
            return None
        found.sort(key=lambda c: -c[0])
        return found[0]

    def _shots(self, agent, keep):
        if P["POWER_SHOTS"]:
            return self._shots2(agent, keep)
        wm = agent.wm
        ph = self._ph
        ball = wm.ball.position
        if ball.x() < ph.half - P["SHOT_ZONE"]:
            return
        post = ph.goalHalf - 0.85
        gk = self._gk
        opps = _field(wm.opponents)
        for f in (1.0, -1.0, 0.55, -0.55, 0.0, 0.25, -0.25):
            if agent.budget.decision_remaining_ms < 25:
                return
            target = Vector2D(ph.half, post * f)
            if any(self._segmentDist(ball, target, tm.position) < 0.95 for tm in self._mates):
                continue
            late = self._shotLate(agent, ball, target, gk, opps)
            if late is None:
                continue
            p = self._pShot(late, ball.dist(target), abs(ball.y()) > ph.width * 0.4)
            vBad = self._vLose(agent, target)
            keep(self._q(agent, p, 1.0, vBad), "shoot", target, p, 1.0, vBad)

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
        rate = self._kickRate(agent)
        vel = self._ballVec(agent)
        # Cycles before anyone of theirs can be within tackle reach of the ball.
        chal = min((self._cycles(o.position, o.velocity, ball, ph.tackleD - 0.4,
                                 body=o.body_direction, limit=6) for o in self._opps),
                   default=99)
        lim = ph.goalHalf - P["SHOT_POST_IN"]
        n = max(2, int(P["SHOT_N"]))
        for k in range(n):
            if agent.budget.decision_remaining_ms < 25:
                return
            y = -lim + 2.0 * lim * k / (n - 1)
            aim = Vector2D(ph.half, y)
            if any(self._segmentDist(ball, aim, tm.position) < 0.95 for tm in self._mates):
                continue
            ang = (aim - ball).th().degree()
            one = Tools.calc_max_velocity(AngleDeg(ang), rate, vel, sp).r() if rate > 0.0 else 0.0
            opts = []
            if one >= P["SHOT_MIN_SPEED"]:
                opts.append((one, 0, "one"))
            delay = 1 if one >= 1.5 else 2
            if chal > delay + 1 and P["POWER_SPEED"] > one + 0.3:
                opts.append((P["POWER_SPEED"], delay, "power"))
            for speed, d, kind in opts:
                p = self._goalP(ball, ang, speed, d, gk, field)
                if p <= 0.0:
                    continue
                vBad = self._vLose(agent, aim)
                keep(self._q(agent, p, 1.0, vBad), "shoot", (aim, kind, d), p, 1.0, vBad)

    def _goalP(self, ball, ang, speed, delay, gk, field):
        """P(goal) of a shot leaving `ball` along `ang` at `speed` after
        `delay` cycles: 0 if a field player reaches the path first; else
        a table of how many cycles the keeper is late (anywhere along the
        path inside the box, or at the goal line), shrunk with distance."""
        ph = self._ph
        decay = ph.ballDecay
        px, py = ball.x(), ball.y()
        vx = speed * math.cos(math.radians(ang))
        vy = speed * math.sin(math.radians(ang))
        penX = ph.half - ph.penLen
        margin = 99.0
        yLine = None
        blocked = False
        for n in range(1, 40):
            px += vx
            py += vy
            vx *= decay
            vy *= decay
            t = n + delay
            if px >= ph.half:
                back = (px - ph.half) / max(1e-6, vx / decay)
                yLine = py - (vy / decay) * back
                if abs(yLine) > ph.goalHalf - 0.15:
                    return 0.0
                if gk is not None:
                    need = self._cycles(gk.position, gk.velocity, Vector2D(ph.half - 0.3, yLine),
                                        ph.catchR, body=gk.body_direction, limit=t + 6)
                    margin = min(margin, need - t)
                break
            if abs(py) > ph.width or math.hypot(vx, vy) < 0.3:
                return 0.0
            pt = Vector2D(px, py)
            if n >= 2 and not blocked and self._someoneThere(field, pt, t, 0.9):
                blocked = True
            if gk is not None and px > penX and abs(py) < ph.penHalf:
                need = self._cycles(gk.position, gk.velocity, pt, ph.catchR,
                                    body=gk.body_direction, limit=t + 2)
                margin = min(margin, need - t)
        self._lastMargin = margin
        if yLine is None:
            return 0.0
        if margin < 0:
            return P["P_GOAL_SAVED"]
        tab = P["P_GOAL_TABLE"]
        p = tab[min(int(margin), len(tab) - 1)]
        if blocked:
            p *= P["SHOT_BLOCKED_P"]
        dist = ball.dist(Vector2D(ph.half, yLine))
        if dist > P["SHOT_FAR"]:
            p *= max(0.2, 1.0 - P["SHOT_FAR_SLOPE"] * (dist - P["SHOT_FAR"]))
        return p

    def _shotLate(self, agent, ball, target, gk, opps):
        """Cycles the keeper is still short at the goal line. None if saved or blocked."""
        ph = self._ph
        sp = agent.server_params
        dist = ball.dist(target)
        if dist < 1.0 or dist > P["SHOT_RANGE"]:
            return None
        ang = (target - ball).th().degree()
        # One touch: the speed this kick_rate can really give the ball.
        got = Tools.calc_max_velocity(AngleDeg(ang), self._kickRate(agent),
                                      self._ballVec(agent), sp)
        speed = got.r()
        if speed <= 0.4:
            return None
        post = ph.goalHalf - 0.35
        decay = ph.ballDecay
        pos = ball
        vel = Vector2D.polar2vector(speed, ang)
        penX = ph.half - ph.penLen
        for n in range(1, 28):
            step = vel
            pos = pos + step
            vel = Vector2D(step.x() * decay, step.y() * decay)
            if pos.x() >= ph.half:
                if step.x() <= 0.05:
                    return None
                back = (pos.x() - ph.half) / step.x()
                yLine = pos.y() - step.y() * back
                if abs(yLine) > post:
                    return None
                if gk is None:
                    return 3.0
                need = self._cycles(gk.position, gk.velocity, Vector2D(ph.half - 0.4, yLine),
                                    ph.catchR * 0.9, body=gk.body_direction, limit=n + 8)
                return (need - n) if need >= n else None
            if abs(pos.y()) > ph.width:
                return None
            if n > 2 and self._someoneThere(opps, pos, n - 1, 0.8):
                return None
            if gk is not None and pos.x() > penX and abs(pos.y()) < ph.penHalf:
                # A keeper on the far side does not veto an early point on this
                # path; the goal-line check above still applies.
                far = (abs(gk.position.y()) > 3.5
                       and abs(gk.position.y() - pos.y()) > 5.0)
                if not far and self._cycles(gk.position, gk.velocity, pos, ph.catchR * 1.1,
                                            body=gk.body_direction, limit=n + 2) <= n:
                    return None
        return None

    def _oneTouchGoal(self, agent, target):
        """A point to kick at so that THIS touch crosses the goal line inside
        the posts, unblocked. None if no angle does."""
        rate = self._kickRate(agent)
        if rate <= 0.0:
            return None
        ph = self._ph
        sp = agent.server_params
        ball = agent.wm.ball.position
        vel = self._ballVec(agent)
        decay = ph.ballDecay
        post = ph.goalHalf - 0.8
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
            yLine = ball.y() + got.y() * need / (1.0 - decay)
            if abs(yLine) > post:
                continue
            cycles = math.ceil(math.log(max(1e-6, 1.0 - need)) / math.log(decay))
            if cycles > 10 or self._shotBlocked(ball, got, decay, cycles):
                continue
            gk = self._gk
            if gk is not None and self._cycles(
                    gk.position, gk.velocity, Vector2D(ph.half - 0.4, yLine),
                    ph.catchR * 0.9, body=gk.body_direction, limit=cycles + 2) <= cycles:
                continue                      # the keeper gets there first
            score = vx - 0.01 * abs(yLine)
            if best is None or score > best[0]:
                best = (score, aim + deg)
        if best is None:
            return None
        return ball + Vector2D.polar2vector(12.0, best[1])

    def _shotBlocked(self, ball, vel, decay, cycles):
        opps = [o for o in self._opps if not o.is_goalie]
        pos, step = ball, vel
        for i in range(1, min(int(cycles), 6) + 1):
            pos = pos + step
            step = Vector2D(step.x() * decay, step.y() * decay)
            if self._someoneThere(opps, pos, i, 1.0):
                return True
        return False

    def _oneTouchNudge(self, agent, target):
        """The reachable touch that gets furthest toward the goal."""
        rate = self._kickRate(agent)
        if rate <= 0.0:
            return None
        ph = self._ph
        ball = agent.wm.ball.position
        vel = self._ballVec(agent)
        decay = ph.ballDecay
        aim = (target - ball).th().degree()
        best = None
        for deg in range(-80, 81, 5):
            got = Tools.calc_max_velocity(AngleDeg(aim + deg), rate, vel, agent.server_params)
            if got.x() < 0.25:
                continue
            yEnd = ball.y() + got.y() / (1.0 - decay)
            if abs(yEnd) > ph.width - 1.0:
                continue
            score = ball.x() + got.x() / (1.0 - decay) - 0.15 * abs(yEnd)
            if best is None or score > best[0]:
                best = (score, aim + deg)
        if best is None:
            return None
        return ball + Vector2D.polar2vector(12.0, best[1])

    def _releaseShot(self, agent, target, nearest, qn):
        """Put the shot through the posts on this touch when the kick can."""
        if isinstance(target, tuple):
            return self._releaseShot2(agent, target, nearest, qn)
        ball = agent.wm.ball.position
        aimed = self._oneTouchGoal(agent, target)
        if aimed is not None:
            note(agent, "shoot", x=round(ball.x(), 1), q=qn,
                 ang=round((aimed - ball).th().degree(), 0))
            Action.kick_one_step(agent, aimed)
            return
        vel = self._ballVec(agent)
        dx, dy = target.x() - ball.x(), target.y() - ball.y()
        dist = math.hypot(dx, dy) or 1.0
        along = (vel.x() * dx + vel.y() * dy) / dist
        perp = math.sqrt(max(0.0, vel.r2() - along * along))
        if perp > 0.8:
            nudge = self._oneTouchNudge(agent, target)
            if nudge is not None:
                note(agent, "shoot", x=round(ball.x(), 1), q=qn, why="nudge")
                Action.kick_one_step(agent, nudge)
                return
        note(agent, "shoot", x=round(ball.x(), 1), q=qn, why="kick")
        if nearest < 2.0:
            Action.kick_one_step(agent, target)
        else:
            Action.kick(agent, target, 1, accept_late=1)

    def _powerArrive(self, dist):
        """arrive_in whose launch speed is just under POWER_SPEED."""
        for n in range(1, 40):
            s = self._launch(dist, n)
            if s is not None and s <= P["POWER_SPEED"]:
                return n
        return 1

    def _releaseShot2(self, agent, payload, nearest, qn):
        aim, kind, delay = payload
        wm = agent.wm
        ball = wm.ball.position
        if kind == "one" or nearest < 1.0:
            note(agent, "shoot", x=round(ball.x(), 1), y=round(aim.y(), 1), q=qn, kind="one")
            Action.kick_one_step(agent, aim)
            self._shotCommit = None
            return
        n = self._powerArrive(ball.dist(aim))
        note(agent, "shoot", x=round(ball.x(), 1), y=round(aim.y(), 1), q=qn, kind="power", n=n)
        self._shotCommit = (wm.cycle + delay + 1, aim, n)
        Action.kick(agent, aim, n, accept_late=1)

    def _continueShot(self, agent, nearest):
        """A power shot already being prepared is finished, not re-decided."""
        sc = getattr(self, "_shotCommit", None)
        wm = agent.wm
        if sc is None or wm.cycle > sc[0]:
            self._shotCommit = None
            return False
        until, aim, n = sc
        if nearest < 1.0:
            note(agent, "shoot-now", x=round(wm.ball.position.x(), 1))
            Action.kick_one_step(agent, aim)
            self._shotCommit = None
            return True
        note(agent, "shoot-hold", x=round(wm.ball.position.x(), 1))
        Action.kick(agent, aim, n, accept_late=1)
        return True

    def _directPasses(self, agent, nearest, keep):
        for tm in self._mates:
            if agent.budget.decision_remaining_ms < 25:
                return
            self._scorePass(agent, tm, tm.position, nearest, keep, lead=False)

    def _leadPasses(self, agent, nearest, keep):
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
                self._scorePass(agent, tm, point, nearest, keep, lead=True)

    def _throughBalls(self, agent, nearest, keep):
        """Balls into the space behind their last outfield line. For each
        onside, unmarked runner near the line: a few directions x speeds;
        simulate the whole ball path, take the first cycle the runner can
        reach it vs the first cycle any opponent can (keeper with his catch
        radius in the box). Kept only if the runner wins it behind the line."""
        self._throughCands = {}
        if not P["BEHIND"]:
            return
        wm = agent.wm
        ph = self._ph
        ball = wm.ball.position
        line = self._line(agent)
        if line > ph.half - 10.0 or agent.budget.decision_remaining_ms < 40:
            return
        bx, by = _xy(ball)
        penX = ph.half - ph.penLen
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
                    path = ballPath(ph, bx, by, vx, vy, 40)
                    if len(path) < 4:
                        continue
                    tr = interceptTime(ph, rx0, ry0, rvx, rvy, rbody, path, ph.kickR)
                    if tr < 2 or tr >= len(path):
                        continue
                    px, py = path[tr]
                    if px < line + P["BEHIND_MIN_GAIN"]:
                        continue
                    to = 99.0
                    for o in self._opps:
                        ox, oy = _xy(o.position)
                        ovx, ovy = _xy(o.velocity)
                        buf = ph.kickR
                        if o.is_goalie:
                            buf = ph.catchR
                        to = min(to, interceptTime(ph, ox, oy, ovx, ovy,
                                                    float(o.body_direction), path[:tr + 4], buf))
                    margin = to - tr
                    if margin < P["MARGIN_HARD"]:
                        continue
                    target = Vector2D(px, py)
                    if not self._inPitch(target, 1.0):
                        continue
                    p = self._pMargin(margin)
                    space = min((o.position.dist(target) for o in self._opps), default=P["SPACE_CAP"])
                    vOk = self._vHave(agent, target) + min(space, P["SPACE_CAP"]) * P["W_SPACE"]
                    vBad = self._vLose(agent, target)
                    self._throughCands[(round(px, 2), round(py, 2), tr)] = p
                    keep(self._q(agent, p, vOk, vBad), "pass", (target, tr), p, vOk, vBad)

    def _ringPasses(self, agent, nearest, keep):
        goal = Vector2D(self._ph.half, 0.0)
        for tm in self._mates:
            if agent.budget.decision_remaining_ms < 30:
                return
            facing = (goal - tm.position).th().degree()
            for point in Tools.points_around(tm.position, P["RING_R"], int(P["RING_N"]),
                                             start_deg=facing):
                self._scorePass(agent, tm, point, nearest, keep, lead=False)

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
        self._scorePass(agent, tm, Vector2D(x, y), nearest, keep, lead=True)

    def _jobPasses(self, agent, nearest, keep):
        """Kick to the point a runner is already going to (or part way there)."""
        plan = self._plan
        if not plan:
            return
        ball = agent.wm.ball.position
        for unum, (name, point) in plan["jobs"].items():
            if name not in ("run", "link") or agent.budget.decision_remaining_ms < 25:
                continue
            tm = next((p for p in self._mates if p.uniform_number == unum), None)
            if tm is None:
                continue
            self._scorePass(agent, tm, point, nearest, keep, lead=True)
            if name != "run":
                continue
            for frac in (0.4, 0.7):
                x = tm.position.x() + frac * (point.x() - tm.position.x())
                y = tm.position.y() + frac * (point.y() - tm.position.y())
                if x >= ball.x() + 4.0:
                    self._scorePass(agent, tm, Vector2D(x, y), nearest, keep, lead=True)

    def _cutback(self, agent, nearest, keep):
        """From the byline area, roll the ball back toward the penalty spot."""
        ph = self._ph
        ball = agent.wm.ball.position
        if abs(ball.y()) < 12.0 or ball.x() < ph.half - 22.0 or not self._mates:
            return
        spot = Vector2D(max(ph.half - 18.0, min(ball.x() - 2.0, ph.half - 14.0)), 0.0)
        tm = min(self._mates, key=lambda p: p.position.dist(spot))
        self._scorePass(agent, tm, spot, nearest, keep, lead=True)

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
            if not self._inPitch(target, 1.0) or target.x() < ball.x() - 2.0:
                continue
            dist = ball.dist(target)
            if dist < 8.0 or dist > 40.0:
                continue
            mateD = min(tm.position.dist(target) for tm in self._mates)
            oppD = min((o.position.dist(target) for o in opps), default=30.0)
            if mateD > 22.0 or self._offsideRisk(wm, ball, target):
                continue
            arrive = self._minBallCycles(dist)
            if arrive is None or self._laneTaken(ball, target):
                continue
            margin = self._raceMargin(agent, ball, target, arrive)
            if margin < self._marginFloor(agent, ball) or self._keeperPass(agent, ball, target):
                continue
            vOk = self._vHave(agent, target) + min(oppD - mateD, 8.0) * 0.015
            vBad = self._vLose(agent, target)
            p = self._pMargin(margin)
            keep(self._q(agent, p, vOk, vBad), "pass", (target, arrive), p, vOk, vBad)

    def _knockOns(self, agent, nearest, keep):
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
        rate = self._kickRate(agent)
        if rate <= 0.0:
            return
        sp = agent.server_params
        bvel = self._ballVec(agent)
        bx, by = _xy(ball)
        me = wm.self
        mx, my = _xy(me.position)
        mvx, mvy = _xy(me.velocity)
        # During the kick cycle I cannot dash: I drift on my velocity.
        sx, sy = mx + mvx, my + mvy
        svx, svy = mvx * ph.decay, mvy * ph.decay
        body = float(me.body_direction)
        aimY = max(-ph.goalHalf, min(ph.goalHalf, by))
        aim = Vector2D(ph.half - P["KNOCK_AIM_X"], 0.0) if abs(by) > ph.goalHalf else Vector2D(ph.half, aimY)
        if aim.x() <= bx + 2.0:
            aim = Vector2D(ph.half, aimY)
        base = (aim - ball).th().degree()
        for off in P["KNOCK_DIRS"]:
            ang = base + off
            if abs(_wrap(ang)) > 80.0:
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
                path = ballPath(ph, bx, by, vx, vy, 40)
                if len(path) < 5:
                    continue
                tr = 1 + interceptTime(ph, sx, sy, svx, svy, body, path[1:], ph.kickR * 0.8)
                if tr < 3 or tr >= len(path):
                    continue
                px, py = path[tr]
                gained = px - bx
                if gained < P["KNOCK_MIN_GAIN"]:
                    continue
                target = Vector2D(px, py)
                if not self._inPitch(target, 2.0) or self._keeperPass(agent, ball, target):
                    continue
                to = 99.0
                for o in self._opps:
                    ox, oy = _xy(o.position)
                    ovx, ovy = _xy(o.velocity)
                    buf = ph.catchR if o.is_goalie else P["KNOCK_OPP_BUF"]
                    to = min(to, interceptTime(ph, ox, oy, ovx, ovy, float(o.body_direction),
                                                path[:tr + 3], buf))
                margin = to - tr
                if margin < P["MARGIN_HARD"]:
                    continue
                p = self._pMargin(margin)
                vOk = (self._vHave(agent, target)
                        + max(0.0, gained) * (P["W_GAIN"] + P["KNOCK_BONUS"]))
                vBad = self._vLose(agent, target)
                keep(self._q(agent, p, vOk, vBad), "knock", (target, tr), p, vOk, vBad)

    def _pushRun(self, agent, nearest, keep):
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
                if not self._inPitch(target, 2.0) or target.x() < ball.x() + 4.0:
                    continue
                if self._keeperPass(agent, ball, target):
                    continue
                mine = self._cycles(me.position, me.velocity, target, 0.6,
                                    body=me.body_direction, limit=30)
                fastest = self._minBallCycles(dist)
                if fastest is None:
                    continue
                arrive = max(fastest, int(math.ceil(mine)))
                if self._launch(dist, arrive) is None:
                    continue
                margin = self._raceMargin(agent, ball, target, arrive)
                if margin < self._marginFloor(agent, ball):
                    continue
                vOk = self._vHave(agent, target)
                vBad = self._vLose(agent, target)
                p = self._pMargin(margin)
                keep(self._q(agent, p, vOk, vBad), "pass", (target, arrive), p, vOk, vBad)

    def _push(self, agent, nearest, keep):
        """Knock the ball into space ahead of ourselves."""
        if P["PUSH_RUN"]:
            self._pushRun(agent, nearest, keep)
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
            if not self._inPitch(target, 1.5) or target.x() < ball.x() + 2.0:
                continue
            if self._laneTaken(ball, target):
                continue
            arrive = self._minBallCycles(ball.dist(target))
            mine = self._cycles(me.position, me.velocity, target, 0.5,
                                body=me.body_direction, limit=20)
            if arrive is None or mine > arrive + 1:
                continue
            margin = self._raceMargin(agent, ball, target, arrive)
            if margin < self._marginFloor(agent, ball):
                continue
            vOk = self._vHave(agent, target)
            vBad = self._vLose(agent, target)
            p = self._pMargin(margin)
            keep(self._q(agent, p, vOk, vBad), "pass", (target, arrive), p, vOk, vBad)

    def _dribbles(self, agent, nearest, keep):
        """Carries toward goal (and, under pressure, away from the presser)."""
        self._dribx = set()
        if nearest < P["DRIB_MIN_OPP"] and not P["SOFT_SEARCH"]:
            return
        wm = agent.wm
        ph = self._ph
        ball = wm.ball.position
        if ball.x() < -ph.half + ph.penLen:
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
                if not self._inPitch(target, 2.0):
                    continue
                if (P["SELF_OFFSIDE_CAP"] and target.x() > wm.offside_line_x - 0.8
                        and ball.x() > 0.0):
                    target = Vector2D(min(target.x(), wm.offside_line_x - 1.0), target.y())
                lane = min((self._segmentDist(ball, target, o.position) for o in self._opps),
                           default=25.0)
                end = min((o.position.dist(target) for o in self._opps), default=25.0)
                room = min(lane, end)
                gained = target.x() - ball.x()
                zb = self._zone(ball.x())
                baseP = (self._calP("dribble", zb, P["P_DRIB_ZONE"][zb]) if P["CALIBRATED"]
                          else P["P_DRIB_BASE"])
                if room < P["DRIB_CLEAR"]:
                    if not P["SOFT_SEARCH"]:
                        continue
                    p = P["P_DRIB_TIGHT"] + (baseP - P["P_DRIB_TIGHT"]) * max(
                        0.0, room) / P["DRIB_CLEAR"]
                elif P["CALIBRATED"]:
                    p = baseP
                else:
                    # Once the lane is clear a dribble is usually kept, so P starts
                    # high and rises slowly with the room around it.
                    p = min(P["P_DRIB_MAX"], P["P_DRIB_BASE"]
                            + P["P_DRIB_SLOPE"] * (room - P["DRIB_CLEAR"]))
                if gained < 0.8 and not (P["SOFT_SEARCH"] and nearest < P["PRESSED"]):
                    continue
                if (P["DRIB_TACKLE_SAFE"] and ball.x() > P["DTS_X"]
                        and self._dribExposed(ball, target, length)):
                    if P["DTS_LEARN"]:
                        # Exposed dribbles keep their own online posterior
                        # (prior: the zone table x DRIB_EXPOSED_F), so a team
                        # that does not tackle soon lifts the penalty.
                        prior = P["P_DRIB_ZONE"][zb] * P["DRIB_EXPOSED_F"]
                        px = self._calP("dribx", zb, prior)
                        p = min(0.97, p * px / max(0.05, baseP))
                        self._dribx.add((round(target.x(), 2), round(target.y(), 2)))
                    else:
                        p *= P["DRIB_EXPOSED_F"]
                vOk = self._vHave(agent, target) + max(0.0, gained) * P["W_GAIN"]
                vBad = self._vLose(agent, target)
                keep(self._q(agent, p, vOk, vBad), "dribble", target, p, vOk, vBad)

    def _dribExposed(self, ball, target, length):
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
            inBox = ball.x() < -ph.half + ph.penLen and abs(ball.y()) < ph.penHalf
            # A hold in our box is a kick the keeper may then catch: back-pass.
            # In our third a hold only waits; it is allowed while nobody is close.
            holdOk = not (inBox and P["NO_BOX_HOLD"])
            if self._zone(ball.x()) == 0 and nearest < P["HOLD_OWN_MIN_D"]:
                holdOk = False
            if holdOk:
                # Hold: shield one cycle; P falls as the nearest opponent closes.
                p = max(P["P_HOLD_MIN"], min(P["P_HOLD_MAX"], P["P_HOLD_PER_M"] * nearest))
                if P["CALIBRATED"]:
                    zb = self._zone(ball.x())
                    p = min(p / P["P_HOLD_MAX"], 1.0) * self._calP("hold", zb, P["P_HOLD_ZONE"][zb])
                vOk = self._vHave(agent, ball) * P["HOLD_V"]
                vBad = self._vLose(agent, ball)
                keep(self._q(agent, p, vOk, vBad), "hold", None, p, vOk, vBad)
            # Clear: we rarely keep it (about one time in six), but it moves the
            # turnover upfield, which is worth it only near our goal.
            if ball.x() < P["CLEAR_MAX_X"]:
                spot = Vector2D(min(ph.half - 6.0, ball.x() + P["CLEAR_LEN"]),
                                20.0 if ball.y() >= 0.0 else -20.0)
                p = P["P_CLEAR"]
                vOk = self._vHave(agent, spot)
                vBad = self._vLose(agent, spot)
                keep(self._q(agent, p, vOk, vBad), "clear", None, p, vOk, vBad)
            return
        # Under pressure in our third, a clearance is a candidate like any other.
        if nearest < 1.7 and ball.x() < -ph.half / 3.0:
            spot = Vector2D(min(ph.half - 6.0, ball.x() + 20.0),
                            20.0 if ball.y() >= 0.0 else -20.0)
            p = 0.42
            vOk = self._vHave(agent, spot)
            vBad = self._vLose(agent, spot)
            keep(self._q(agent, p, vOk, vBad), "clear", None, p, vOk, vBad)
        # Nobody near: holding keeps the ball while support arrives.
        if nearest > 7.0 and 0.0 < ball.x() < 18.0:
            p = 0.9 if nearest > 10.0 else 0.75
            vOk = self._vHave(agent, ball) * 0.98
            vBad = self._vLose(agent, ball)
            keep(self._q(agent, p, vOk, vBad), "hold", None, p, vOk, vBad)

    def _scorePass(self, agent, tm, target, nearest, keep, lead):
        if self._marked(tm.uniform_number):
            return                              # he would be called offside
        wm = agent.wm
        ph = self._ph
        ball = wm.ball.position
        if not self._inPitch(target, 1.4) or self._keeperPass(agent, ball, target):
            return
        dist = ball.dist(target)
        wing = ball.x() > ph.half - 24.0 and abs(target.y()) + 8.0 < abs(ball.y())
        if dist < P["PASS_MIN"] or dist > (P["PASS_MAX_WING"] if wing else P["PASS_MAX"]):
            return
        if target.x() < -ph.half + ph.penLen + 2.0 or target.x() < ball.x() - 12.0:
            return
        if (target.x() < ball.x() - 0.5 and ball.x() > P["BACK_LINE_X"]
                and not getattr(self, "_keepPhase", False)):
            return
        progress = target.x() - ball.x()
        inside = abs(ball.y()) - abs(target.y())
        # A short pass that gains nothing is kept only when pressed or cutting inside.
        if (progress < P["PASS_MIN_GAIN"] and nearest > P["PRESSED"]
                and inside < P["CUT_INSIDE"] and ball.x() > -ph.half + ph.penLen):
            return
        if not self._onside(tm, ball, wm.offside_line_x):
            return
        if lead and tm.position.x() > wm.offside_line_x - 0.6 and tm.position.x() > 1.0:
            return
        if not lead and target.x() > wm.offside_line_x - 0.4 and tm.position.x() > ball.x():
            return
        if self._offsideRisk(wm, ball, target):
            return
        if self._laneTaken(ball, target):
            return
        mateC = self._cycles(tm.position, tm.velocity, target, P["RECV_BUF"],
                              body=tm.body_direction, limit=28)
        arrive = self._arrive(dist, mateC)
        if arrive is None:
            return
        margin = self._raceMargin(agent, ball, target, arrive)
        if margin < self._marginFloor(agent, ball):
            return
        if (P["NO_INWARD_OWN"] and ball.x() < P["INWARD_X"] and target.x() < -20.0
                and abs(ball.y()) - abs(target.y()) > P["INWARD_DY"]
                and margin < P["INWARD_SAFE"]):
            return                              # never across the face of our goal
        space = min((o.position.dist(target) for o in self._opps), default=P["SPACE_CAP"])
        vOk = (self._vHave(agent, target) + min(space, P["SPACE_CAP"]) * P["W_SPACE"]
                + max(0.0, progress) * P["W_GAIN"])
        vBad = self._vLose(agent, target)
        p = self._pMargin(margin)
        keep(self._q(agent, p, vOk, vBad), "pass", (target, arrive), p, vOk, vBad)


    def _arrive(self, dist, mateC):
        """Fastest kick the receiver can meet whose speed at the point he can still stop."""
        ph = self._ph
        for n in range(max(1, int(mateC) - 1), 30):
            speed = self._launch(dist, n)
            if speed is not None and speed * (ph.ballDecay ** n) <= P["STOP_SPEED"]:
                return n
        return None

    def _raceMargin(self, agent, ball, target, arrive):
        """Cycles the fastest opponent is late along the flight. Negative if he wins."""
        ph = self._ph
        speed = self._launch(ball.dist(target), arrive)
        if speed is None:
            return -99
        vel = Vector2D.polar2vector(speed, (target - ball).th().degree())
        decay = ph.ballDecay
        pos = ball
        penX = ph.half - ph.penLen
        worst = 99
        for t in range(1, arrive + 1):
            pos = pos + vel
            vel = Vector2D(vel.x() * decay, vel.y() * decay)
            for opp in self._opps:
                buf = P["OPP_BUF"]
                if opp.is_goalie and pos.x() > penX and abs(pos.y()) < ph.penHalf:
                    buf = P["KEEPER_BUF"]
                cyc = self._cycles(opp.position, opp.velocity, pos, buf,
                                   body=opp.body_direction, limit=t + 8)
                worst = min(worst, cyc - t)
                if worst < 0:
                    return worst
        return worst

    def _commitValue(self, agent, nearest):
        """The kick already in progress, or None when it should be re-decided."""
        commit = self._commit
        wm = agent.wm
        if commit is None or wm.cycle > commit[0] or nearest < 1.4:
            return None
        target, arrive = commit[1], commit[2]
        through = len(commit) > 3 and commit[3] == "through"
        why = self._commitProblem(agent, target, arrive, through)
        if why is not None:
            self._commit = None
            note(agent, "pass-drop", x=round(target.x(), 1), why=why)
            return None
        if through:
            p = commit[4]
        else:
            margin = self._raceMargin(agent, wm.ball.position, target, arrive)
            p = self._pMargin(margin)
        vOk = self._vHave(agent, target)
        vBad = self._vLose(agent, target)
        bonus = P["COMMIT"]
        if target.x() > wm.ball.position.x() + 6.0:
            bonus += P["COMMIT_FWD"]
        return (self._q(agent, p, vOk, vBad) + bonus, "pass", (target, arrive), p, vOk, vBad)

    def _commitProblem(self, agent, target, arrive, through=False):
        wm = agent.wm
        ball = wm.ball.position
        if not self._inPitch(target, 1.0):
            return "pitch"
        if self._keeperPass(agent, ball, target):
            return "keeper"
        if through:
            return None                 # judged on the full-path race when chosen
        if self._offsideRisk(wm, ball, target, wm.self.position.dist(target)):
            return "offside"
        if self._raceMargin(agent, ball, target, arrive) < 0:
            return "race"
        if self._laneTaken(ball, target):
            return "lane"
        return None

    def _withNext(self, agent, cand):
        q, kind, payload, p, vOk, vBad = cand
        if kind not in ("pass", "dribble", "knock") or p is None or vOk is None:
            return cand
        target = payload[0] if kind in ("pass", "knock") else payload
        extra = self._nextValue(agent, target)
        if extra <= 0.0:
            return cand
        v2 = vOk + extra
        return (self._q(agent, p, v2, vBad), kind, payload, p, v2, vBad)

    def _nextValue(self, agent, target):
        """What the receiver can do next, discounted. Distance checks only."""
        if agent.budget.decision_remaining_ms < 25:
            return 0.0
        nearest = min((o.position.dist(target) for o in self._opps), default=20.0)
        pressure = min(1.0, max(0.0, (6.0 - nearest) / 6.0))
        best = 0.20 if self._finishFrom(agent, target) else 0.0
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

    def _finishFrom(self, agent, origin):
        """Whether a shot from `origin` beats the keeper to a post."""
        ph = self._ph
        if origin.x() < ph.half - 18.0 or abs(origin.y()) > 14.0:
            return False
        gk = self._gk
        for y in (ph.goalHalf - 1.0, -(ph.goalHalf - 1.0)):
            target = Vector2D(ph.half, y)
            dist = origin.dist(target)
            if dist > 22.0 or dist < 1.0:
                continue
            cycles = self._minBallCycles(dist)
            if cycles is None:
                continue
            if gk is None:
                return cycles <= 12
            need = self._cycles(gk.position, gk.velocity, Vector2D(ph.half - 0.4, y),
                                ph.catchR, body=gk.body_direction, limit=cycles + 4)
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
        if getattr(self, "_keepPhase", False):
            a *= P["REST_AV"] if getattr(self, "_rest", False) else P["RS_AV"]
        self._av = (wm.cycle, a)
        return a

    def _q(self, agent, p, vOk, vBad):
        p = max(0.0, min(1.0, p))
        return p * vOk + (1.0 - p) * self._aversion(agent.wm) * vBad

    def _vHave(self, agent, p):
        ph = self._ph
        x = max(-ph.half, min(ph.half, p.x()))
        if P["VALUE"] == "possession":   # "hybrid" uses the territory value here
            central = max(0.0, 1.0 - abs(p.y()) / ph.width)
            central *= max(0.0, (x - ph.half * 0.35) / (ph.half * 0.65))
            finish = P["V_FINISH"] if x > ph.half - 18.0 and self._finishFrom(agent, p) else 0.0
            return (P["V_TERR"] * (x + ph.half) / (2.0 * ph.half)
                    + P["V_CENTRAL"] * central + finish)
        progress = (x + ph.half) / (2.0 * ph.half)
        central = max(0.0, 1.0 - abs(p.y()) / ph.width)
        central *= max(0.0, (x - ph.half * 0.35) / (ph.half * 0.65))
        finish = P["V_FINISH"] if x > ph.half - 18.0 and self._finishFrom(agent, p) else 0.0
        if P["XG_VALUE"]:
            terr = P["V_BASE"] + P["V_PROGRESS"] * progress
            return max(min(terr, P["T_CAP"]), P["XG_GAMMA"] * self._xg(p))
        v = P["V_BASE"] + P["V_PROGRESS"] * progress + P["V_CENTRAL"] * central + finish
        # A state can never be worth more than the goal it leads to: cap it,
        # so that a good shot beats keeping the ball at the same spot.
        return min(v, P["V_HAVE_CAP"])

    def _ballCycles(self, dist, speed):
        """Cycles for a ball kicked at `speed` to travel `dist` (inf if never)."""
        ph = self._ph
        arg = 1.0 - dist * (1.0 - ph.ballDecay) / max(1e-6, speed)
        if arg <= 0.0:
            return 99
        return math.ceil(math.log(arg) / math.log(ph.ballDecay))

    def _xg(self, p):
        """Expected goals of a power shot from p: travel time to the better
        post vs the time the keeper needs to get there, through the same
        margin table as the shot model, halved per defender on the line."""
        ph = self._ph
        if p.x() < ph.half - P["XG_RANGE"]:
            return 0.0
        gk = self._gk
        lim = ph.goalHalf - P["SHOT_POST_IN"]
        best = 0.0
        for ya in (lim, -lim, 0.0):
            aim = Vector2D(ph.half, ya)
            d = p.dist(aim)
            if d > P["SHOT_RANGE"] or d < 0.5:
                continue
            n = self._ballCycles(d, P["POWER_SPEED"])
            if gk is not None:
                gd = gk.position.dist(Vector2D(ph.half - 0.5, ya))
                need = max(0.0, gd - ph.catchR) / P["XG_KEEPER_SPEED"] + P["XG_TURN"]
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
                if self._segmentDist(p, aim, o.position) < 1.2:
                    xg *= P["XG_BLOCK"]
            if d > P["SHOT_FAR"]:
                xg *= max(0.2, 1.0 - P["SHOT_FAR_SLOPE"] * (d - P["SHOT_FAR"]))
            best = max(best, xg)
        return best

    def _vLose(self, agent, p):
        ph = self._ph
        x = max(-ph.half, min(ph.half, p.x()))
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

    def _pMargin(self, margin):
        """P(pass kept) from the race margin: the calibrated table, scaled by
        this player's own pass record in this match (online calibration)."""
        if not P["CALIBRATED"]:
            return self._pFormula(margin)
        p = self._pTable(margin)
        if P["ONLINE_CAL"]:
            f = self._calP("pass", 1, P["P_PASS_PRIOR"]) / P["P_PASS_PRIOR"]
            p = max(P["P_LOST_MIN"], min(0.97, p * f))
        return p

    def _pTable(self, margin):
        m = margin - P["ADJ_MARGIN"] * max(0, self._adj)
        tab = P["P_PASS_TABLE"]
        if m < 0.0:
            return max(P["P_LOST_MIN"], tab[0] + P["P_LOST_SLOPE"] * m)
        i = int(m)
        if i >= len(tab) - 1:
            return tab[-1]
        return tab[i] + (tab[i + 1] - tab[i]) * (m - i)

    def _pFormula(self, margin):
        """The original hand-shaped curve (CALIBRATED = False)."""
        m = margin - P["ADJ_MARGIN"] * max(0, self._adj)
        if m < 0.0:
            if P["SOFT_SEARCH"]:
                return max(P["P_LOST_MIN"], P["P_LOST"] + P["P_LOST_SLOPE"] * m)
            return P["P_LOST"]
        return min(P["P_MIN"] + P["P_SPAN"],
                   P["P_MIN"] + P["P_SPAN"] * (1.0 - math.exp(-P["P_SLOPE"] * m)))

    def _pShot(self, late, dist, wide):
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

    def _marginFloor(self, agent, ball):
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

    def _keeperPass(self, agent, ball, target):
        """A ball back into our box, or near our keeper, risks a back-pass free kick."""
        if target.x() > ball.x() - 0.5:
            return False
        ph = self._ph
        if target.x() < -ph.half + ph.penLen and abs(target.y()) < ph.penHalf:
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

    def _arm(self, wm, arrive, targetX):
        self._track = (wm.cycle, max(1, int(arrive)), targetX,
                       wm.our_team_score, wm.their_team_score)


    def _offBall(self, agent) -> None:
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
            ratio = wm.self.stamina / self._ph.staminaMax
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
                note(agent, "intercept", me=round(plan["reach"], 1), opp=plan["opp"])
                Action.intercept(agent)
                return
        name, point = plan["jobs"].get(me, ("cover", self._defenseTasks(agent, 1)[0][1]))
        if self._marked(me) and P["MARK_RETREAT"]:
            # Marked offside: get back onside and stay off the ball.
            line = self._line(agent)
            if point.x() > line - P["ONSIDE_MARGIN"]:
                point = self._clamp(line - P["ONSIDE_MARGIN"], point.y())
            name = "onside"
        note(agent, name, x=round(point.x(), 1))
        ratio = wm.self.stamina / self._ph.staminaMax
        ball = wm.ball.position
        nearBall = wm.self.position.dist(ball) < 16.0
        urgent = ((name == "run" and ratio > 0.25)
                  or (name == "link" and plan["mode"] == "attack" and ratio > 0.40
                      and point.x() > wm.self.position.x() + 4.0)
                  or (name == "press" and ratio > 0.40 and nearBall)
                  or (name == "cover" and ball.x() < 5.0 and ratio > 0.30)
                  or (name in ("near", "far", "screen", "safety")
                      and ball.x() < -12.0 and ratio > 0.30))
        if (P["RECOVER"] and plan["mode"] == "defend" and ratio > 0.30
                and wm.self.position.x() > ball.x() - 2.0):
            urgent = True                     # caught upfield: get back goal-side
        if name == "press" and plan["mode"] == "defend" and ratio > 0.30:
            urgent = True
        if name.startswith("man") and plan["mode"] == "defend" and ratio > 0.30:
            urgent = True
        if name in ("cbguard", "cbscreen", "p3cover", "p3guard", "p3mark") and plan["mode"] == "defend" and ratio > 0.30:
            urgent = True
        thr = {"cover": 0.4, "far": 0.4, "near": 0.4, "safety": 1.6, "link": 1.4,
               "press": 0.5, "mark1": 0.7, "mark2": 0.7, "sweep": 0.8,
               "cbguard": 0.6, "cbscreen": 0.5, "p3cover": 0.6, "p3guard": 0.6, "p3mark": 0.6}.get(
                   name, 0.6 if name.startswith("man") else 1.3)
        critical = (plan["mode"] == "defend" and ball.x() < -self._ph.half / 3.0
                    and (name == "press" or name.startswith("man")))
        if (P["REST_JOG"] and plan["mode"] == "attack" and name in ("run", "link")
                and ball.x() < P["REST_X"] and float(wm.self.stamina) < P["REST_ST"]
                and (wm.kickable_teammate_existance or wm.self.is_kickable)):
            # Our ball, short of their third, and I am tired: jog and recover.
            if wm.self.position.dist(point) <= thr:
                Action.turn_to_ball(agent)
                return
            sustain = 45.0 * float(getattr(wm.self, "recovery", 1.0) or 1.0)
            Action.go_to_point(agent, point, max_dash_power=sustain, distance_threshold=thr,
                               dodge=self._nearestOpp(wm) < 2.3)
            return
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
        inBox = ball.x() < -ph.half + ph.penLen + 8.0
        contest = loose and chaser[0] <= max(6.0, opp + 5)
        theirBall = bool(wm.kickable_opponent_existance) and not have
        looseDeep = (not have and ball.x() < 8.0
                      and not (ball.x() > -8.0 and chaser[0] + 1 < opp))
        forward = (self._ballVec(agent).x() > 0.2 and not have
                   and not wm.kickable_opponent_existance and ball.x() > -8.0)
        if forward and chaser[0] > opp and (
                P["FWD_FIX"] or (P["KO_FIX"] and self._phase(agent, False, ("kickoff",), P["KO_T"]))):
            forward = False                     # their pass rolling our way is not our attack
        if shot or (looseDeep and not forward):
            attacking = False
        elif forward:
            attacking = True
        else:
            attacking = have or chaser[0] < opp
            if prev is not None and abs(chaser[0] - opp) < 3.0 and ball.x() >= 8.0:
                attacking = prev["mode"] == "attack"
        if P["MODE_SAFE"] and attacking and ball.x() < P["MODE_SAFE_X"]:
            fieldHave = bool(wm.self.is_kickable) or any(
                t.position.dist(ball) < ph.kickR for t in self._mates)
            if wm.kickable_opponent_existance or opp <= 1 or not fieldHave:
                attacking = False               # contested (or only our keeper): keep the marks
        if shot:
            doIntercept = chaser[0] <= 5.0
        elif theirBall and ball.x() < 5.0:
            doIntercept = P["CHASE_THEIR_BALL"]
        else:
            doIntercept = (inBox and loose) or (ball.x() >= -28.0 and contest)
        if (P["KO_PRESS"] and theirBall and not shot
                and self._phase(agent, False, ("kickoff",), P["KO_T"])):
            doIntercept = True                 # go at their kick-off receiver
        if (P["RS_MARK"] and doIntercept and loose and not shot and ball.x() < P["RS_X"]
                and chaser[0] > opp + P["RS_LOST"]
                and self._phase(agent, False, ("kickin", "freekick", "corner", "goalkick"), P["RS_T"])):
            doIntercept = False                # their receiver gets there first: keep the marks
        if (P["BOX_NOCHASE"] and doIntercept and loose and not shot and inBox
                and chaser[0] > opp + P["RS_LOST"]):
            doIntercept = False
        if have:
            doIntercept = False
        outlet = None
        if not attacking and ball.x() >= P["OUTLET_X"]:
            pool = [p for p in squad if p[1] != chaser[1]]
            if pool:
                outlet = max(pool, key=lambda p: (p[2].x(), -p[1]))
                if prev and prev.get("outlet") is not None:
                    oldO = next((p for p in pool if p[1] == prev["outlet"]), None)
                    if oldO is not None and oldO[2].x() >= outlet[2].x() - 3.0:
                        outlet = oldO
        skip = set()
        if doIntercept:
            skip.add(chaser[1])
        # A close race for a free ball: the second-fastest unmarked player goes too.
        second = None
        if (P["SECOND_CHASE"] and doIntercept and loose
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
            jobs[outlet[1]] = ("run", self._runPoint(agent))
        free = [p for p in squad if p[1] not in skip] or squad
        self._chasing = doIntercept            # DEF_P3D: the chaser is the presser
        if attacking:
            jobs.update(self._attackJobs(agent, squad, chaser[1] if doIntercept else None))
        else:
            mapping, _cost = self._assign(free, self._defenseTasks(agent, len(free)),
                                          prev["jobs"] if prev is not None else None)
            jobs.update(mapping)
        plan = {"cycle": wm.cycle, "until": wm.cycle + 3,
                "mode": "attack" if attacking else "defend",
                "chaser": chaser[1], "reach": chaser[0], "opp": opp,
                "intercept": doIntercept, "second": second,
                "outlet": None if outlet is None else outlet[1], "jobs": jobs}
        plan = self._stick(agent, prev, plan, free)
        self._plan = plan
        return plan

    def _attackJobs(self, agent, squad, busy):
        ball = agent.wm.ball.position
        if busy is None:
            busy = min(squad, key=lambda p: (p[2].dist(ball), p[1]))[1]
        free = [p for p in squad if p[1] != busy] or squad
        ordered = sorted(free, key=lambda p: (p[2].x(), p[1]))
        slots = self._formation(ball) if P["FORM_ATT"] else None
        if slots is not None and len(free) >= 2:
            # The runner keeps his run; the others take the CB and half slots
            # (cheapest assignment, ties by uniform number).
            runner = ordered[-1][1]
            jobs = {runner: ("run", self._runPoint(agent))}
            rest = sorted((p for p in free if p[1] != runner), key=lambda p: p[1])
            cap = agent.wm.offside_line_x - 1.0
            cands = [("safety", slots[0]), ("link", slots[1]), ("link", slots[2])]
            cands = [(nm, self._clamp(min(pt.x(), cap), pt.y())) for nm, pt in cands]
            best = None
            for perm in itertools.permutations(cands, min(len(rest), len(cands))):
                cost = sum(self._cycles(p[2], p[3], pt, 0.8, body=p[4], limit=25)
                           for p, (_nm, pt) in zip(rest, perm))
                if best is None or cost < best[0] - 1e-9:
                    best = (cost, perm)
            for p, job in zip(rest, best[1]):
                jobs[p[1]] = job
            return jobs
        jobs = {ordered[0][1]: ("safety", self._safetyPoint(agent))}
        runPt = self._runPoint(agent)
        if ordered[-1][1] != ordered[0][1]:
            jobs[ordered[-1][1]] = ("run", runPt)
        link = self._linkPoint(agent)
        if link is not None and abs(link.y() - runPt.y()) < 8.0:
            link = self._clamp(link.x(), 12.0 if runPt.y() <= 0.0 else -12.0)
        if P["RS_SUP"] and self._phase(agent, True, ("kickin", "freekick", "corner", "goalkick"),
                                       P["RS_KT"]):
            link = self._shortSupport(agent) or link
        for p in free:
            if p[1] not in jobs:
                jobs[p[1]] = ("link", link)
        return jobs

    def _stick(self, agent, prev, plan, free):
        """Keep last cycle's role per player unless the new plan is clearly cheaper."""
        if prev is None or agent.wm.cycle > prev.get("until", 0):
            return plan
        if prev["mode"] != plan["mode"]:
            return plan
        if plan["mode"] == "attack" and prev["chaser"] != plan["chaser"]:
            return plan
        if plan["mode"] == "attack" and P["FORM_ATT"] and P["FORM_PTS"]:
            return plan
        if plan["intercept"] and plan["chaser"] in prev["jobs"]:
            return plan
        if plan["mode"] == "attack":
            farY = -6.0 if agent.wm.ball.position.y() >= 0.0 else 6.0
            points = {"run": self._runPoint(agent), "safety": self._safetyPoint(agent),
                      "link": self._linkPoint(agent), "cover": self._mouth(0.0),
                      "far": self._mouth(farY)}
            if P["RS_SUP"] and self._phase(agent, True, ("kickin", "freekick", "corner", "goalkick"),
                                           P["RS_KT"]):
                points["link"] = self._shortSupport(agent) or points["link"]
        else:
            points = {name: point for name, point, _w in self._defenseTasks(agent, len(free))}
            if plan.get("outlet") is not None:
                points["run"] = self._runPoint(agent)
        unums = {p[1] for p in self._squad(agent)}
        jobs = {}
        for unum, (name, _point) in prev["jobs"].items():
            if name not in points or unum not in unums or points[name] is None:
                return plan
            jobs[unum] = (name, points[name])
        if self._jobCost(agent, plan["jobs"]) + 3.0 < self._jobCost(agent, jobs):
            return plan
        plan["jobs"] = jobs
        plan["until"] = prev["until"]
        plan["outlet"] = prev.get("outlet")
        return plan

    def _jobCost(self, agent, jobs):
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

    def _assign(self, players, tasks, prevJobs=None):
        """Brute force over permutations: <= 4! = 24, so this is exact.
        Keeping last cycle's task (same name) is discounted by ASSIGN_HYST
        cycles, so a marker stays with his man unless a swap clearly pays."""
        if not tasks or not players:
            return {}, 0.0
        players = sorted(players, key=lambda p: p[1])
        bestKey, bestMap = None, {}
        for perm in itertools.permutations(players, min(len(tasks), len(players))):
            cost, mapping = 0.0, {}
            for pl, (name, point, weight) in zip(perm, tasks):
                cyc = self._cycles(pl[2], pl[3], point, 0.8, body=pl[4], limit=25)
                if prevJobs and prevJobs.get(pl[1], ("",))[0] == name:
                    cyc = max(0.0, cyc - P["ASSIGN_HYST"])
                cost += weight * cyc
                if name == "cover":
                    cost += cyc
                mapping[pl[1]] = (name, point)
            key = (round(cost, 3), tuple(pl[1] for pl in perm))
            if bestKey is None or key < bestKey:
                bestKey, bestMap = key, mapping
        return bestMap, bestKey[0]


    def _incoming(self, agent):
        """(cycles, y) until the free ball crosses our goal line inside the posts."""
        ph = self._ph
        px, py = _xy(agent.wm.ball.position)
        vx, vy = _xy(agent.wm.ball.velocity)
        if vx >= -0.08:
            return None
        post = ph.goalHalf + 0.8
        for n in range(1, 30):
            if px + vx <= -ph.half:
                t = (-ph.half - px) / vx
                yLine = py + t * vy
                return (n - 1 + t, yLine) if abs(yLine) <= post else None
            px += vx
            py += vy
            vx *= ph.ballDecay
            vy *= ph.ballDecay
            if abs(py) > ph.width - 0.3:
                return None
        return None

    def _mouth(self, y):
        ph = self._ph
        lim = ph.goalHalf - 0.6
        return Vector2D(-ph.half + 1.8, max(-lim, min(lim, y)))

    def _defenseTasks(self, agent, n):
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
            cover = self._shotMeet(agent, inc)
            ang = (goal - ball).th().degree()
            raw = ball + Vector2D.polar2vector(1.5, ang)
            press = self._clamp(min(raw.x(), ball.x() - 1.5), raw.y())
            near = Vector2D(-ph.half + 1.0, 6.0 if ball.y() >= 0.0 else -6.0)
            tasks = [("cover", cover, W["cover"])]
            screen = self._cutbackMark(agent, ball, goal)
            if screen is not None:
                tasks.append(("screen", screen, W["screen"]))
            tasks.append(("press", press, W["press"]))
            tasks.append(("near", near, W["near"]))
            return tasks[:max(1, n)]
        if P["DEF_P3D"]:
            return self._defenseP3d(agent, n)
        if P["DEF_MAN"]:
            return self._defenseMan(agent, n)
        if P["DEF2"]:
            return self._defenseTasks2(agent, n)
        # A line 8 m goal-side of the ball: cover on the ball-goal ray,
        # screen level with the ball, one wide, one pressing.
        coverX = min(ball.x() - 8.0, agent.wm.offside_line_x - 1.0)
        span = -ph.half - ball.x()
        rayY = ball.y() + (coverX - ball.x()) / span * (0.0 - ball.y()) if abs(span) > 1.0 else 0.0
        cover = self._clamp(coverX, max(-12.0, min(12.0, rayY)))
        screen = self._clamp(coverX, max(-12.0, min(12.0, ball.y())))
        near = self._clamp(coverX, -12.0 if ball.y() >= 0.0 else 12.0)
        ang = (goal - ball).th().degree()
        raw = ball + Vector2D.polar2vector(2.4, ang)
        press = self._clamp(min(raw.x(), ball.x() - 1.5), raw.y())
        tasks = [("cover", cover, W["cover"]), ("screen", screen, W["screen"])]
        if ball.x() < -ph.half + ph.penLen + 8.0:
            tasks += [("near", near, W["near"]), ("press", press, W["press"])]
        else:
            tasks += [("press", press, W["press"]), ("near", near, W["near"])]
        return tasks[:max(1, n)]

    def _holderPoint(self, agent):
        """Where they have the ball: the holder, or the point where their
        fastest player meets the free ball (shared estimator)."""
        ph = self._ph
        wm = agent.wm
        ball = wm.ball.position
        best = None
        for o in self._opps:
            d = o.position.dist(ball)
            if d < ph.kickR and (best is None or d < best[0]):
                best = (d, o)
        if best is not None:
            return ball, best[1]
        path = self._est["path"]
        t = int(min(len(path) - 1, max(0.0, self._est["opp"])))
        x, y = path[t]
        return Vector2D(x, y), None

    def _defenseMan(self, agent, n):
        """Goal-side man marking. Each of their field players is a task: a
        point between him (where he will be in MAN_LEAD cycles) and the
        centre of our goal. The holder's marker jockeys PRESS_D goal-side of
        the ball instead. A man too far from our goal to matter is not
        marked; that task becomes a sweeper on the ball-goal line. Tasks are
        ordered by danger (distance to our goal), so with fewer free players
        the least dangerous men are dropped first."""
        ph = self._ph
        goal = Vector2D(-ph.half, 0.0)
        hpos, holder = self._holderPoint(agent)
        holdUnum = holder.uniform_number if holder is not None else None
        tasks = []
        sweeperNeeded = False
        lead = P["MAN_LEAD"]
        sweepDist, manD = P["SWEEP_DIST"], P["MAN_D"]
        if P["FAR_MARK"]:
            sweepDist = P["FAR_SWEEP"]
        if P["KO_FIX"] and self._phase(agent, False, ("kickoff",), P["KO_T"]):
            sweepDist, manD = P["KO_SWEEP"], P["KO_MAN_D"]
        if (P["RS_FAR"] and agent.wm.ball.position.x() > 0.0
                and self._phase(agent, False, ("goalkick", "freekick", "kickin", "corner"), P["KO_T"])):
            sweepDist = max(sweepDist, P["KO_SWEEP"])
        for o in _field(agent.wm.opponents):
            ox, oy = _xy(o.position)
            vx, vy = _xy(o.velocity)
            if o.uniform_number == holdUnum:
                aim = hpos
                if P["PRESS_LEAD"] > 0.0:
                    bvx, bvy = _xy(agent.wm.ball.velocity)
                    aim = Vector2D(hpos.x() + bvx * P["PRESS_LEAD"], hpos.y() + bvy * P["PRESS_LEAD"])
                v = goal - aim
                if P["WIDE_JOCKEY"] and abs(aim.y()) >= P["WJ_Y"] and aim.x() < P["WJ_X"]:
                    side = 1.0 if aim.y() > 0.0 else -1.0
                    ref = Vector2D(-ph.half, side * min(abs(aim.y()), P["WJ_REF_Y"]))
                    v = ref - aim               # down the line, not inside
                r = max(0.1, v.r())
                d = min(P["PRESS_D"], r * 0.5)
                pt = self._clamp(aim.x() + v.x() / r * d, aim.y() + v.y() / r * d)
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
            if r > sweepDist:
                sweeperNeeded = True
                continue
            d = min(manD, r * P["MAN_FRAC"]) if r > 1.0 else 0.0
            if P["BOX_TIGHT"] and r < P["BOX_R"] and hpos.x() < P["BOX_BALL_X"]:
                d = min(P["BOX_D"], r * P["BOX_FRAC"]) if r > 1.0 else 0.0
            v = goal - pos
            pt = self._clamp(pos.x() + v.x() / max(r, 0.1) * d, pos.y() + v.y() / max(r, 0.1) * d)
            if P["LANE_W"] > 0.0:
                # Blend toward his passing lane: LANE_F of the way from him to the ball.
                lx = pos.x() + (hpos.x() - pos.x()) * P["LANE_F"]
                ly = pos.y() + (hpos.y() - pos.y()) * P["LANE_F"]
                w = P["LANE_W"]
                pt = self._clamp(pt.x() * (1.0 - w) + lx * w, pt.y() * (1.0 - w) + ly * w)
            tasks.append((r, o.uniform_number, ("man%d" % o.uniform_number, pt, P["W_MAN"])))
        tasks.sort(key=lambda t: (t[0], t[1]))
        out = [t[2] for t in tasks]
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
            if P["WIDE_JOCKEY"] and abs(hpos.y()) >= P["WJ_Y"] and hpos.x() < P["WJ_X"]:
                side = 1.0 if hpos.y() > 0.0 else -1.0
                v = Vector2D(-ph.half, side * min(abs(hpos.y()), P["WJ_REF_Y"])) - hpos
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
        if P["ALWAYS_SWEEP"] and not sweeperNeeded:
            gx = min(P["SWEEP_X"], goal.x() + (hpos.x() - goal.x()) * 0.35)
            sw = self._clamp(gx, hpos.y() * 0.25)
            out.insert(min(P["SWEEP_RANK"], len(out)), ("sweep", sw, P["W_SWEEP"] + 0.6))
        slots = self._formation(hpos) if P["FORM_ZONE"] else None
        if slots is not None and (sweeperNeeded or len(out) < n):
            # Spare defenders hold formation slots, deepest first.
            for k, slot in enumerate(sorted(slots, key=lambda q: (q.x(), q.y()))):
                out.append(("fslot%d" % k, self._clamp(slot.x(), slot.y()), P["W_SWEEP"]))
            return out[:max(1, n)]
        if sweeperNeeded or len(out) < n:
            depth = min(P["SWEEP_DEPTH"], hpos.dist(goal) * 0.5)
            v = goal - hpos
            r = max(0.1, v.r())
            sweep = self._clamp(hpos.x() + v.x() / r * depth, (hpos.y() + v.y() / r * depth) * 0.5)
            out.append(("sweep", sweep, P["W_SWEEP"]))
        while len(out) < n:
            k = len(out)
            out.append(("zone%d" % k, self._clamp(-ph.half + 12.0, (-1) ** k * 6.0), 0.6))
        return out[:max(1, n)]

    def _defenseP3d(self, agent, n):
        """Alternative zonal defence (switched off). The presser attacks where the
        ball will be in P3D_LEAD cycles, P3D_PRESS_D goal-side of it; the
        cover stands behind him on the ball-goal line; the guard holds that
        line 9-18 m from goal, or the cut-back spot while the ball is wide in
        our third; one marker goes goal-side of the most dangerous other man
        (nearest our goal)."""
        ph = self._ph
        wm = agent.wm
        goal = Vector2D(-ph.half, 0.0)
        hpos, holder = self._holderPoint(agent)
        toGoal = goal - hpos
        dist = max(0.1, toGoal.r())
        ux, uy = toGoal.x() / dist, toGoal.y() / dist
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
        holdUnum = holder.uniform_number if holder is not None else None
        rest = [o for o in _field(wm.opponents)
                if o.uniform_number != holdUnum and o.position.dist(hpos) > 3.0]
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

    def _defenseTasks2(self, agent, n):
        """Press goal-side of the holder, cover behind the presser on the same
        line, and mark the two men nearest our goal goal-side. Every point is
        between the ball and our goal, so a dribble or pass toward goal runs
        into a body. Cover and marks never stand higher than LINE_MAX."""
        ph = self._ph
        goal = Vector2D(-ph.half, 0.0)
        hpos, holder = self._holderPoint(agent)
        toGoal = goal - hpos
        dist = max(0.1, toGoal.r())
        u = Vector2D(toGoal.x() / dist, toGoal.y() / dist)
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
        holdUnum = holder.uniform_number if holder is not None else None
        cands = []
        for o in _field(agent.wm.opponents):
            if o.uniform_number == holdUnum or o.position.dist(hpos) < 1.5:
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

    def _shotMeet(self, agent, inc):
        """The point on the shot line our deepest player reaches before the ball."""
        ph = self._ph
        ball = agent.wm.ball.position
        lim = ph.goalHalf - 0.8
        endX, endY = -ph.half + 0.6, max(-lim, min(lim, inc[1]))
        deep = min(self._squad(agent), key=lambda pl: (pl[2].x(), pl[1]))
        best, closest = None, None
        for i in range(2, 9):
            t = i / 8.0
            x = ball.x() + t * (endX - ball.x())
            y = ball.y() + t * (endY - ball.y())
            if x > ball.x() - 1.2:
                continue
            point = self._clamp(x, max(-lim, min(lim, y)))
            dist = point.dist(deep[2])
            if closest is None or dist < closest[0]:
                closest = (dist, point)
            ballC = max(1.0, float(inc[0]) * t)
            if dist > ballC * 0.9 + 1.0:
                continue
            late = self._cycles(deep[2], deep[3], point, 1.1, body=deep[4], limit=14) - ballC
            if best is None or late < best[0]:
                best = (late, point)
        if best is not None:
            return best[1]
        return closest[1] if closest is not None else Vector2D(endX, endY)

    def _cutbackMark(self, agent, ball, goal):
        """Goal-side of the free opponent nearest the middle (not the carrier)."""
        opps = _field(agent.wm.opponents)
        if len(opps) < 2:
            return None
        carrier = min(opps, key=lambda o: (o.position.dist(ball), o.uniform_number))
        rest = [o for o in opps if o.uniform_number != carrier.uniform_number]
        if P["FIX_SCREEN"]:
            rest = [o for o in rest if o.position.dist(goal) < 30.0]
            if not rest:
                return None
        mark = min(rest, key=lambda o: (abs(o.position.y()), o.uniform_number))
        point = mark.position + Vector2D.polar2vector(2.0, (goal - mark.position).th().degree())
        if point.x() >= mark.position.x() - 0.3:
            return None
        return self._clamp(point.x(), point.y())

    def _runPoint(self, agent):
        """The forward's run: just onside, in the lane furthest from defenders."""
        wm = agent.wm
        ph = self._ph
        ball = wm.ball.position
        opps = _field(wm.opponents)
        prevY = self._runY
        bestY, bestCost = 0.0, 1.0e9
        for y in (0.0, -6.0, 6.0, -12.0, 12.0, -4.0, 4.0):
            cost = abs(y) * 0.08
            if prevY is not None and y * prevY > 0.0:
                cost -= 2.5                       # keep the same side
            for opp in opps:
                if opp.position.x() < ball.x() - 2.0:
                    continue
                gap = abs(opp.position.y() - y)
                if gap < 8.0:
                    cost += 3.0 if gap < 3.5 else 1.2
            if cost < bestCost:
                bestY, bestCost = y, cost
        self._runY = bestY
        if P["RUN_ONSIDE"] and ball.x() > 0.0 and wm.offside_line_x <= ball.x() + 0.5:
            # The ball itself is the offside line (a break): ahead of it is
            # offside, so trail it, across the goal mouth from the carrier.
            side = -1.0 if ball.y() > 0.0 else 1.0
            y = max(-P["RUN_SQ_Y"], min(P["RUN_SQ_Y"], ball.y() + side * P["RUN_SQ_DY"]))
            return self._clamp(min(ball.x() - P["RUN_TRAIL"], ph.half - 6.0), y)
        x = min(wm.offside_line_x - 1.15, ball.x() + 18.0, ph.half - 2.0)
        return self._clamp(max(x, ball.x() + 8.0), bestY)

    def _safetyPoint(self, agent):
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

    def _formation(self, point):
        """Barycentric formation: the four slots (CB, half L, half R, CF) for a
        ball at `point`, or None without a table. Outside every triangle the
        nearest sample is used."""
        pts, tris = P["FORM_PTS"], P["FORM_TRI"]
        if not pts or not tris:
            return None
        ph = self._ph
        px = max(-ph.half, min(ph.half, point.x()))
        py = max(-ph.width, min(ph.width, point.y()))
        key = (round(px, 2), round(py, 2))
        cache = getattr(self, "_formCache", None)
        if cache is not None and cache[0] == key:
            return cache[1]
        blend = None
        for i, j, k in tris:
            a, b, c = pts[i], pts[j], pts[k]
            den = (b[1] - c[1]) * (a[0] - c[0]) + (c[0] - b[0]) * (a[1] - c[1])
            if abs(den) < 1e-9:
                continue
            wa = ((b[1] - c[1]) * (px - c[0]) + (c[0] - b[0]) * (py - c[1])) / den
            wb = ((c[1] - a[1]) * (px - c[0]) + (a[0] - c[0]) * (py - c[1])) / den
            wc = 1.0 - wa - wb
            if wa >= -1e-6 and wb >= -1e-6 and wc >= -1e-6:
                blend = ((a, wa), (b, wb), (c, wc))
                break
        if blend is None:
            near = min(pts, key=lambda q: (q[0] - px) ** 2 + (q[1] - py) ** 2)
            blend = ((near, 1.0),)
        slots = [Vector2D(sum(w * q[2 + 2 * k] for q, w in blend),
                          sum(w * q[3 + 2 * k] for q, w in blend)) for k in range(4)]
        self._formCache = (key, slots)
        return slots

    def _shortSupport(self, agent):
        """RS_SUP: a short option 7-10 m beside or behind the ball, scored by
        the open lane from the ball, the room around the spot and a little
        ground gained. Same world, same spot on every process."""
        ball = agent.wm.ball.position
        best, bestS = None, -1.0e9
        for ang in (90.0, 120.0, 150.0, 180.0, -150.0, -120.0, -90.0):
            for d in (7.0, 10.0):
                pt = Vector2D(ball.x() + d * math.cos(math.radians(ang)),
                              ball.y() + d * math.sin(math.radians(ang)))
                if not self._inPitch(pt, 2.0):
                    continue
                lane = min((self._segmentDist(ball, pt, o.position) for o in self._opps), default=9.0)
                room = min((o.position.dist(pt) for o in self._opps), default=9.0)
                score = min(lane, 5.0) + 0.5 * min(room, 8.0) + 0.05 * (pt.x() - ball.x())
                if score > bestS:
                    best, bestS = pt, score
        return best

    def _linkPoint(self, agent):
        """A short option beside the ball, on the side with more room."""
        wm = agent.wm
        ph = self._ph
        ball = wm.ball.position
        if ball.x() > ph.half - 26.0 and abs(ball.y()) > 12.0:
            return self._clamp(min(wm.offside_line_x - 1.0, ph.half - 12.0), 0.0)
        opps = _field(wm.opponents)

        def pointFor(side):
            y = ball.y() * 0.35 + side * 6.0
            if abs(y - ball.y()) < 6.0:
                y = ball.y() + side * 6.0
            return self._clamp(min(wm.offside_line_x - 1.2, ball.x() + 12.0),
                               max(-20.0, min(20.0, y)))

        hold = self._linkHold
        if hold is not None and wm.cycle <= hold[0]:
            return pointFor(hold[1])
        best, bestScore = None, -1.0e9
        for side in (-1.0, 1.0):
            point = pointFor(side)
            clear = min((o.position.dist(point) for o in opps), default=20.0)
            lane = min((self._segmentDist(ball, point, o.position) for o in opps), default=20.0)
            clear = min(clear, lane * 2.0)
            if clear > bestScore:
                best, bestScore = point, clear
        if best is not None:
            self._linkHold = (wm.cycle + 10, 1.0 if best.y() >= 0.0 else -1.0)
        return best

    def _toRunner(self, agent, ball):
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
        if target.x() < ball.x() + 4.0 or self._keeperPass(agent, ball, target):
            return None
        dist = ball.dist(target)
        if dist < 5.0 or dist > 32.0:
            return None
        mateC = self._cycles(best.position, best.velocity, target, P["RECV_BUF"],
                              body=best.body_direction, limit=28)
        arrive = self._arrive(dist, mateC)
        if arrive is None or self._raceMargin(agent, ball, target, int(arrive)) < 1:
            return None
        return target, int(arrive)


    def _tackle(self, agent, plan):
        """Tackle only when it is worth it and foul-free.

        tackle_probability is already 0 for a ball behind us (tackle_back_dist
        = 0), so p > 0 means the ball is in the forward arc. A normal tackle
        is called a foul (p = foul_detect_probability) when the holder is
        nearer to us than the ball, in front of us, and facing the ball
        (the referee's rule for a card); then we do not tackle.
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
            if o.position.dist(ball) < ph.kickR:
                if holder is None or o.position.dist(ball) < holder.position.dist(ball):
                    holder = o
        inBox = ball.x() < -ph.half + ph.penLen and abs(ball.y()) < ph.penHalf
        mine = next((r[0] for r in self._est["squad"] if r[1] == me.uniform_number), 99.0)
        if holder is None and not inBox and self._est["opp"] > mine:
            return False                         # a loose ball we win: intercept it
        if P["TAC_FOUL"] and holder is not None:
            inPa = (ball.x() < -ph.half + ph.penLen + 1.0
                     and abs(ball.y()) < ph.penHalf + 1.0)
            fp = float(getattr(me, "foul_probability", 0.0) or 0.0)
            carded = int(getattr(me, "card", 0) or 0) != 0
            noCard = me.position.dist(ball) < me.position.dist(holder.position)
            danger = (ball.x() < P["TF_X_MAX"] and abs(ball.y()) < P["TF_MAX_Y"]
                      and holder.position.dist(Vector2D(-ph.half, 0.0)) < P["TF_GOAL_D"])
            if (not inPa and not carded and (noCard or not P["TF_NO_CARD_GEOM"])
                    and danger and fp >= P["TF_NEED"]):
                direction = self._tackleDirection(agent)
                note(agent, "foul-tackle", p=round(fp, 2), dir=round(direction, 0))
                Action.tackle(agent, direction, foul=True)
                return True
        if holder is not None and self._foulGeometry(me, ball, holder):
            note(agent, "tackle-skip", why="foul-geometry", p=round(p, 2))
            return False
        reward = 0.85 if inBox else 0.40
        miss = 0.90 if inBox else 0.35
        card = int(getattr(me, "card", 0) or 0)
        need = (P["TACKLE_NEED_BOX"] if inBox else P["TACKLE_NEED"])
        if card:
            need += P["TACKLE_NEED_CARD"]
        ev = p * reward - (1.0 - p) * miss
        floor = P["TACKLE_FLOOR_BOX"] if inBox else P["TACKLE_FLOOR"]
        if p < need or ev <= floor:
            return False
        direction = self._tackleDirection(agent)
        note(agent, "tackle", p=round(p, 2), ev=round(ev, 2), dir=round(direction, 0))
        Action.tackle(agent, direction, foul=False)
        return True

    def _foulGeometry(self, me, ball, holder):
        """The referee's dangerous-tackle test: holder nearer than the ball,
        in front of us, facing the ball."""
        dBall = me.position.dist(ball)
        dHolder = me.position.dist(holder.position)
        if dHolder >= dBall:
            return False
        rel = _wrap((holder.position - me.position).th().degree() - float(me.body_direction))
        if abs(rel) > 90.0:
            return False
        facing = _wrap((ball - holder.position).th().degree() - float(holder.body_direction))
        return abs(facing) < 90.0

    def _tackleDirection(self, agent):
        """Tackle power falls linearly from straight ahead to 0 straight back
        (max_back_tackle_power = 0), so choose the relative direction that
        pushes the ball furthest upfield, with some credit for going wide."""
        body = float(agent.wm.self.body_direction)
        ball = agent.wm.ball.position
        out = P["TACKLE_OUT"] and ball.x() < 0.0
        side = 1.0 if ball.y() >= 0.0 else -1.0
        bestD, bestS = 0.0, -1.0e9
        for d in range(-150, 151, 15):
            f = 1.0 - abs(d) / 180.0
            th = math.radians(body + d)
            vx, vy = f * math.cos(th), f * math.sin(th)
            s = vx + (0.6 * side * vy if out else 0.35 * abs(vy))
            if s > bestS:
                bestD, bestS = float(d), s
        return bestD


    def _go(self, agent, target, urgent, thr, critical=False):
        wm = agent.wm
        if wm.self.position.dist(target) <= thr:
            Action.turn_to_ball(agent)
            return
        Action.go_to_point(agent, target, max_dash_power=self._power(agent, urgent, critical),
                           distance_threshold=thr,
                           dodge=False if wm.ball.position.x() < -18.0 else self._nearestOpp(wm) < 2.3)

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
        ratio = me.stamina / self._ph.staminaMax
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
        return moveCycles(self._ph, px, py, vx, vy, facing, tx, ty, buf, limit)

    def _someoneThere(self, players, pos, cycle, buf):
        for p in players:
            if self._cycles(p.position, p.velocity, pos, buf,
                            body=p.body_direction, limit=cycle + 1) <= cycle:
                return True
        return False

    def _launch(self, dist, arrive):
        ph = self._ph
        n = max(1, int(arrive))
        denom = 1.0 - ph.ballDecay ** n
        if denom <= 1e-8:
            return None
        speed = dist * (1.0 - ph.ballDecay) / denom
        if speed > ph.ballMax * 0.995 or speed < 0.25:
            return None
        return speed

    def _minBallCycles(self, dist):
        for n in range(1, 30):
            if self._launch(dist, n) is not None:
                return n
        return None

    def _onside(self, tm, ball, offside):
        if tm.position.x() <= ball.x() + 0.4 or tm.position.x() <= 0.8:
            return True
        return tm.position.x() < offside - 0.55

    def _offsideRisk(self, wm, ball, target, mine=None):
        """The teammate nearest `target` (and nearer than `mine`) would be offside."""
        recv = min(self._mates, key=lambda p: p.position.dist(target), default=None)
        if recv is None or (mine is not None and recv.position.dist(target) >= mine):
            return False
        return not self._onside(recv, ball, wm.offside_line_x)

    def _ballVec(self, agent):
        x, y = _xy(agent.wm.ball.velocity)
        return Vector2D(x, y)

    def _kickRate(self, agent):
        try:
            return float(getattr(agent.wm.self, "kick_rate", 0.0) or 0.0)
        except (TypeError, ValueError):
            return 0.0

    def _nearestOpp(self, wm):
        return min((o.dist_from_self for o in wm.opponents if o.uniform_number > 0),
                   default=100.0)

    def _inPitch(self, point, margin=1.0):
        ph = self._ph
        return abs(point.x()) < ph.half - margin and abs(point.y()) < ph.width - margin

    def _clamp(self, x, y):
        ph = self._ph
        return Vector2D(max(-ph.half + 1.5, min(ph.half - 1.5, x)),
                        max(-ph.width + 1.5, min(ph.width - 1.5, y)))

    def _laneTaken(self, ball, target, gap=1.2):
        """A field opponent standing on the straight line of the pass."""
        abx, aby = target.x() - ball.x(), target.y() - ball.y()
        ab2 = abx * abx + aby * aby
        if ab2 < 1.0:
            return False
        for opp in self._opps:
            if opp.is_goalie or self._segmentDist(ball, target, opp.position) >= gap:
                continue
            t = ((opp.position.x() - ball.x()) * abx + (opp.position.y() - ball.y()) * aby) / ab2
            if 0.08 < t < 0.92:
                return True
        return False

    def _segmentDist(self, a, b, p):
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
