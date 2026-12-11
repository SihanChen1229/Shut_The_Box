from itertools import combinations
from math import fsum
from random import Random
import unittest

from experiments import find_example, play, reachable_boards
from game import FULL_MASK, Rules, State, legal_actions, score, terminal_outcome, tiles, transition
from solver import DP_SCORE, DP_SHUT, POLICIES, Objective, distribution, ranked_actions, value_table


class RuleTests(unittest.TestCase):
    def test_dice_distribution_and_threshold(self):
        self.assertEqual(Rules.dice_count(0b000011), 1)  # 1 + 2 = 3
        self.assertEqual(Rules.dice_count(0b000111), 1)  # 1 + 2 + 3 = 6
        self.assertEqual(Rules.dice_count(0b001101), 2)  # 1 + 3 + 4 = 8
        weights = dict(Rules.roll_probabilities(2))
        self.assertAlmostEqual(sum(weights.values()), 1)
        self.assertAlmostEqual(weights[7], 6 * weights[2])
        self.assertEqual(len(Rules.roll_probabilities(1)), 6)

    def test_every_legal_subset_against_independent_combinations(self):
        for mask in range(1, FULL_MASK + 1):
            expected = [[] for _ in range(13)]
            numbers = tiles(mask)
            for count in range(1, len(numbers) + 1):
                for group in combinations(numbers, count):
                    total = sum(group)
                    if total <= 12:
                        expected[total].append(sum(1 << (n - 1) for n in group))
            actual = Rules.moves_by_total(mask)
            self.assertEqual([set(group) for group in actual], [set(group) for group in expected])

    def test_both_terminal_routes(self):
        self.assertIsNone(terminal_outcome(State(1)))
        blocked = State.rolled(1, (2,))
        self.assertEqual(terminal_outcome(blocked).score, 1)
        self.assertEqual(legal_actions(blocked), ())
        with self.assertRaises(ValueError):
            transition(blocked, 1)
        success = transition(State.rolled(1, (1,)), 1)
        self.assertTrue(terminal_outcome(success).shut)
        self.assertEqual(success.dice, ())

    def test_rejects_wrong_dice_count(self):
        with self.assertRaises(ValueError):
            State.rolled(FULL_MASK, (6,))
        with self.assertRaises(ValueError):
            State.rolled(1, (1, 1))

    def test_rejects_invalid_board_and_non_tile_actions(self):
        with self.assertRaises(ValueError):
            State(-1)
        with self.assertRaises(ValueError):
            transition(State.rolled(1, (1,)), True)


class SolverTests(unittest.TestCase):
    def test_score_distributions_match_bellman_values(self):
        for policy in POLICIES:
            d = distribution(policy)
            self.assertAlmostEqual(sum(d), 1)
            if policy.objective:
                utility = fsum(policy.objective.utility(s) * p for s, p in enumerate(d))
                self.assertAlmostEqual(value_table(policy.objective)[FULL_MASK], utility)

    def test_metric_reversal_is_strict_and_reachable(self):
        example = find_example(reachable_boards())
        state = State()
        for step in example["path"]:
            roll = State.rolled(state.mask, step["dice"])
            state = transition(roll, sum(1 << (n - 1) for n in step["close"]))
        self.assertEqual(state.mask, example["mask"])
        state = State.rolled(state.mask, example["dice"])
        best_score, best_shut = (ranked_actions(state, objective)[0]
                                 for objective in (DP_SCORE.objective, DP_SHUT.objective))
        self.assertEqual(tiles(best_score["action"]), (1, 6))
        self.assertEqual(tiles(best_shut["action"]), (3, 4))
        self.assertLess(best_score["score_optimum"], best_shut["score_optimum"])
        self.assertLess(best_score["shut_optimum"], best_shut["shut_optimum"])

    def test_target_zero_equals_half_shut_equity(self):
        against_zero = value_table(Objective("target", 0))
        shut_value = value_table(DP_SHUT.objective)
        for mask in range(FULL_MASK + 1):
            self.assertAlmostEqual(against_zero[mask], shut_value[mask] / 2)

    def test_identical_policy_can_finish_at_different_scores(self):
        first = play(DP_SCORE, ((6, 6),) * 9, Random(0))
        second = play(DP_SCORE, ((1, 1),) * 9, Random(0))
        self.assertNotEqual(first, second)
        self.assertLessEqual(max(first, second), score(FULL_MASK))


if __name__ == "__main__":
    unittest.main()
