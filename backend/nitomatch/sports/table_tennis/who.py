"""Who stands at which end, from the outfits.

The score says when the players change ends, but it is read from the points and may be wrong; the colours of a shirt
and shorts are not. For every point, the outfit seen at end A and the one seen at end B make one description; over
the video these descriptions fall in two groups when the players changed ends, in one when they did not. The groups
do not say who is who (that comes from the score, or from the owner), only that two points of the same group have the
same player at the camera's end.

Two groups are always found, so they must prove themselves: they lie far apart, or, the shirts being alike, they hold
together in time. The players stay where they are for a whole game: groups made of the colours alone that follow one
another in long runs are not luck, and the share of the points out of their run says how far to trust them.
"""

from __future__ import annotations

import numpy as np

MIN_APART = 1.6  # distance between the two groups, in spreads of a group: from here they need no other proof
ALIKE = 0.5  # what changes at one end may look this much like what changes at the other (a cosine): shirts close to one
# another leave room for the light. More is a light turned on, not a change of ends
AROUND = 3  # points before, and after, that a point is compared with


def _look(players, end: int, f0: int, f1: int) -> np.ndarray | None:
    """The outfit(s) of an end during a point: square root of the mean histogram (Hellinger's space)."""
    if players.looks is None or not players.looks.shape[2]:
        return None
    a, b = np.searchsorted(players.look_at, [f0 - 25, f1 + 25])
    rows = [players.looks[s, a:b].astype(np.float64) for s in range(len(players.side)) if int(players.side[s]) == end]
    x = np.concatenate(rows) if rows else np.zeros((0, 1))
    x = x[np.isfinite(x[:, 0])]
    if len(x) < 2:
        return None
    m = np.median(x, axis=0)
    return np.sqrt(np.clip(m, 0, None) / max(m.sum(), 1e-9))


def _two_groups(X: np.ndarray) -> np.ndarray | None:
    """The best split of the points in two groups of at least two (two means, started from every pair of points: a
    point seen badly must not make a group of its own)."""
    best = None
    gap = np.linalg.norm(X[:, None] - X[None], axis=2)
    for i in range(len(X)):
        for j in range(i + 1, len(X)):
            lab = gap[j] < gap[i]
            for _ in range(10):
                if min(lab.sum(), (~lab).sum()) < 2:
                    break
                d = np.stack([np.linalg.norm(X - X[lab == g].mean(axis=0), axis=1) for g in (False, True)])
                new = d[1] < d[0]
                if (new == lab).all():
                    break
                lab = new
            if min(lab.sum(), (~lab).sum()) < 2:
                continue
            within = sum(np.linalg.norm(X[lab == g] - X[lab == g].mean(axis=0), axis=1).sum() for g in (False, True))
            if best is None or within < best[0]:
                best = (within, lab)
    return None if best is None else best[1]


def _in_runs(lab: np.ndarray) -> float:
    """How well the two groups hold together in time, whoever is in them: 1 when every point is of the group of those
    around it, 0 when no more often than if the points were shuffled."""
    n = len(lab)
    near = np.abs(np.subtract.outer(np.arange(n), np.arange(n)))
    near = (near > 0) & (near <= AROUND)
    other = (near & (lab[:, None] != lab[None])).sum(axis=1) / near.sum(axis=1)
    alone = np.where(other == 0.5, 0.5, other > 0.5).sum() + 1.0  # one more: a few points prove little
    luck = 2.0 * lab.mean() * (1.0 - lab.mean())
    return float(np.clip(1.0 - alone / (n * luck), 0.0, 1.0))


def swapped(players, spans: list[tuple[int, int]]) -> list[tuple[bool, float] | None]:
    """For each point (first and last frame): which of the two ways of standing it shows, and how sure that is. Which
    of them is the start's is not told: one point seen badly must not turn all the others round. None where the outfits
    do not tell."""
    out: list[tuple[bool, float] | None] = [None] * len(spans)
    looks = [(_look(players, 0, a, b), _look(players, 1, a, b)) for a, b in spans]
    idx = [i for i, (p, q) in enumerate(looks) if p is not None and q is not None]
    if len(idx) < 4:
        return out
    X = np.array([np.r_[looks[i][0], looks[i][1]] for i in idx])
    lab = _two_groups(X)
    if lab is None:
        return out
    m0, m1 = X[~lab].mean(axis=0), X[lab].mean(axis=0)
    spread = float(np.sqrt(np.mean([np.sum((x - (m1 if g else m0)) ** 2) for x, g in zip(X, lab)])))
    apart = float(np.linalg.norm(m1 - m0)) / max(spread, 1e-6)
    # the player leaving one end arrives at the other: what changes at one end is the opposite of what changes at the
    # other, while a light turned on changes both the same way
    near, far = np.split(m1 - m0, 2)
    same = float(near @ far) / max(float(np.linalg.norm(near) * np.linalg.norm(far)), 1e-9)
    if same > ALIKE:
        return out
    trust = 1.0 if apart >= MIN_APART and same < 0 else _in_runs(lab)
    for j, i in enumerate(idx):
        d0, d1 = np.linalg.norm(X[j] - m0), np.linalg.norm(X[j] - m1)
        sure = 0.5 + 0.49 * trust * min(1.0, 2.0 * abs(d0 - d1) / max(d0 + d1, 1e-9))
        out[i] = (bool(lab[j]), float(sure))
    return out
