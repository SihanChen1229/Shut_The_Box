"""Reproduce the policy comparison with python3 experiments.py."""

import argparse
from collections import deque
import json
from pathlib import Path
from random import Random
from statistics import mean, stdev

from game import FULL_MASK, State, Rules, legal_actions, terminal_outcome, tiles, transition
from solver import DP_SCORE, DP_SHUT, POLICIES, RANDOM, SCORE, SHUT, distribution, metrics, ranked_actions


def play(policy, tape, action_rng):
    state = State()
    for pair in tape:
        rolled = State.rolled(state.mask, pair[:Rules.dice_count(state.mask)])
        outcome = terminal_outcome(rolled)
        if outcome:
            return outcome.score
        state = transition(rolled, policy.choose(rolled, action_rng))
        if state.mask == 0:
            return 0
    raise AssertionError("Nine rolls are enough because every move closes at least one tile.")


def dice_pairs(n, rng):
    return tuple((rng.randint(1, 6), rng.randint(1, 6)) for _ in range(n))


def reachable_boards():
    """Return example legal histories to every board reachable from all nine tiles."""
    paths = {FULL_MASK: []}
    pending = deque([FULL_MASK])
    while pending:
        mask = pending.popleft()
        if not mask:
            continue
        count = Rules.dice_count(mask)
        for total, _ in Rules.roll_probabilities(count):
            first = max(1, total - 6)
            dice = (total,) if count == 1 else (first, total - first)
            state = State.rolled(mask, dice)
            for action in legal_actions(state):
                child = transition(state, action).mask
                if child not in paths:
                    paths[child] = paths[mask] + [{"dice": dice, "close": tiles(action)}]
                    pending.append(child)
    return paths


def find_example(paths):
    """Find a strict ranking reversal large enough to present at two decimals."""
    candidates = []
    for mask, path in paths.items():
        if not mask:
            continue
        count = Rules.dice_count(mask)
        for total, _ in Rules.roll_probabilities(count):
            if len(Rules.moves_by_total(mask)[total]) < 2:
                continue
            first = max(1, total - 6)
            dice = (total,) if count == 1 else (first, total - first)
            state = State.rolled(mask, dice)
            a = ranked_actions(state, SCORE)[0]
            b = ranked_actions(state, SHUT)[0]
            score_gap = b["score_optimum"] - a["score_optimum"]
            shut_gap = b["shut_optimum"] - a["shut_optimum"]
            if score_gap > 0.05 and shut_gap > 0.005:
                candidates.append((len(path), len(tiles(mask)), -shut_gap, mask, dice, a, b))
    _, _, _, mask, dice, a, b = min(candidates, key=lambda row: row[:5])
    return {
        "mask": mask, "open": tiles(mask), "dice": dice, "path": paths[mask],
        "dp_score": {**a, "close": tiles(a["action"])},
        "dp_shut": {**b, "close": tiles(b["action"])},
    }


def average_ci(values):
    average = mean(values)
    margin = 1.96 * stdev(values) / len(values)**0.5
    return [average - margin, average + margin]


def compare_scores(scores, baseline):
    wins = sum(score < other for score, other in zip(scores, baseline))
    ties = sum(score == other for score, other in zip(scores, baseline))
    return {"wins": wins, "ties": ties, "losses": len(scores) - wins - ties}


def evaluate(trials, seed):
    paired_rng, opponent_rng, action_rng = Random(seed), Random(seed + 1), Random(seed + 2)
    paired = {policy.name: [] for policy in POLICIES}
    independent_random = []
    for _ in range(trials):
        tape = dice_pairs(9, paired_rng)
        for policy in POLICIES:
            paired[policy.name].append(play(policy, tape, action_rng))
        independent_random.append(play(RANDOM, dice_pairs(9, opponent_rng), action_rng))

    report = {}
    for policy in POLICIES:
        scores = paired[policy.name]
        pmf = distribution(policy)
        report[policy.name] = {
            "exact": {**metrics(pmf), "distribution": pmf},
            "simulated": {"mean": mean(scores), "shut": scores.count(0) / trials},
        }
        if policy != RANDOM:
            improvements = [base - mine for base, mine in zip(paired["random"], scores)]
            report[policy.name]["paired_gain"] = {
                "mean": mean(improvements), "ci95": average_ci(improvements),
                **compare_scores(scores, paired["random"]),
            }
            report[policy.name]["independent_duel"] = compare_scores(scores, independent_random)

    paths = reachable_boards()
    return {
        "trials": trials, "seed": seed, "policies": report, "board_masks": FULL_MASK + 1,
        "reachable_masks": len(paths), "example": find_example(paths),
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--trials", type=int, default=20000)
    parser.add_argument("--seed", type=int, default=20261211)
    parser.add_argument("--output", type=Path, default=Path(__file__).with_name("web") / "results.json")
    args = parser.parse_args()
    if args.trials < 2:
        parser.error("--trials must be at least 2")
    report = evaluate(args.trials, args.seed)
    args.output.write_text(json.dumps(report, indent=2) + "\n")
    for name, policy in report["policies"].items():
        print(f'{name:10} exact mean {policy["exact"]["mean"]:6.3f}  P(shut) {policy["exact"]["shut"]:6.2%}'
              f'  simulated mean {policy["simulated"]["mean"]:6.3f}  P(shut) {policy["simulated"]["shut"]:6.2%}')
    print("Objective reversal:", report["example"])
