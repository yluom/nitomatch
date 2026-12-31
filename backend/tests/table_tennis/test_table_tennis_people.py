"""The people looked for in a second program: the same as here, whatever happens to it."""

import os
import time

import numpy as np
import pytest

from nitobad import device
from nitobad.cancel import Cancelled, CancelToken, cancellable
from nitomatch.sports.table_tennis import people

SHAPE = (24, 32, 3)


class Finder:
    """Says what it is given, and by which program."""

    def detect(self, pictures, imgsz):
        return [(os.getpid(), int(im[0, 0, 0]), imgsz) for im in pictures]


class Fragile(Finder):
    """Its program is killed at the picture 20."""

    def detect(self, pictures, imgsz):
        if os.getpid() != int(os.environ["NITOMATCH_TEST_PARENT"]) and any(im[0, 0, 0] == 20 for im in pictures):
            os._exit(9)
        return super().detect(pictures, imgsz)


class Slow(Finder):
    def detect(self, pictures, imgsz):
        time.sleep(0.5)
        return super().detect(pictures, imgsz)


def ask(who, batches=12, size=4):
    for b in range(batches):
        who.ask([(3 * (b * size + i), np.full(SHAPE, b * size + i, np.uint8)) for i in range(size)])
    return who.result()


@pytest.fixture
def looked(monkeypatch):
    monkeypatch.setenv("NITOMATCH_TEST_PARENT", str(os.getpid()))
    made = []

    def make(finder, apart=True):
        made.append(people.People(finder, 4, SHAPE, 960, apart))
        return made[-1]

    yield make
    for who in made:
        who.close()


def test_every_picture_gets_its_people_in_order_from_the_second_program(looked):
    frames, found = ask(looked(Finder))
    assert frames == [3 * i for i in range(48)]
    assert [f[1:] for f in found] == [(i, 960) for i in range(48)]
    assert {f[0] for f in found}.isdisjoint({os.getpid()})


def test_without_it_they_are_looked_for_here(looked):
    who = looked(Finder, apart=False)
    frames, found = ask(who)
    assert who.pool is None and frames == [3 * i for i in range(48)]
    assert found == [(os.getpid(), i, 960) for i in range(48)]


def test_a_second_program_that_stops_loses_no_picture(looked, capsys):
    who = looked(Fragile)
    frames, found = ask(who)
    assert frames == [3 * i for i in range(48)] and [f[1] for f in found] == list(range(48))
    assert found[-1][0] == os.getpid() and who.memory is None
    assert "looked for here instead" in capsys.readouterr().out


def test_a_cancelled_analysis_does_not_wait_for_the_people(looked):
    who, token = looked(Slow), CancelToken()
    token.cancel()
    with cancellable(token), pytest.raises(Cancelled):
        ask(who)
    who.close()
    assert who.pool is None and who.memory is None


@pytest.mark.parametrize("kind, seconds, apart", [("mps", 600, True), ("mps", 20, False), ("cuda", 600, False)])
def test_only_a_long_video_on_an_apple_card_gets_one(monkeypatch, kind, seconds, apart):
    monkeypatch.setattr(device, "current", lambda: type("Card", (), {"kind": kind}))
    assert people.worth_it(seconds) is apart
