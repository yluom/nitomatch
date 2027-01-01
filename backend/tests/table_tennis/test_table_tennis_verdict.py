"""Who won a rally: what the rest of the rally adds to the judge of the endings, and the way it is written."""

from dataclasses import replace

import numpy as np
import pytest

from nitomatch.sports.table_tennis import analyse, ending, events, scoring, verdict
from nitomatch.sports.table_tennis.reading import BOUNCE, HIT, SERVE, SERVED, Event, Eye
from nitomatch.sports.table_tennis.table import LENGTH
from table_tennis_rally import camera

FPS = 30.0


def at(f, kind, end, y, **more):
    return Event(f, kind, end, np.array([0.7, y, 0.0]), np.zeros(2), **{"fit": 0.95, "speed": 8.0, **more})


def case(lost=0.5, fit=0.95, score=10.0, flight=12.0, **last):
    """A serve, a return, and the ball that bounces on end 0's half; `lost` by end 0, for the judge."""
    ev = [
        at(0, SERVE, 0, -0.2),
        at(6, SERVED, 0, 0.6),
        at(14, BOUNCE, 1, 2.1),
        at(24, HIT, 1, 2.9),
        at(24 + flight, BOUNCE, 0, 0.6, **{"fit": fit, **last}),
        at(44 + flight, HIT, 0, -0.3),
    ]
    worth = {way: -4.0 for way in ending.PRIOR} | {ending.BACK_OUT: 0.0, ending.OUT: 0.0}
    hit = (44.0 / FPS, np.array([0.7, -0.3, 0.2]))
    a = ending.Ending(ending.BACK_OUT, lost, hit=hit, worth=worth)
    b = ending.Ending(ending.OUT, lost, worth=worth)
    got, other = (a, b) if lost > 0.5 else (b, a)
    got.other = other
    return verdict.case(ev, 4, got, 3.0, score, FPS)


USUAL = [case(0.8) for _ in range(20)]


def lost(c, others=USUAL):
    return verdict.lost([*others, c])[-1]


def test_a_bounce_read_badly_is_believed_less():
    """Whose half it fell on is then doubtful, and so is the loser."""
    assert lost(case(0.6, fit=0.1)) < 0.5 < lost(case(0.6))


def test_something_read_after_the_bounce_says_the_ball_was_in():
    c = case(0.6)
    cut = verdict.case(c.events[:5], 4, c.got, 3.0, 10.0, FPS)
    assert lost(cut) < lost(c)


def test_a_dark_video_changes_nothing_by_itself():
    """Every flight fits less well and every ball is fainter: that is what is usual there."""
    dark = [case(0.8, fit=0.7, score=6.0) for _ in range(20)]
    assert lost(case(0.6, fit=0.7, score=6.0), dark) == pytest.approx(lost(case(0.6)), abs=0.01)


def test_a_few_rallies_are_left_to_the_judge():
    few = [case(0.8)] * (verdict.ENOUGH - 2)
    doubt = case(0.6, fit=0.1)
    assert verdict.lost([*few, doubt])[-1] == doubt.alone()
    assert verdict.lost([*few, few[0], doubt])[-1] != doubt.alone()
    assert verdict.lost([]) == []


def test_it_is_never_certain():
    for p in verdict.lost([*USUAL, case(0.98), case(0.02, fit=0.0, score=0.0)]):
        assert 1 - verdict.SUREST <= p <= verdict.SUREST


def test_the_end_written_goes_with_the_winner():
    """The same rally, lost by one player then by the other: what was written first leaves no trace."""
    c, eye = case(0.8), Eye(camera())
    r = events.Rally(list(c.events), 10.0)
    for _ in range(2):
        events.decide(r, c, 0.9, eye, FPS)
        assert (r.winner, r.how, r.sure) == (1, "out", 0.9)
        assert [e.kind for e in r.events] == [SERVE, SERVED, BOUNCE, HIT, BOUNCE, HIT]
        events.decide(r, c, 0.2, eye, FPS)  # that bounce was none: the ball went past the table
        assert (r.winner, r.how, r.sure) == (0, "out", 0.8)
        assert [e.kind for e in r.events] == [SERVE, SERVED, BOUNCE, HIT]


def test_the_two_ends_are_weighed_alike():
    """A match filmed from the other side: nearly the same odds."""
    c = case(0.7)
    turned = [replace(e, end=1 - e.end, p=np.array([e.p[0], LENGTH - e.p[1], 0.0])) for e in c.events]
    assert abs(lost(verdict.case(turned, 4, c.got, 3.0, 10.0, FPS)) - lost(c)) < 0.1


def test_two_points_the_wrong_way_round_do_not_beat_the_board():
    """The last two rallies are as sure as they can be, and both wrong: the board showed 4-0, then 4-1."""
    start = scoring.started(scoring.Format(), (0, 0), (0, 0), 0, 0)
    shown = [scoring.Shown({a: 1.0}, {b: 1.0}) for a, b in ((0, 0), (1, 0), (2, 0), (3, 0), (4, 0), (4, 1))]
    for weigh, last in ((analyse._behind_the_board, [0, 1]), (lambda p: p, [1, 0])):
        given = [scoring.Clue(p_end0=weigh(p)) for p in (0.95, 0.95, 0.95, 0.05, 0.95)]
        assert scoring.decode(given, scoring.Format(), start, board=shown).winners == [0, 0, 0, *last]
    assert analyse._behind_the_board(0.5) == 0.5
