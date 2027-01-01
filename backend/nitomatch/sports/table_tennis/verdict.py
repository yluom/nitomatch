"""Who won a rally, weighed with all that is known of its end.

The judge of the endings (ending.py) looks at the ball after the last bounce read. That bounce is often the one read
wrong, and the rest of the rally tells: a flight that fits badly, a ball that came too fast, a bounce on the edge of the
table, something read after it. Each of these says a little; how much was learnt (a logistic regression) from the points
of nine club matches whose winners were read on the umpire's board.

How well a flight fits and how strong the ball is depend on the video, its light and its compression: they are
compared with what is usual in the same match. A video of a few rallies has no usual: the judge alone decides there.
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np

from .ending import Ending
from .reading import HIT, SERVE, Event
from .table import LENGTH, WIDTH

ENOUGH = 10  # rallies, to know what is usual in a match
ALONE, READ = 0.5, 0.2  # before that: what the judge of the endings is worth, and the last bounce read, in log odds
WORTHLESS = -15.0  # a way to end this far behind the best one is out of the question
WAITED_S = 8.0  # seen for longer after the bounce, nothing more is learnt
SUREST = 0.95
# mean, spread and weight of each number, in log odds that the player at the last bounce lost the point
START = 1.3144
WEIGHTS = np.array(
    [
        (0.88684, 1.3542, +0.5468),  # the judge's odds that the player at the last bounce lost
        (0.62983, 0.48285, -0.1141),  # that bounce is at end 1
        (0.12081, 1.6142, -0.07004),  # the judge's odds, by end
        (-8.246, 6.1576, -0.1606),  # worth of: the ball left alone
        (-8.1744, 5.0552, +0.1639),  # ... given back in the net
        (-4.181, 5.0611, +0.1875),  # ... given back out
        (-8.8348, 4.668, +0.03695),  # ... given back good
        (-12.705, 4.3978, -0.06352),  # the bounce was none, the ball in the net
        (-10.796, 5.8476, -0.3492),  # ... the ball out
        (0.82373, 0.38105, +0.4489),  # something read after the bounce
        (-0.033066, 0.11128, -0.06271),  # fit of the flight to the bounce, against the match's
        (0.019165, 0.12895, +0.2489),  # whether the ball left the bounce as a ball does
        (4.3719, 2.2731, -0.1247),  # strokes
        (0.39385, 0.16375, -0.5506),  # seconds of the flight to the bounce
        (9.7545, 5.3531, -0.07957),  # its speed
        (0.53095, 0.36428, -0.3141),  # metres from the bounce to an end line
        (0.44051, 0.20381, -0.1397),  # ... to a side line
        (-0.1967, 0.37866, +0.6289),  # fit of the bounce, against the match's
        (-0.034875, 0.31124, +0.2781),  # score of the rally per event, against the match's
        (2.5234, 1.5975, -0.04243),  # seconds seen after the bounce
    ]
)
USUAL = [10, 17, 18]  # those compared with the match's


@dataclass
class Case:
    """A rally as it was read, before its end is decided."""

    events: list[Event]
    last: int  # its last bounce read
    got: Ending
    numbers: np.ndarray

    def alone(self) -> float:
        """How likely the player at the last bounce lost the point, for the judge alone."""
        return _share(ALONE * _odds(self.got.lost) + READ)


def _odds(p: float) -> float:
    return float(np.log(p / (1.0 - p)))


def _share(odds: float) -> float:
    return float(1.0 / (1.0 + np.exp(-odds)))


def case(events: list[Event], last: int, got: Ending, until: float, score: float, fps: float) -> Case:
    """`until`: the seconds up to which the pictures are this rally's; `score`: of its path (reading.py)."""
    a, b = events[last - 1], events[last]
    odds, best = _odds(got.lost), max(got.worth.values())
    numbers = [
        odds,
        b.end,
        odds if b.end else -odds,
        *(max(WORTHLESS, got.worth[way] - best) for way in sorted(got.worth)),
        len(events) > last + 1,
        a.fit,
        b.tail or 0.0,
        sum(e.kind in (SERVE, HIT) for e in events),
        (b.f - a.f) / fps,
        a.speed,
        min(b.p[1], LENGTH - b.p[1]),
        min(b.p[0], WIDTH - b.p[0]),
        b.fit,
        score / len(events),
        min(WAITED_S, until - b.f / fps),
    ]
    return Case(list(events), last, got, np.array(numbers, float))


def lost(cases: list[Case]) -> list[float]:
    """For each rally of a match, how likely the player at its last bounce lost the point."""
    if len(cases) < ENOUGH:
        return [c.alone() for c in cases]
    x = np.array([c.numbers for c in cases])
    x[:, USUAL] -= np.median(x[:, USUAL], axis=0)
    mean, spread, weight = WEIGHTS.T
    odds = START + (x - mean) / spread @ weight
    return [float(np.clip(_share(o), 1.0 - SUREST, SUREST)) for o in odds]
