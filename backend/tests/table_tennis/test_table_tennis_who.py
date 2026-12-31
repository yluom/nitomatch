"""Who stands at which end, told from the outfits: shirts that differ, shirts alike, a light turned on."""

from types import SimpleNamespace

import numpy as np

from nitomatch.sports.table_tennis.who import swapped

POINTS, EVERY = 40, 300  # a point starts every this many frames
BINS = 48


def film(near, far, noise, seed=0):
    """Players whose outfits at the two ends are `near(i)` and `far(i)` during point `i`, seen five times a point."""
    rng = np.random.default_rng(seed)
    at = np.array([i * EVERY + 20 * k for i in range(POINTS) for k in range(5)])
    looks = np.zeros((2, len(at), BINS))
    for j, f in enumerate(at):
        if j % 5 == 0:  # how a point is seen: the pose, the light, who walks behind
            off = rng.normal(0.0, noise, (2, BINS))
        for end, look in enumerate((near, far)):
            looks[end, j] = np.clip(look(f // EVERY) + off[end], 0.0, None)
    spans = [(i * EVERY, i * EVERY + 80) for i in range(POINTS)]
    return SimpleNamespace(looks=looks, look_at=at, side=np.array([0, 1])), spans


def outfit(seed):
    return np.random.default_rng(seed).uniform(0.4, 1.0, BINS)


ONE, OTHER = outfit(1), outfit(2)
ALIKE = 0.7 * ONE + 0.3 * OTHER  # nearly the same shirt as ONE
CHANGED = [(i // 14) % 2 == 1 for i in range(POINTS)]


def match(a, b, changed=CHANGED):
    return (lambda i: b if changed[i] else a), (lambda i: a if changed[i] else b)


def right(got, changed=CHANGED):
    """The share of the points put with those of the same ends, whichever group has which name."""
    same = np.mean([g[0] == c for g, c in zip(got, changed)])
    return max(same, 1 - same)


def test_shirts_that_differ_tell_the_ends():
    got = swapped(*film(*match(ONE, OTHER), 0.05))
    assert right(got) == 1 and min(g[1] for g in got) > 0.9


def test_shirts_alike_still_tell_the_ends_when_the_points_follow_one_another():
    got = swapped(*film(*match(ONE, ALIKE), 0.09))
    assert all(g is not None for g in got)
    assert right(got) > 0.9


def test_the_same_shirts_say_next_to_nothing():
    for seed in range(4):
        got = swapped(*film(*match(ONE, ONE), 0.09, seed))
        assert all(g is None or g[1] < 0.75 for g in got)


def test_a_light_turned_on_is_not_a_change_of_ends():
    lamp = np.linspace(0.0, 0.5, BINS)
    lit = [i >= 20 for i in range(POINTS)]
    got = swapped(*film(lambda i: ONE + lamp * lit[i], lambda i: OTHER + lamp * lit[i], 0.05))
    assert got == [None] * POINTS
