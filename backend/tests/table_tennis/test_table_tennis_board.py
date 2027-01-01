"""The umpire's board: found in the picture, read, and weighed as a clue that may be wrong."""

import cv2
import numpy as np
import pytest

from nitomatch.sports.table_tennis import analyse, board
from nitomatch.sports.table_tennis.scoring import Clue, Format, Shown, decode, replay, started

needs_weights = pytest.mark.skipif(not board.WEIGHTS.exists(), reason="the reader's weights are not downloaded")
FMT = Format(3, 11)
SCORES = [(0, 0), (1, 0), (1, 1), (2, 1), (2, 2), (3, 2), (4, 2), (4, 3), (5, 3), (6, 3), (6, 4), (7, 4), (8, 5)]


def picture(score, at=(200, 150), size=0.8) -> np.ndarray:
    """A board on a desk, in a room."""
    im = np.full((300, 480), 70, np.uint8)
    cv2.rectangle(im, (0, 200), (480, 300), 150, -1)
    x, y = at
    cv2.rectangle(im, (x - 40, y - 30), (x + 90, y + 40), 15, -1)
    for k, n in enumerate(score):
        cv2.putText(im, str(n), (x - 10 + 60 * k, y + 12), cv2.FONT_HERSHEY_SIMPLEX, size, 235, 2, cv2.LINE_AA)
    cv2.putText(
        im, "CLUB 7", (330, 60), cv2.FONT_HERSHEY_SIMPLEX, 0.7, 220, 2, cv2.LINE_AA
    )  # a poster: always the same
    return im


@needs_weights
def test_the_board_is_found_and_read_wherever_it_is():
    times = np.arange(len(SCORES)) * 10.0
    (got,) = board.places(times, [board.seen(picture(s)) for s in SCORES])
    assert not got.dark
    assert abs(got.left[0] - 197) < 12 and abs(got.right[0] - 257) < 12
    # the umpire pushes it a little; twice a second, each score stays a while
    sites, _ = board.sites_of([got])
    looks = np.stack([board.look(picture(s, at=(203, 148)), sites) for s in SCORES for _ in range(4)])
    read = board.settle(looks)[::4]
    right = [(int(a), int(b)) == s for (a, _, b, _), s in zip(read, SCORES)]
    assert sum(right) >= len(SCORES) - 1


@needs_weights
def test_no_board_is_made_up():
    times = np.arange(len(SCORES)) * 10.0
    assert not board.places(times, [board.seen(picture((7, 3))) for _ in SCORES])  # numbers that never change
    assert not board.places(times, [np.zeros((0, 6), np.float32) for _ in SCORES])
    rng = np.random.default_rng(0)
    noise = [(int(a), int(b)) for a, b in rng.integers(0, 12, (40, 2))]  # two clocks, not a score
    assert not board.places(np.arange(40) * 10.0, [board.seen(picture(s)) for s in noise])


def site(x, y, numbers, tall=20.0):
    """What is read at one place, picture after picture."""
    return [(x, y, tall, n, 0.95, 0) for n in numbers]


def looks_of(*sites):
    return [np.array(q, np.float32) for q in zip(*sites)]


