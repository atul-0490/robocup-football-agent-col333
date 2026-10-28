# References consulted (for the owner's plagiarism check before submission)

Not part of the submission. Every external source opened while developing
`src/student/agent.py`, and which of our features it influenced. All agent code
is our own Python on the assignment's Action/Tools API; nothing was copied or
translated line by line. Run your similarity check against the repositories in
section C.

## A. Papers (ideas only, prose)

| Source | Link | Influenced |
|---|---|---|
| HELIOS2023 TDP (Akiyama et al.) | https://tdp.robocup.org/wp-content/uploads/tdp/robocup/2023/robocupsoccer-simulation-2d/helios2023-423/robocup-2023-robocupsoccer-simulation-2d-helios2023IcpkzBKvS6.pdf | v22 `CHAIN2` (2-ply chain), `TRAP` (ball-trap point choice), `VLEARN` (learned evaluation idea) |
| CYRUS 2022 TDP | https://arxiv.org/pdf/2205.10953 | v22 `UNMARK`, `PRED_MARK` |
| CYRUS: Improving Dribbling, Passing, Marking (RoboCup 2021) | https://arxiv.org/pdf/2401.03406 | v21 `KNOCK` direction set, v22 `KNOCK_MAX_ANG` (agent2d-style kick+dash dribble description) |
| CYRUS 2021 / 2016 TDPs | https://arxiv.org/pdf/2206.02310 , https://arxiv.org/pdf/2202.03726 | background only |
| Gliders2d (Prokopenko & Wang) | https://arxiv.org/pdf/1812.10202 | stamina / pressing / deeper-formation ideas (v22 `URGENT_D`, stamina knobs). **Note: this paper prints short source fragments; they were seen, not used.** |
| PYRUS 2024 zone defence | https://zenodo.org/records/11003117 | background (zone defence; nothing adopted) |
| Hades2D 2022 TDP | https://tdp.robocup.org/wp-content/uploads/tdp/robocup/2022/robocupsoccer-simulation-2d/hades2d-331/robocup-2022-robocupsoccer-simulation-2d-hades2do2cYahVtwP.pdf | background (low block; nothing adopted) |
| YuShan 2021 TDP | https://tdp.robocup.org/wp-content/uploads/tdp/robocup/2021/robocupsoccer-simulation-2d/yushan2021-260/robocup-2021-robocupsoccer-simulation-2d-yushan2021AIxJq7WNKM.pdf | background |
| SRBIAU / Enigma / UGNIUS 2024 TDPs | https://zenodo.org/records/11079656 , https://zenodo.org/records/11061469 , https://zenodo.org/records/11003067 | downloaded; not used |

## B. Course framework (provided by the TAs; read to understand the opponent `full`)

- `src/decision_makers/kick_decision_maker.py`, `move_decision_maker.py`
- `src/behaviors/bhv_kick_planner.py`, `bhv_block.py`, `bhv_tackle.py`, `bhv_shoot.py`
- `src/strategy/formation_strategy.py`, `src/decision_makers/set_play_decision_maker.py`

Influenced: v22 `EVADE` (full's block assumes a dribble straight at goal at 0.7 m/cycle).

## C. Open-source team code (read for logic; owner's decision, 2026-10-26)

| Repository | Commit | Files opened | Influenced |
|---|---|---|---|
| https://github.com/helios-base/helios-base | 0ca18c2 | `src/player/sample_field_evaluator.cpp` (state evaluation: ball x + closeness to goal + shoot bonus); `src/player/planner/field_analyzer.cpp` (`can_shoot_from`: within 17 m, a 15–20° free angle) | understanding of `full`'s on-ball goals only; nothing adopted |
| https://github.com/Cyrus2D/Cyrus2DBase | 3459d1b | `src/player/bhv_basic_move.cpp` (diff against helios-base: tackle threshold in own half, pressing margin, block, step-up / offside trap; the file itself credits Gliders2d and Marlik-2012 fragments); `src/player/bhv_basic_block.cpp` (blocker choice; similar to our earlier `BLOCK`, nothing adopted); `src/player/sample_field_evaluator.cpp` (Gliders-derived evaluator: target shifts to the most open space when the forward sector is blocked; nothing adopted) | v22 `CONTEST_M` (loose-ball press margin), `TACKLE_NEED_OWN`, `OTRAP` (trap line) — written as our own conditions on our own estimator |

## D. Data we generated ourselves

`dev/formation.py`, `dev/vtable.py` (removed 2026-10-28; in git at `a0a1497`): tables learned from our own replays against `full` (v22 `DEF_FORM`, `ATT_FORM`, `VLEARN`).
