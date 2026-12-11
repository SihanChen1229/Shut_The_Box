# Project process and findings

## What should an optimal move optimize?

The terminal result of a round is a score from 0 to 45. A score of 0 is a shut. When comparing two rounds on independent dice, whichever player has the lower score wins. That comparison depends on both policies and both sequences of rolls.

Three terminal utilities answer different questions.

| Goal | Utility for final score `s` |
| --- | --- |
| Lowest average score | `−s` |
| Highest shut probability | `1[s = 0]` |
| Beat a known opponent score `t` | `1[s < t] + 0.5 × 1[s = t]` |

The fixed-target policy is a model for playing after an opponent's score is known. A first player optimizing against an opponent who adapts to their score would need an explicit two-player model.

## Simulation and bridge

The UI sends commands to Python. The backend determines the number of dice, generates fair faces, and validates every move. The immutable state carries the open tile mask and the current dice, if any. A closing transition clears the dice so the round returns to the pre-roll phase. Mask zero finishes immediately. Before a roll, an open board is still active. After a roll, an open board with zero legal moves is terminal.

The action finder enumerates nonempty subsets of the open mask, grouped by their sums. Every legal action closes at least one tile. An independent combinations-based check tests every mask. The browser demo positions are explicit inputs. The report automatically finds a legal opening history for its example.

## Questions that shaped the implementation

| Question or first approach | What we observed | Decision |
| --- | --- | --- |
| Could the sum of open tiles represent the whole state? | Open sets {5} and {2,3} both sum to 5. With one die, the first accepts roll 5 and the second accepts 2, 3 and 5. | Keep individual tile identities in a nine-bit mask. |
| Would closing the most tiles make it easier to finish? | This heuristic averaged 24.15 exactly against random's 20.40, and its shut rate was lower. Every move on a given roll removes the same point total. Closing several small tiles can leave fewer ways to make future totals. | Keep the failed heuristic in the benchmark and test largest-tile-first and next-roll survival. |
| Would choosing the move most likely to survive the next roll solve the problem? | One-step survival averaged 11.13. Full score DP reached 11.02. Survival values continuing any round, even if the states you reach later tend to leave a high score. | Evaluate the expected terminal objective across the full remaining round. |
| Could we give every dice total equal weight? | With two dice, 7 has six ordered outcomes and 2 has one. A flat weight would give those totals equal influence. | Enumerate 6 or 36 equiprobable face outcomes, then group equal totals. |
| Does one policy optimize both mean score and shut rate? | A search over reachable states found a strict reversal. With 1, 2, 3, 4, 5, 6, 9 open on a roll of 7, 1 + 6 gives the lower attainable mean while 3 + 4 gives the higher attainable shut probability. | Show the example in the UI and expose the selected goal. |

The table records implemented comparisons and concrete modeling checks. The sum-only and uniform-total shortcuts are counterexamples, while the tile and survival heuristics were implemented and measured.

## Backward induction

For an open mask `S`, let `U(score)` be the terminal utility and `V(S)` its optimal pre-roll expected value.

```text
V(∅) = U(0)

V(S) = sum over rolls r of p(r | S) ×
       [ U(sum(S))                    if there are no legal moves
         max V(S minus A)             over legal subsets A otherwise ]
```

The maximization sits inside the dice average because the player observes the roll before choosing. Every child is a smaller mask, so the table fills from mask 0 to 511. The board has 512 possible masks and 511 reachable masks from the opening state. The sole unreachable mask is the board with only tile 1 closed, since the opening roll is at least 2. Enumerating all nonempty submasks across an \(n\)-tile board takes \(3^n - 2^n\) iterations. Move enumeration is cached and reused across objectives. Each objective stores one value per mask, plus shared legal-move data. The distribution analysis adds a vector of terminal-score probabilities to each board for each policy.

The branches in the demo position are reachable by rolling 7 and closing 7, rolling 8 and closing 8, then rolling 7. After the current move, each table column assumes optimal continuation for its own objective.

| Close | Best attainable average score | Best attainable shut probability |
| --- | ---: | ---: |
| 1 + 6 | **10.72** | 7.79% |
| 3 + 4 | 10.89 | **8.57%** |

## Evaluation design

Each trial samples a nine-step tape of two fair dice faces per step. All six policies use the same tape by roll index. When a policy needs one die, it reads the first face. Because the second face is ignored and future pairs are independent, each policy still has the correct marginal dice distribution. Random moves draw from a separate pseudorandom stream. The paired differences quantify the score change when policies face matched dice. The reported interval uses a normal approximation for their mean.

For a separate duel measure, each trial also runs a random player on an independent tape. This tests the ordinary comparison in which each player rolls their own dice. A paired comparison answers a different question because the scores share dice inputs. Both comparisons keep ties visible.

Exact policy evaluation propagates probability mass to terminal scores from every board. The 20,000-round estimates serve as a check against the exact values. The score DP recorded 15,509 wins, 491 ties and 4,000 losses against the independent random player. Its exact mean improves on next-roll survival by only 0.11 points. The large improvement over random and small improvement over a strong heuristic are both worth reporting.

## Scope and follow-up

- A single game result mixes luck and strategy. The exact score DP distribution still has a standard deviation of 7.77 points.
- The model fixes fair dice, nine tiles and a forced one-die threshold. Under optional dice choice, the solver would need an additional decision before the roll. Under biased dice, the probabilities would change.
- The opponent mode conditions on a fixed known score. A sequential multiplayer match would need states for player order and previous scores.
- Full enumeration is practical for nine tiles. Larger boards may warrant reachable-state search, pruning or approximation. Those approaches require their own accuracy and runtime comparisons.

References and implementation links are in the [project README](../README.md).
