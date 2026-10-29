# RoboCup 2D 5-a-Side Agent: Model-Based Search Without Communication

Decision-making for the four field players of a 5-a-side team in the RoboCup 2D soccer simulator: an expected-value search over ball actions on top of a re-implemented physics model, plus a shared role assignment that all four processes compute identically.

![Python](https://img.shields.io/badge/Python-3.11-3776AB) ![Course](https://img.shields.io/badge/IIT%20Delhi-COL333-8A2BE2)

## Overview

Each field player runs as a separate process with no communication, gets one call per simulator cycle (1,500 per match), and has to fit inside 75 s of CPU for the whole match and 1 s per decision. Learning, imported team code and hard-coded playbooks were not allowed; the agent had to be a formal model plus search. The team code is a single file, [`src/student/agent.py`](src/student/agent.py) (~3,200 lines of plain Python, standard library and `pyrusgeom` only). It runs on a course-provided fork of PY2D (rcssserver + HELIOS-based proxy over gRPC). Every change was kept or dropped based on A/B tests over many matches against the course's reference teams, including HELIOS.

## Highlights

- **Factorised joint action space.** Four players choosing jointly is |A|^4 per cycle. Only the player on the ball searches over ball actions. The other three solve one shared role assignment (exact, over all ≤ 4! permutations) with deterministic tie-breaks, so every process reaches the same plan from the same full-state world without exchanging messages.
- **Expected-value search on the ball.** Every candidate (shots at 9 goal points, direct/lead/through passes, cut-backs, crosses, knock-ons, dribbles, hold, clearance) is scored `Q(a) = P(a)·V_ok + (1 − P(a))·λ·V_lose`, with a risk-aversion factor λ that grows when leading late. The search looks one pass ahead by adding a discounted value for what the receiver can do next.
- **Success probabilities from a physics race model.** Ball decay, acceleration, speed caps and turn limits come from `server_params`. A pass's P comes from how many cycles the fastest opponent is late to the ball path. A shot's P comes from simulating the shot against the defenders and the keeper. Both use tables fitted on logged outcomes (shot table: 220 real on-target shots).
- **Bayesian online calibration.** Each player keeps a Beta posterior of P(kept) per action type and pitch zone, updated from its own outcomes during the match. The same code plays carefully against HELIOS and more boldly against weaker defences.
- **Defence and positioning.** Goal-side man marking, one shared reach estimator that picks exactly one chaser, offside tracking the way the referee does it, a stamina governor that keeps players above the server's permanent-recovery-loss threshold, and a barycentric (Delaunay) formation for spare players.
- **Stays inside the budget.** Every candidate loop checks the remaining decision time and keeps the best action so far. Over 100 matches: CPU p99 of 30–35 ms per decision, under 20 % of the 75 s budget, 0 cut-offs.
- **Measured development.** Per-match goal difference has a standard deviation of about 1.4 and matches cannot be seeded, so every change was an A/B test with standard errors and interleaved controls. That came to about 150 arms and more than 11,000 logged matches in [`dev/results/`](dev/results).

## How it works

```
rcssserver (10 cycles/s)  ->  sample_player proxy (C++)  ->  gRPC  ->  server.py  ->  decision_maker.py
                                                                                          |
                     goalie, set pieces: framework  <------------------------------------+
                     open play: ball kickable? -> Agent1.on_ball  else -> Agent1.off_ball  (src/student/agent.py)
```

Each cycle starts with a shared preparation step: read the physics constants, simulate the free ball 45 cycles ahead, compute every player's earliest reach time with the same function, update offside marks, and score earlier decisions for online calibration.

- **`on_ball`**: safety checks (clear a ball in our box under a shot, finish a power shot already started), then generate and score all candidates and play the best. A kick already in progress is kept unless something clearly better appears.
- **`off_ball`**: pick the chaser and the phase (attack/defend). In defence, each dangerous opponent becomes a goal-side marking task and the holder's marker jockeys. In attack, there is a rest defender, a runner on the offside line and link players. Tasks are matched to players by minimising the summed weighted time to reach them.
- **Value of a state**: `V(have ball at p) = max(territory, 0.9·xG(p))`, so no position is worth more than the goal it can lead to. `V_lose(p)` is measured from replays: after HELIOS wins the ball, it scores 71 % of the time in our third, 21 % in midfield and 30 % in its own third.

The full write-up is [`explanation.md`](explanation.md) (strategy, the history from v0 to v21, and every rejected idea), and [`report.txt`](report.txt) is the 2-page submitted report.

## Results

Goal difference per match (mean ± standard error) against the course's reference teams. `full` is the HELIOS reference team, the strongest opponent. No version beats it on average, so the measure is how much less we lose by.

| Version | What changed | vs `full` (HELIOS) | vs starter | vs Agent2 |
|---|---|---|---|---|
| v0a | first agent | −5.57 ± 0.18 | +1.20 | +1.80 |
| v1 | clean rewrite, one shared chaser | −4.30 ± 0.19 | +2.50 | +4.50 |
| v10 | calibrated P, soft search, goal-side marking, offside marks | −2.88 ± 0.23 | +3.95 | +8.70 |
| v18 | stamina rules, tactical fouls | −2.47 ± 0.14 | +4.35 | +8.85 |
| v21 | knock-ons, exposed-dribble posterior | −2.16 ± 0.14 | +4.03 | +9.20 |
| **v30 (final)** | restart retention + Delaunay formation | **−2.06 ± 0.10** (143 matches) | +4.50 | +9.00 |

- Against the two weaker course bots, every version since v1 won every match.
- About 80 single changes tried after v21 each moved goal difference by at most ~0.2 goals per match, below what a 100-match test can resolve.

Numbers come from [`dev/RESULTS.md`](dev/RESULTS.md) (the lab notebook), [`explanation.md`](explanation.md) and [`report.txt`](report.txt). The v30 starter/Agent2 figures are from 6 matches each.

## Getting started

Requires Linux x86_64 (glibc ≥ 2.29) or macOS on Apple Silicon, and Python 3.11. Full setup instructions from the course framework are in [`final/README.md`](final/README.md). In short:

```bash
conda create -n ai-a3 python=3.11 -y && conda activate ai-a3
pip install -r requirements.txt
cd scripts && ./download-rcssserver.sh && ./download-proxy.sh && cd ..   # Linux; then extract the AppImages as in final/README.md
# macOS: cd scripts && ./download-binaries-macos.sh && cd ..
./generate.sh                      # gRPC stubs
python3 a3.py doctor               # check the setup
```

Play and inspect matches:

```bash
python3 a3.py match MINE FULL --right full                 # our agent (src/student/agent.py) vs HELIOS
python3 a3.py watch                                        # replay in the browser
python3 a3.py why -t MINE                                  # per-decision trace of our players
```

Development tools (run from the repo root):

```bash
python3 dev/bench.py src/student/agent.py -n 1500          # fuzz + timing on random worlds, no server
python3 dev/batch.py run --tag t_full --cand src/student/agent.py --opp full -n 36 -j 4 --no-trace
python3 dev/batch.py compare t_full <control_tag>          # Δ ± SE and an adopt/reject verdict
python3 dev/arena.py --prefix r1 --opp full -n 40 -j 4 a=<agent.py> b=<agent.py>   # interleaved A/B
```

## Project structure

```
src/student/agent.py   the agent (class Agent1); the rest of src/ is the course framework
dev/                   A/B harness (batch.py, arena.py, rank.py, variant.py), fuzz bench,
                       replay analysis (analyze.py, restarts.py, replay_probe.py), calibration fitters,
                       snapshots/ (frozen agent versions), results/ (one JSONL per batch), RESULTS.md
explanation.md         plain-language guide to the strategy, history and evaluation method
report.txt             submitted 2-page report
docs/REFERENCES.md     papers and repositories consulted
final/                 clean copy: course framework as shipped + agent + report
```

## Team & acknowledgements

Built by Atul Kumar with Parth Rathi.

Course project for COL333: Principles of Artificial Intelligence, IIT Delhi (2026).

The simulator harness (`a3.py`, `server.py`, `start.py`, `src/` except `src/student/agent.py`, `gibbs/` replay viewer, `my-formations/`, `scripts/`, `idl/`, `utils/`) was provided by the course staff as a fork of PY2D (CLSFramework). `HFO-master/` is the third-party Half Field Offense source from UT Austin LARG, kept for reference. Papers and team descriptions consulted (HELIOS, CYRUS, Gliders2d and others) are listed in [`docs/REFERENCES.md`](docs/REFERENCES.md).
