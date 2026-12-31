"""Where a ball hit by the opponent would have bounced again, and how long that makes a serve or a return."""

import numpy as np
import pytest
from table_tennis_rally import FPS, camera, film, fly, read

from nitomatch.sports.table_tennis import second, stats
from nitomatch.sports.table_tennis.reading import BOUNCE, Event, Eye
from nitomatch.sports.table_tennis.table import BALL_R, LENGTH, NET_Y, length_of


@pytest.mark.parametrize("again", [(0.7, 2.2), (0.85, 2.74), (0.8, 3.2)])
def test_the_second_bounce_is_told_from_the_first_half_of_the_flight(again):
    eye = Eye(camera())
    a, b, T = np.array([0.6, 1.95, BALL_R]), np.array([*again, BALL_R]), 0.38
    path = fly(a, b, T, 401)
    leaves = (path[2] - path[0]) / (T / 200)
    came = np.array([leaves[0] / 0.75, leaves[1] / 0.75, -leaves[2] / 0.88])  # its spin slows it more than usual
    t = np.arange(1, int(0.55 * T * FPS) + 1) / FPS
    xy = eye.project(path[np.round(t / T * 400).astype(int)]) + np.random.default_rng(1).normal(0, 0.5, (len(t), 2))
    p = second.place(Event(0.0, BOUNCE, 1, a, eye.project(a)), came, t, xy, eye, FPS)
    assert np.hypot(*(p - b[:2])) < 0.15


def test_nothing_is_said_of_a_flight_that_makes_no_sense():
    eye = Eye(camera())
    b = Event(0.0, BOUNCE, 1, np.array([0.6, 1.95, BALL_R]), np.zeros(2))
    came = np.array([0.0, 3.0, -2.0])
    assert second.place(b, came, np.zeros(0), np.zeros((0, 2)), eye, FPS) is None  # nobody saw it
    t = np.arange(1, 9) / FPS
    here_and_there = eye.project(b.p) + np.random.default_rng(2).uniform(-90, 90, (len(t), 2))
    assert second.place(b, came, t, here_and_there, eye, FPS) is None  # no ball flies so
    gone = eye.project(fly(b.p, b.p + [0, -1.2, 0], 0.4, 401)[np.round(t / 0.4 * 400).astype(int)])
    assert second.place(b, came * [1, -1, 1], t, gone, eye, FPS) is None  # it goes back to the net


def test_every_bounce_of_a_rally_but_a_serves_first_one_has_its_next():
    cam = camera()
    cands, players, _ = film(cam, after=(0.95, LENGTH + 1.6, 0.25))
    (rally,) = read(cam, cands, players)
    for e in rally.events:
        assert (e.again is not None) == (e.kind == BOUNCE)
        if e.kind == BOUNCE:
            assert abs(e.again[1] - NET_Y) > abs(e.p[1] - NET_Y)


def test_the_four_lengths():
    assert length_of(LENGTH - 0.14, 4.5) == length_of(0.14, None) == "long"
    assert length_of(1.7, LENGTH - 0.12) == length_of(1.0, 0.12) == "short"
    assert length_of(1.9, LENGTH - 0.08) == length_of(1.9, LENGTH + 0.08) == length_of(0.8, -0.08) == "two_bounces"
    assert length_of(LENGTH - 0.16, LENGTH + 0.5) == length_of(0.6, -0.12) == "neutral"
    assert length_of(1.9, None) is None


def test_what_became_of_each_length_and_each_height():
    def hit(n, side, kind, length, over):
        landing = {"depth": "short", "lane": "left", "length": length}
        return {"n": n, "side": side, "end": side, "kind": kind, "landing": landing, "net_clearance_m": over}

    hits = [
        hit(1, 0, "serve", "two_bounces", 0.05),
        hit(2, 1, "push", "neutral", 0.25),
        hit(3, 0, "topspin", None, 0.1),
    ]
    point = {"t0": 0, "t1": 1, "server": 0, "winner": 0, "how": "winner", "strokes": 3, "hits": hits,
             "score_before": {"points": [0, 0]}}  # fmt: skip
    st = stats.compute([point])
    assert st["0"]["serve_lengths"]["two_bounces"] == {"n": 1, "won": 1, "answered": 1, "attacked": 0}
    assert st["1"]["receive_lengths"]["neutral"] == {"n": 1, "won": 0, "answered": 1, "attacked": 1}
    for name in ("receive", "push"):
        high = st["1"]["heights"][name]
        assert high["value"] == 0.25 and high["at"]["high"] == {"n": 1, "won": 0, "answered": 1, "attacked": 1}
    assert st["0"]["heights"]["push"]["value"] is None
    # the score says the other player served: the serve and the return are nobody's, the push is still one
    st = stats.compute([{**point, "server": 1}])
    assert st["0"]["serve_lengths"]["two_bounces"]["n"] == st["1"]["receive_lengths"]["neutral"]["n"] == 0
    assert st["1"]["heights"]["receive"]["at"]["high"]["n"] == 0 and st["1"]["heights"]["push"]["at"]["high"]["n"] == 1
