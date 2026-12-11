"""Bellman optimization and terminal-score distributions."""

from dataclasses import dataclass
from functools import cache
from math import fsum, isclose
from random import Random

from game import FULL_MASK, MAX_SCORE, Rules, State, legal_actions, score, transition


@dataclass(frozen=True)
class Objective:
    kind: str
    target: int | None = None

    def __post_init__(self) -> None:
        if self.kind not in ("score", "shut", "target"):
            raise ValueError("Unknown objective.")
        if self.kind == "target":
            if type(self.target) is not int or not 0 <= self.target <= MAX_SCORE:
                raise ValueError("Opponent score must be an integer from 0 to 45.")
        elif self.target is not None:
            raise ValueError("Only the opponent objective needs a target.")

    def utility(self, final_score: int) -> float:
        if self.kind == "score":
            return -final_score
        if self.kind == "shut":
            return float(final_score == 0)
        return float(final_score < self.target) + 0.5 * (final_score == self.target)


SCORE = Objective("score")
SHUT = Objective("shut")


@dataclass(frozen=True)
class Policy:
    name: str
    objective: Objective | None = None

    @cache
    def action_weights(self, mask: int, total: int) -> tuple[tuple[int, float], ...]:
        actions = Rules.moves_by_total(mask)[total]
        if not actions:
            return ()
        if self.objective:
            values = value_table(self.objective)
            best = next_best(actions, mask, values)
        elif self.name == "largest":
            # Numeric mask order prioritizes the highest tile, then the next highest.
            best = max(actions)
        elif self.name == "most":
            best = max(actions, key=lambda move: (move.bit_count(), move))
        elif self.name == "survive":
            best = max(actions, key=lambda move: (round(survival(mask ^ move), 12), move))
        else:
            return tuple((action, 1 / len(actions)) for action in actions)
        return ((best, 1.0),)

    def choose(self, state: State, rng: Random) -> int:
        actions = self.action_weights(state.mask, state.total)
        return rng.choice(actions)[0] if len(actions) > 1 else actions[0][0]


RANDOM = Policy("random")
LARGEST = Policy("largest")
MOST = Policy("most")
SURVIVE = Policy("survive")
DP_SCORE = Policy("dp_score", SCORE)
DP_SHUT = Policy("dp_shut", SHUT)
POLICIES = (RANDOM, MOST, LARGEST, SURVIVE, DP_SCORE, DP_SHUT)


def next_best(actions: tuple[int, ...], mask: int, values: tuple[float, ...]) -> int:
    maximum = max(values[mask ^ action] for action in actions)
    return max(action for action in actions
               if isclose(values[mask ^ action], maximum, rel_tol=0, abs_tol=1e-12))


@cache
def survival(mask: int) -> float:
    if mask == 0:
        return 1.0
    return fsum(probability for total, probability in Rules.roll_probabilities(Rules.dice_count(mask))
                if Rules.moves_by_total(mask)[total])


@cache
def value_table(objective: Objective) -> tuple[float, ...]:
    """V(mask) is the best expected utility before rolling."""
    values = [objective.utility(0)]
    for mask in range(1, FULL_MASK + 1):
        stop_value = objective.utility(score(mask))
        moves = Rules.moves_by_total(mask)
        values.append(fsum(
            probability * (max(values[mask ^ action] for action in moves[total])
                           if moves[total] else stop_value)
            for total, probability in Rules.roll_probabilities(Rules.dice_count(mask))
        ))
    return tuple(values)


@cache
def distribution(policy: Policy, mask: int = FULL_MASK) -> tuple[float, ...]:
    """Terminal score probabilities for a fixed policy, before rolling."""
    result = [0.0] * (MAX_SCORE + 1)
    if mask == 0:
        result[0] = 1.0
        return tuple(result)
    for total, probability in Rules.roll_probabilities(Rules.dice_count(mask)):
        weights = policy.action_weights(mask, total)
        if not weights:
            result[score(mask)] += probability
        for action, weight in weights:
            for final_score, mass in enumerate(distribution(policy, mask ^ action)):
                result[final_score] += probability * weight * mass
    return tuple(result)


def metrics(pmf: tuple[float, ...]) -> dict:
    mean = fsum(final_score * mass for final_score, mass in enumerate(pmf))
    variance = fsum((final_score - mean)**2 * mass for final_score, mass in enumerate(pmf))
    return {"mean": mean, "shut": pmf[0], "sd": variance**0.5}


def ranked_actions(state: State, objective: Objective) -> list[dict]:
    actions = legal_actions(state)
    if not actions:
        return []
    values = value_table(objective)
    best = next_best(actions, state.mask, values)
    ranking = sorted(actions, key=lambda action: (
        round(values[state.mask ^ action], 12), action
    ), reverse=True)
    ranking.remove(best)
    ranking.insert(0, best)
    return [
        {
            "action": action,
            "objective_value": values[transition(state, action).mask] * (-1 if objective.kind == "score" else 1),
            "score_optimum": -value_table(SCORE)[transition(state, action).mask],
            "shut_optimum": value_table(SHUT)[transition(state, action).mask],
            "recommended": action == best,
        }
        for action in ranking
    ]
