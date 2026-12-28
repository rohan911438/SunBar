"""When each half-hour round closes and opens. Times are Unix seconds."""
from dataclasses import dataclass

from .protocol import round_id

PERIOD = 1800
CLOSE_BEFORE = 15 * 60     # commits must be on chain by boundary - 15 min
REVEAL_BEFORE = 10 * 60    # the sealed message opens at boundary - 10 min

# drand quicknet, the beacon Bittensor timelocks against
DRAND_GENESIS = 1692803367
DRAND_SECONDS = 3


def drand_round_at(t):
    """First beacon published at or after t."""
    t = int(t)
    return 1 if t <= DRAND_GENESIS else -(-(t - DRAND_GENESIS) // DRAND_SECONDS) + 1


def drand_time(rnd):
    return DRAND_GENESIS + (rnd - 1) * DRAND_SECONDS


@dataclass(frozen=True)
class Round:
    boundary: int

    def __post_init__(self):
        round_id(self.boundary)    # raises unless on a half hour

    @property
    def id(self):
        return round_id(self.boundary)

    @property
    def close(self):
        return self.boundary - CLOSE_BEFORE

    @property
    def reveal(self):
        return self.boundary - REVEAL_BEFORE

    @property
    def reveal_round(self):
        return drand_round_at(self.reveal)


def next_open(now):
    """The first round that still accepts commits at `now`."""
    b = (int(now) // PERIOD + 1) * PERIOD
    while now >= b - CLOSE_BEFORE:
        b += PERIOD
    return Round(b)
