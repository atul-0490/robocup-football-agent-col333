# Combo agent (v12 + plan-2 defence) Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Find out whether v12 (live) plus plan-2's measured ideas beats v12, and promote the winner to `src/student/agent.py`.

**Architecture:** Every plan-2 idea becomes an off-by-default switch in v12's `P` dict, in a new snapshot `dev/snapshots/v15/agent.py`. Each switch is screened with `dev/variant.py` + `dev/batch.py` against `full`, then the best is confirmed against all three TA bots. A change is adopted only through the repo's A/B gate.

**Tech Stack:** Python 3.11 (`.venv`), rcssserver 19 via `a3.py`, `dev/batch.py`, `dev/bench.py`, `dev/variant.py`.

**Spec:** `plan2.md` (§2.5, §3.4 D3/D4, §8 E-12), with process rules from `handover.md` §1 and `dev/RESULTS.md` (round 4: winner's-curse rule).

## Global Constraints

- **Submission:** only `src/student/agent.py` (class `Agent1`, keep `Agent2`) and `report.txt` are submitted.
- **API limits:** the exposed API, stdlib, pyrusgeom and `src.student.interface` only. No numpy, threads, files or print. Never raise; never catch `BaseException`.
- **Budget:** 75 s CPU per player per match; 1 s wall per decision.
- **Gate:** screen at N = 24 against `full`. Confirm with ≥ 36 more (N ≥ 60 total). Adopt only if Δ ≥ 2·SE against `a4_v12tb_full` (v12: −2.88 ± 0.19, N = 60), with no loss beyond 2·SE against starter (+3.80) or Agent2 (+9.55).
- **Git:** commits on branch `parth` under the owner's name. No co-author line (handover rule), no push.

## Review Focus

- **Loose ball wide in our third (holder is None):** the cut-back guard must still be inserted after the press task; it is inserted after the holder-None press in `_defense_man`.
- **Zone edge:** at |y| ≈ 12, task-set flip-flop can make players oscillate. `_stick` hysteresis applies; check role churn with `dev/churn.py` on the winner.
- **New urgent roles and stamina:** the new urgent roles (`cbguard`, `p3*`) are urgent only above 30% stamina and never `critical`, so the governor's reserve still holds. Check fouls/m and bp in the batch summary.
- **v15 with all switches off must equal v12:** a fuzz run on the base snapshot (0 failures) plus code review that every new branch is gated by its switch.
- **Budget:** off-ball p99 must stay ≤ ~5 ms in `bench.py` (v12: ~4 ms).

---

### Task 1: Measure the plan-2 prototype on the repo harness

**Files:** Create `dev/snapshots/p3d/agent.py` (copy of the scratch prototype; class `Plan3D`).

- [x] `bench.py dev/snapshots/p3d/agent.py --cls Plan3D -n 600` → 0 failures.
- [x] `batch.py run --tag p3d_full --cand dev/snapshots/p3d/agent.py:Plan3D --opp full -n 36`, plus `p3d_starter` and `p3d_agent2` (n = 12 each); then `batch.py compare p3d_full a4_v12tb_full`. **Result:** −3.25 ± 0.25 vs full, +3.92 starter, +7.42 Agent2. Worse than v12.

### Task 2: v15 switches

**Files:** Create `dev/snapshots/v15/agent.py` (= v12 + switches); variants in `dev/variants/v15_{cbg,lead,p3d}/agent.py`.

**Interfaces:**
- `P["CUTBACK_GUARD"]`: insert task `("cbguard", (CBG_X, ±CBG_Y), W_CBG)` at rank `CBG_RANK` while `hpos.x() < CBG_ZONE_X` and `|hpos.y()| > CBG_ZONE_Y`.
- `P["PRESS_LEAD"]`: the press point is computed from `hpos + ball_vel · PRESS_LEAD`.
- `P["DEF_P3D"]`: `_defense_tasks` returns `_defense_p3d(agent, n)`, with tasks press / p3cover / p3guard / p3mark.

- [x] Fuzz each variant and the all-off base → 0 failures.

### Task 3: Screen (N = 24 each against `full`)

- [x] `batch.py run --tag s15_<v>_full --cand dev/variants/v15_<v>/agent.py --opp full -n 24` for `cbg`, `lead`, `p3d` and the base, plus `stam` (added: v12 burn-out measured at 12/96).
- [x] Compare. **All neutral** (|Δ| ≤ 0.09 ± 0.37). Only the stamina rules had a mechanical benefit.

### Task 4: Confirm the best

- [x] `stam` to N = 60 plus starter and Agent2: Agent2 −0.50 ± 0.27 (dribble block). Re-run as `stamnd` (dribbles allowed): full +0.17 ± 0.26 (N = 60), starter +0.15, Agent2 −0.10, burn-out 0/240.
- [x] Logged in `dev/RESULTS.md` ("Plan-2 combo round").

### Task 5: Promote

The gain is not significant, so this is not a Δ ≥ 2·SE adoption. It is adopted as a no-cost fix for a measured defect, following the v5 precedent.

- [x] v16 → `src/student/agent.py` (Agent2 kept); bench 9000 decisions, 0 failures; `--policy raise` matches clean; `make_submission.py` all ok.
- [x] `handover.md`, `plan2.md` §2.6, `report.txt` updated.
- [ ] Commit on `parth`: waiting for the owner's go-ahead.
