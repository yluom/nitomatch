"""The rallies read several times over, and what most of the readings say.

The path of a ball seen on thirty pictures a second hangs by a thread: a candidate half a pixel away moves a bounce to
the next frame, or makes one more of it, and the point goes to the other player. The place the network gives is not
that exact, and the same video read on another computer does not give quite the same. So the ball is read again a few
times, each candidate moved by about what it may be wrong by. A rally is one when more than half of the readings have
it, and its winner is the one they agree on: what holds by a thread changes from one reading to the next, what was
seen well does not. How much they agree is also a better measure of how sure the winner is.
"""

from __future__ import annotations

from dataclasses import replace

import numpy as np

from nitobad.cancel import checkpoint

from . import events
from .events import Rally, Stretch

READINGS = 5  # the first one is of the ball as it was seen; more change little
MOVED_PX, MOVED_PEAK = 0.35, 0.08  # what a candidate is moved by: its place, and its peak in proportion
SAME = 0.5  # two readings have the same rally when they share more than this part of the shorter one
SUREST = 0.98  # what one reading may say


def rallies(seen, players, cam, reach: float) -> tuple[list[Stretch], list[Rally]]:
    """The ball by stretch of video, as it was seen, and the rallies most readings of it have, in time order."""
    first: list[Stretch] = []
    readings = []
    for k in range(READINGS):
        checkpoint()
        again = seen if k == 0 else replace(seen, ball=nudged(seen.ball, k))
        parts, zone = events.follow_ball(again, cam, reach)
        readings.append(events.rallies(parts, zone, again.ball, players, cam, seen.fps, reach))
        first = first or parts
    return first, agreed(readings)


def nudged(ball: list[np.ndarray], seed: int) -> list[np.ndarray]:
    """The candidates of every frame, each a little beside its place. The same `seed` gives the same."""
    sizes = [len(c) for c in ball]
    if not sum(sizes):
        return ball
    rng = np.random.default_rng(seed)
    every = np.concatenate([c for c in ball if len(c)]).copy()
    every[:, :2] += rng.normal(0.0, MOVED_PX, (len(every), 2))
    every[:, 2] = np.minimum(every[:, 2] * np.exp(rng.normal(0.0, MOVED_PEAK, len(every))), 1.0)
    return np.split(every, np.cumsum(sizes)[:-1])


def agreed(readings: list[list[Rally]]) -> list[Rally]:
    """The rallies more than half of the `readings` have. Each is told as the first reading that gives it to the
    winner they agree on."""
    groups: list[dict[int, Rally]] = []  # one rally: by reading, what it says of it
    for k, found in enumerate(readings):
        for r in found:
            free = [g for g in groups if k not in g]
            g = max(free, key=lambda g: _shared(_first(g), r), default=None)
            if g is not None and _shared(_first(g), r) > SAME * min(_long(_first(g)), _long(r)):
                g[k] = r
            else:
                groups.append({k: r})
    out: list[Rally] = []
    for g in sorted(groups, key=len, reverse=True):
        if 2 * len(g) <= len(readings):
            break
        r = _told(list(g.values()))
        if all(_shared(r, o) <= 0 for o in out):
            out.append(r)
    return sorted(out, key=lambda r: r.f0)


def _told(same: list[Rally]) -> Rally:
    odds = sum(map(_odds, same)) / len(same)
    for r in same:
        if odds and r.winner == int(odds > 0):
            return replace(r, sure=float(1.0 / (1.0 + np.exp(-abs(odds)))))
    return same[0]


def _odds(r: Rally) -> float:
    """That end 1 won, in log odds."""
    if r.winner is None:
        return 0.0
    sure = min(max(r.sure, 0.5), SUREST)
    return float(np.log(sure / (1.0 - sure))) * (1 if r.winner else -1)


def _first(g: dict[int, Rally]) -> Rally:
    return next(iter(g.values()))


def _long(r: Rally) -> float:
    return r.f1 - r.f0


def _shared(a: Rally, b: Rally) -> float:
    """Frames the two have in common, less than none when they are apart."""
    return min(a.f1, b.f1) - max(a.f0, b.f0)
