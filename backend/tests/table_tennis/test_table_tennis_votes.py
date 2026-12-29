"""The rallies most readings of the ball agree on, and the winner they give."""

import numpy as np
import pytest
from table_tennis_rally import FPS, SIZE, camera, film

from nitomatch.sports.table_tennis import events, votes
from nitomatch.sports.table_tennis.detect import Seen
from nitomatch.sports.table_tennis.events import Rally
from nitomatch.sports.table_tennis.reading import HIT, SERVE, Event
from nitomatch.sports.table_tennis.steady import Shake
from nitomatch.sports.table_tennis.table import LENGTH


def rally(f0, f1, winner=0, sure=0.8, how="out"):
    nowhere = np.zeros(3), np.zeros(2)
    ends = [Event(f0, SERVE, 0, *nowhere), Event(f1, HIT, 1, *nowhere)]
    return Rally(ends, 1.0, server=0, winner=winner, how=how, sure=sure)


def test_the_winner_is_the_one_most_readings_give():
    wrong, right = rally(100, 200, 0, 0.7, "net"), rally(103, 190, 1, 0.8, "out")
    (got,) = votes.agreed([[wrong], [right], [right], [wrong], [right]])
    assert (got.winner, got.how, got.f0) == (1, "out", 103)  # told as a reading that says so
    assert 0.5 < got.sure < 0.8  # two readings of five say otherwise


def test_readings_that_agree_leave_the_winner_as_sure_as_they_are():
    (got,) = votes.agreed([[rally(100 + k, 200, 1, 0.8)] for k in range(5)])
    assert got.winner == 1 and got.sure == pytest.approx(0.8) and got.f0 == 100


def test_a_rally_few_readings_have_is_none_and_one_the_first_missed_is_found():
    a, b, rare = rally(100, 200), rally(400, 480), rally(700, 730)
    got = votes.agreed([[a, rare], [a, b], [a, b, rare], [a, b], [a, b]])
    assert [r.f0 for r in got] == [100, 400]


def test_a_rally_some_readings_cut_in_two_is_told_once():
    whole, start, end = rally(100, 200), rally(100, 140), rally(150, 200)
    got = votes.agreed([[start, end], [whole], [whole], [start, end], [whole]])
    assert len(got) == 1


def test_a_winner_nobody_could_tell_stays_unknown():
    (got,) = votes.agreed([[rally(100, 200, None, 0.5)]] * 5)
    assert got.winner is None


def test_the_ball_is_moved_a_little_and_always_the_same_way():
    ball = [np.zeros((0, 3), np.float32), np.array([[50, 60, 0.9], [300, 20, 1.0]], np.float32)] * 40
    a, b, other = votes.nudged(ball, 1), votes.nudged(ball, 1), votes.nudged(ball, 2)
    assert [len(c) for c in a] == [len(c) for c in ball]
    assert all(np.array_equal(x, y) for x, y in zip(a, b))
    assert not np.array_equal(a[1], other[1])
    d = np.concatenate(a) - np.concatenate(ball)
    assert 0 < np.abs(d[:, :2]).max() < 6 * votes.MOVED_PX
    assert np.concatenate(a)[:, 2].max() <= 1.0
    assert ball[1][0, 0] == 50  # what was seen is left as it was
    assert votes.nudged([ball[0]] * 3, 1) is not None


def test_a_filmed_rally_is_read_once_by_the_vote():
    cam = camera()
    cands, players, _ = film(cam, after=(0.95, LENGTH + 1.6, 0.25))
    n = len(cands)
    seen = Seen(FPS, n, *SIZE, cands, np.ones(n, bool), np.zeros(0, int), Shake(None), [], np.zeros(0, int))
    parts, got = votes.rallies(seen, players, cam, events.reach_px(cam, FPS))
    assert len(parts) == 1 and len(got) == 1
    assert (got[0].server, got[0].winner) == (0, 0)