# a match in three games, read every third point: the points of each player, and the games each has won
GAMES = [(11, 6), (8, 11), (11, 9)]
BANNER = [
    (sum(a > b for a, b in GAMES[:g]), sum(b > a for a, b in GAMES[:g]), n * a // (a + b), n * b // (a + b))
    for g, (a, b) in enumerate([*GAMES, (4, 2)])
    for n in range(0, a + b, 3)
]


def test_a_banner_with_a_row_for_each_player():
    """The games won, then the points: the score is one above the other, not side by side."""
    games_a, games_b, a, b = zip(*BANNER)
    times = np.arange(len(BANNER)) * 40.0
    rows = [site(480, 950, games_a), site(550, 950, a), site(480, 1000, games_b), site(550, 1000, b)]
    (got,) = board.places(times, looks_of(*rows))
    assert got.left == (550, 950) and got.right == (550, 1000)
    # with one row only, its games and its points are not a score
    assert not board.places(times, looks_of(*rows[:2]))
    assert not board.places(times, looks_of(*rows[2:]))
    # nor are they the other way round
    assert not board.places(times, looks_of(site(480, 950, a), site(550, 950, games_a)))


def test_the_boards_of_two_tables_are_both_kept():
    a, b = [r[2] for r in BANNER], [r[3] for r in BANNER]
    times = np.arange(len(BANNER)) * 40.0
    first, second = [site(200, 100, a), site(260, 100, b)], [site(900, 500, b), site(960, 500, a)]
    assert len(board.places(times, looks_of(*first))) == 1
    assert {b.left[0] for b in board.places(times, looks_of(*first, *second))} == {200, 900}


@needs_weights
def test_a_banner_is_read():
    def banner(row):
        im = np.full((300, 480), 40, np.uint8)
        for k, (games, points) in enumerate(((row[0], row[2]), (row[1], row[3]))):
            y = 220 + 44 * k
            cv2.putText(im, "PLAYER", (40, y), cv2.FONT_HERSHEY_SIMPLEX, 0.7, 235, 2, cv2.LINE_AA)
            cv2.putText(im, str(games), (200, y), cv2.FONT_HERSHEY_SIMPLEX, 0.8, 235, 2, cv2.LINE_AA)
            cv2.putText(im, str(points), (260, y), cv2.FONT_HERSHEY_SIMPLEX, 0.8, 235, 2, cv2.LINE_AA)
        return im

    (got,) = board.places(np.arange(len(BANNER)) * 40.0, [board.seen(banner(r)) for r in BANNER])
    assert abs(got.left[0] - got.right[0]) < 15 and 30 < got.right[1] - got.left[1] < 60
    read = board.settle(np.stack([board.look(banner(r), board.sites_of([got])[0]) for r in BANNER for _ in range(4)]))[
        ::4
    ]
    right = [(int(a), int(b)) == r[2:] for (a, _, b, _), r in zip(read, BANNER)]
    assert sum(right) >= len(BANNER) - 2


def test_without_its_weights_no_board_is_looked_for(monkeypatch, tmp_path):
    monkeypatch.setattr(board, "WEIGHTS", tmp_path / "board.npz")
    assert board.looks(tmp_path / "no video.mp4") == []  # not even opened


def test_a_score_goes_up_or_starts_again():
    assert board.follows((3, 2), (4, 2), 10) and board.follows((10, 8), (0, 0), 20)
    assert not board.follows((3, 2), (2, 2), 10) and not board.follows((3, 2), (9, 2), 10)
    assert not board.follows((3, 2), (0, 0), 5)


def test_two_numbers_that_all_but_touch_are_told_apart():
    left, right = zip(*SCORES)
    times = np.arange(len(SCORES)) * 10.0
    (got,) = board.places(times, looks_of(site(480, 950, left), site(500, 950, right)))
    assert got.left[0] == 480 and got.right[0] == 500


def test_a_number_misread_now_and_then_does_not_hide_the_board():
    times = np.arange(len(SCORES)) * 10.0
    left, right = (np.array(n) for n in zip(*SCORES))
    left[[2, 7]], right[[4, 10]] = (10, 11), (9, 0)
    assert board.likeness(times, left, right) >= 5
    left[[1, 5, 9]], right[[3, 8]] = (8, 0, 1), (7, 9)
    assert board.likeness(times, left, right) == 0


def test_what_is_kept_of_the_looks():
    looks = np.array(
        [(t, 3 if t < 12 else 4, 0.9, 2, 0.9 if t < 8 else 0.02) for t in np.arange(0, 40, 0.5)], np.float32
    )
    first, second, after = board.shown(looks, [(5.0, 8.0), (20.0, 24.0)])
    assert first.left == {3: 1.0} and first.right == {2: 1.0}
    assert second.left == {4: 1.0} and second.right == {}  # somebody stood before it
    assert after.left == {4: 1.0}
    assert board.shown(None, [(0.0, 1.0)]) is None


WINNERS = [0, 1, 0, 0, 1, 0, 1, 1, 0, 1, 0, 0]


def match(winners, sure=0.75, wrong=(), numbers=None):
    """The rallies won by these sides, the `wrong` ones read wrong, and the board before each and after the last."""
    start = started(FMT, (0, 0), (0, 0), 0, 0)[0]
    states = [start, *replay(winners, FMT, start)]
    clues = []
    for i, (w, s) in enumerate(zip(winners, states)):
        p = sure if (s.end_of(w) == 0) != (i in wrong) else 1 - sure
        clues.append(
            Clue(p_end0=p, server_end=s.end_of(s.server), server_sure=0.95, point=0.97, span=(13.0 * i, 13.0 * i + 3))
        )
    numbers = numbers or [s.points for s in states]
    return [start], clues, [Shown({a: 1.0}, {b: 1.0}) if a is not None else Shown() for a, b in numbers]


def test_the_board_puts_right_the_points_read_wrong():
    start, clues, shown = match(WINNERS, wrong=(2, 6, 9))
    assert decode(clues, FMT, start).winners != WINNERS
    got = decode(clues, FMT, start, board=shown)
    assert got.winners == WINNERS and all(got.told)
    # its numbers may be the other way round
    assert decode(clues, FMT, start, board=[Shown(s.right, s.left) for s in shown]).winners == WINNERS
    # and it may be hidden for a while
    shown[4] = shown[5] = Shown()
    assert decode(clues, FMT, start, board=shown).winners == WINNERS


def test_the_umpire_may_be_wrong_and_mend_it_later():
    """The sixth point is given to the wrong player, who is given it back with the next: the rallies say who won."""
    start, clues, _ = match(WINNERS, sure=0.9)
    numbers = [s.points for s in [start[0], *replay(WINNERS, FMT, start[0])]]
    numbers[6] = (numbers[6][0] - 1, numbers[6][1] + 1)
    got = decode(clues, FMT, start, board=match(WINNERS, numbers=numbers)[2])
    assert got.winners == WINNERS and not any(got.missed)
    assert not got.told[5] and all(got.told[6:])


def test_points_not_filmed_are_counted_from_the_board():
    start, clues, shown = match(WINNERS)
    got = decode([*clues[:4], *clues[8:]], FMT, start, board=[*shown[:4], *shown[8:]])
    assert got.missed == [0, 0, 0, 0, 4, 0, 0, 0] and got.after[-1].points == (7, 5)


def test_a_board_that_does_not_go_with_the_rallies_is_left():
    """Its numbers misread, or those of the match on the next table: the rallies alone do better."""
    job = analyse.TableTennisSettings(corners=[], end_at_start="A", score_start={"server": "A"})
    _, clues, shown = match(WINNERS, wrong=(2, 9))
    assert analyse.scored(clues, job, shown)[0].winners == WINNERS
    alone = analyse.scored(clues, job, None)[0].winners
    misread = [Shown({(7 * a + 3) % 21: 1.0}, {(5 * b + 8) % 21: 1.0}) for a, b in zip(range(13), range(13, 0, -1))]
    next_table = match([0, 0, 1, 1, 1, 1, 0, 1, 1, 1, 0, 1], numbers=[(9, 8)] * 4 + [(10, 8)] * 6 + [(0, 1)] * 3)[2]
    for other in (misread, next_table):
        assert decode(clues, FMT, job.start(), board=other).winners != alone
        assert analyse.scored(clues, job, other)[0].winners == alone


def test_of_several_boards_the_one_that_goes_with_the_rallies(monkeypatch):
    _, clues, shown = match(WINNERS, wrong=(2, 9))
    _, _, other = match([0, 0, 1, 1, 1, 1, 0, 1, 1, 1, 0, 1], numbers=[(9, 8)] * 4 + [(10, 8)] * 6 + [(0, 1)] * 3)
    monkeypatch.setattr(analyse, "_clues", lambda *_: (clues, []))
    monkeypatch.setattr(board, "shown", lambda looks, _spans: looks)
    job = analyse.TableTennisSettings(corners=[], end_at_start="A", score_start={"server": "A"})
    got = {"rallies": [], "players": None, "fps": 30.0}
    assert analyse._board_of([other, shown], got, job) is shown
    assert analyse._board_of([other, other[:]], got, job) is other  # neither: the likeliest, which build() will leave
    assert analyse._board_of([], got, job) is None


def test_a_whole_video_ends_with_the_match():
    """At 2-0 and 10-8, the last rally says nothing: the match is over with it."""
    start = started(FMT, (2, 0), (10, 8), 0, 0)
    last = Clue(p_end0=0.45, server_end=0, point=0.97)
    got = decode([last], FMT, start)
    assert got.after[-1].done and got.after[-1].games == (3, 0)
