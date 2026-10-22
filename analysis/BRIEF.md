# Brief for replay analysts

You are analysing 5-a-side RoboCup matches for COL333. You write one markdown file. You do not edit `src/student/agent.py`, `game-api.md`, or any other source file.

## What is graded

The only submitted implementation is `src/student/agent.py`, class `Agent1`. It subclasses `StarterAgent` and overrides `on_ball` and `off_ball`. Allowed imports are `StarterAgent`, `Action`, `Tools`, `note` from `src.student.interface`, the Python standard library, `numpy`, and `pyrusgeom`. Do not propose `helios_*` or `bhv_*` actions, and do not paste Helios or starter behaviour code. A proposal is a change to `Agent1`'s own candidates or to the value

```text
Q(a) = P(a) * V(success) + (1 - P(a)) * aversion * V(fail)
```

with the existing budget checks (`remaining_ms`, `decision_remaining_ms`).

`Agent2` stands still. Helios (`--left full` or `--right full`) is the graded reference. Both goalkeepers are Helios even when the field players are ours. Set pieces are automatic. Your code runs only in open play, and never for the goalkeeper.

## Coordinates

`agent.py` always sees its own goal at `x = -52.5` and attacks toward `+x`.

The `.rcg` is absolute: `+x` is the right-hand goal. The left team attacks `+x`. The right team's team-frame is `(-x, -y)`. Summaries say which frame a number is in. `game-api.md` is the mechanics reference. If a summary and that file disagree about an event, trust the cycle id in the summary and say so.

## What to return

Write the path you were given under `analysis/notes/`. Lead with the score and the decision. Then:

1. Findings, each with a match stamp and cycle id, or a rate computed from the summary (passes per open-play touch, shot conversion, mean shape).
2. The mechanism in `Agent1` that produces it. Name the method (`_score_pass`, `_roles`, `_shot_late`, `_cycles`, and so on).
3. One proposed change, in `Agent1` terms: which candidate to add or drop, which threshold, and the failure mode it can create.
4. What you refused to copy from Helios, if you looked at it.

Do not recommend a new file, a new class hierarchy, or a learned model. Keep the proposal inside the one-step search that is already there.
