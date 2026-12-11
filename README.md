# Shut the Box Strategy Lab

Play the traditional dice game in your browser, compare legal moves for three objectives, and reproduce a policy comparison from 20,000 simulated rounds per policy. The backend uses finite-horizon dynamic programming and the Python standard library.

## Run in VS Code

Open this folder in VS Code. In its integrated terminal, run:

```bash
python3 server.py
```

Open [http://127.0.0.1:8000](http://127.0.0.1:8000). Use Python 3.10 or later. No packages, npm, or internet connection are required. If port 8000 is in use, run `python3 server.py --port 8001` and open the address printed in the terminal. The included VS Code debug configuration works with the Python Debugger extension.

## How to play and demo

1. Click **Roll dice**. With tiles 1–9 initially open, choose any subset whose sum matches the roll. Select tiles manually or choose a combination in **Move advisor**, then click **Close tiles**.
2. Keep rolling until no subset matches or every tile is closed. The score is the sum left open. Lower scores win in a score comparison. If the open sum is 6 or less, the game uses one die.
3. Click **Load demo position**. With 1, 2, 3, 4, 5, 6, 9 open and a roll of 7, **Lowest average score** chooses 1 + 6. Switch to **Highest shut probability** and it chooses 3 + 4.
4. **Beat a known opponent score** uses 1 point of utility for a win, half for a tie and zero for a loss. Try an opponent score of 0. The only possible positive equity comes from tying at zero, so the ranking matches the shut objective.

## Code map

| Location | Responsibility |
| --- | --- |
| [game.py](game.py) | Immutable `State`, `Rules`, `Outcome`, action finder, state transition and terminal outcome |
| [solver.py](solver.py) | Random and heuristic policies, Bellman tables, action rankings and terminal score distributions |
| [experiments.py](experiments.py) | Seeded trials, paired effects, independent duels and search for a reachable ranking reversal |
| [server.py](server.py) | Local JSON API for new game, roll, close and inspect |
| [web/](web/) | Interactive board, advisor and results |
| [tests/](tests/) | Exhaustive subset check and regression tests |
| [Process and findings](docs/PROCESS.md) | Design decisions, failed heuristic, analysis and limitations |
| [中文讲稿与演示流程](docs/PRESENTER_ZH.md) | Presentation cues, exact examples and discussion questions |

## Reproduce the results

```bash
python3 -m unittest discover -s tests -v
python3 experiments.py --trials 20000 --seed 20261211
```

The second command rewrites [web/results.json](web/results.json). The Results section reads that file. Exact figures come from enumerating outcomes under fair dice. Simulation columns are sample estimates.

| Policy | Exact average score ↓ | Exact shut probability ↑ | Simulated average | Simulated shut |
| --- | ---: | ---: | ---: | ---: |
| Random legal move | 20.40 | 2.37% | 20.35 | 2.38% |
| Most tiles first | 24.15 | 1.13% | 24.00 | 1.09% |
| Largest tile first | 11.24 | 9.48% | 11.20 | 9.46% |
| Next-roll survival | 11.13 | 9.52% | 11.09 | 9.56% |
| DP · lowest average | **11.02** | 9.72% | 10.98 | 9.86% |
| DP · highest shut | 11.06 | **9.76%** | 11.02 | 9.90% |

The score DP lowered the paired mean by **9.37 points** versus random (approximate 95% CI 9.24–9.50). In independent dice comparisons, it scored lower **77.5%** of the time, tied **2.5%** and scored higher **20.0%**. Its exact shut probability is **9.72%** and its final score standard deviation is **7.77 points**, so a strong policy still has substantial outcome variation.

## References

- [Yale CPSC 474, Assignment 2](https://zoo.cs.yale.edu/classes/cs474/f2022/Assignments/shut_the_box.html) documents the forced one-die threshold and a sequential two-player objective. This lab models one round with an optional fixed opponent score.
- [kleinpanic/shut-the-box-optimal-strategy](https://github.com/kleinpanic/shut-the-box-optimal-strategy) is a reference for a bitmask-based move advisor with multiple objectives. Its one-die rule allows a choice. This project's implementation uses a forced rule, a playable round and a seeded policy comparison.
- [shariholden/Shut-the-box](https://github.com/shariholden/Shut-the-box) illustrates a Monte Carlo comparison between random play and tile-priority heuristics. The figures above come from this project’s rules and trials.
