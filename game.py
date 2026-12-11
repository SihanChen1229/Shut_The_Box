"""The rules shared by the simulator, browser and solver."""

from dataclasses import dataclass
from functools import cache
from itertools import product
from collections import Counter
from random import Random

TILE_COUNT = 9
FULL_MASK = (1 << TILE_COUNT) - 1
MAX_SCORE = sum(range(1, TILE_COUNT + 1))


@cache
def tiles(mask: int) -> tuple[int, ...]:
    return tuple(n for n in range(1, TILE_COUNT + 1) if mask & (1 << (n - 1)))


@cache
def score(mask: int) -> int:
    return sum(tiles(mask))


class Rules:
    """The game forces one die when the open tiles sum to six or less."""

    @staticmethod
    def dice_count(mask: int) -> int:
        return 1 if score(mask) <= 6 else 2

    @staticmethod
    @cache
    def roll_probabilities(dice_count: int) -> tuple[tuple[int, float], ...]:
        totals = Counter(map(sum, product(range(1, 7), repeat=dice_count)))
        return tuple((total, count / 6**dice_count) for total, count in sorted(totals.items()))

    @staticmethod
    @cache
    def moves_by_total(mask: int) -> tuple[tuple[int, ...], ...]:
        """Index legal subsets by their total once per board."""
        groups = [[] for _ in range(13)]
        subset = mask
        while subset:
            total = score(subset)
            if total <= 12:
                groups[total].append(subset)
            subset = (subset - 1) & mask
        return tuple(tuple(group) for group in groups)


@dataclass(frozen=True)
class State:
    mask: int = FULL_MASK
    dice: tuple[int, ...] = ()

    def __post_init__(self) -> None:
        if type(self.mask) is not int or not 0 <= self.mask <= FULL_MASK:
            raise ValueError("Board mask must be an integer from 0 to 511.")
        if not isinstance(self.dice, tuple):
            raise ValueError("Store roll faces as a tuple.")
        if self.dice and (
            self.mask == 0
            or len(self.dice) != Rules.dice_count(self.mask)
            or any(type(face) is not int or not 1 <= face <= 6 for face in self.dice)
        ):
            raise ValueError("Dice do not match the current board.")

    @property
    def total(self) -> int:
        return sum(self.dice)

    @classmethod
    def rolled(cls, mask: int, dice: tuple[int, ...]) -> "State":
        if not dice:
            raise ValueError("A rolled state needs dice faces.")
        return cls(mask, dice)

    def roll(self, rng: Random) -> "State":
        if self.mask == 0 or self.dice:
            raise ValueError("You can only roll on an open board before choosing tiles.")
        dice = tuple(rng.randint(1, 6) for _ in range(Rules.dice_count(self.mask)))
        return State.rolled(self.mask, dice)


def legal_actions(state: State) -> tuple[int, ...]:
    return Rules.moves_by_total(state.mask)[state.total]


def transition(state: State, action: int) -> State:
    if type(action) is not int or action not in legal_actions(state):
        raise ValueError("Choose open tiles whose sum equals the roll.")
    return State(state.mask ^ action)


@dataclass(frozen=True)
class Outcome:
    score: int

    @property
    def shut(self) -> bool:
        return self.score == 0


def terminal_outcome(state: State) -> Outcome | None:
    if state.mask == 0 or (state.dice and not legal_actions(state)):
        return Outcome(score(state.mask))
    return None
