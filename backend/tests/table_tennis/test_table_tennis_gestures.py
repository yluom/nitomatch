"""The hitter's pose on every picture around a stroke."""

from types import SimpleNamespace

import cv2
import numpy as np
import pytest

from nitobad.detect import Detection
from nitomatch.sports.table_tennis import gestures, shots
from nitomatch.sports.table_tennis.players import Players
from nitomatch.sports.table_tennis.reading import HIT, Event

W, H, FPS = 320, 240, 30.0


def players(n=60):
    bbox = np.tile(np.array([100, 60, 160, 200], np.float32), (2, n, 1))
    bbox[1] += [120, 0, 120, 0]
    kpts = np.zeros((2, n, 17, 3), np.float32)
    kpts[..., 0], kpts[..., 1], kpts[..., 2] = bbox[:, :, None, 0] + 30, bbox[:, :, None, 1] + 50, 1.0
    return Players(np.zeros((2, n, 2)), bbox, kpts, np.ones((2, n), bool), np.array([0, 1]))


def rally(*hits):
    return SimpleNamespace(events=[Event(f, HIT, end, np.zeros(3), np.zeros(2), hidden=h) for f, end, h in hits])


@pytest.fixture
def video(tmp_path):
    path = tmp_path / "v.avi"
    out = cv2.VideoWriter(str(path), cv2.VideoWriter_fourcc(*"MJPG"), FPS, (W, H))
    for f in range(60):
        out.write(np.full((H, W, 3), 4 * f, np.uint8))
    out.release()
    return path


def test_the_pictures_around_each_stroke_are_read_zoomed_on_the_hitter(video, monkeypatch):
    shades = []

    class Fake:
        def detect(self, zooms, imgsz):
            out = []
            for z in zooms:
                assert z.shape[:2] == (gestures.ZOOM, gestures.ZOOM) == (imgsz, imgsz)
                shades.append(round(float(z[imgsz // 2, imgsz // 2].mean()) / 4))
                k = gestures.ZOOM / (gestures.ROOM * 140)
                at = np.array([gestures.ZOOM / 2, gestures.ZOOM / 2 - 20 * k])  # where the joints of the player are
                hitter, other = np.ones((17, 3), np.float32), np.ones((17, 3), np.float32)
                hitter[:, :2], other[:, :2] = at + 3 * k, at + 60 * k
                out.append([Detection(np.zeros(4), 0.9, other), Detection(np.zeros(4), 0.9, hitter)])
            return out

    monkeypatch.setattr(gestures, "Poses", Fake)
    pl = players()
    got = gestures.read(video, [rally((20.2, 0, False), (40, 1, False), (50, 0, True))], pl, FPS, (W, H))
    assert sorted(shades) == [*range(16, 25), *range(36, 45)]  # a hidden stroke is not looked at
    assert set(got.slots[got.frames < 30]) == {0} and set(got.slots[got.frames > 30]) == {1}
    fine = got.over(pl.kpts)
    assert np.allclose(fine[0, 20, :, 0] - pl.kpts[0, 20, :, 0], 3, atol=0.1)  # the hitter, not their neighbour
    assert np.array_equal(fine[0, 30], pl.kpts[0, 30]) and np.array_equal(pl.kpts, players().kpts)
    assert got.seen(0, 20, FPS) and not got.seen(1, 20, FPS) and not got.seen(0, 50, FPS)


def test_the_pictures_are_the_same_when_the_video_is_jumped_through(video, monkeypatch):
    def shades():
        return [(f, int(p[0, 0, 0])) for f, p in gestures._pictures(video, [2, 3, 30, 31, 55], (W, H), None)]

    told = shades()
    assert [f for f, _ in told] == [2, 3, 30, 31, 55] and np.allclose(
        [v / 4 for _, v in told], [2, 3, 30, 31, 55], atol=0.6
    )
    monkeypatch.setattr(gestures, "FAR_S", 0.3)
    assert shades() == told
    monkeypatch.setattr(gestures.Capture, "set", lambda *a: False)  # a file that cannot be jumped in
    assert shades() == told


def test_a_match_without_strokes_needs_no_network(video, monkeypatch):
    monkeypatch.setattr(gestures, "Poses", None)
    got = gestures.read(video, [], players(), FPS, (W, H))
    assert not got.seen(0, 20, FPS) and np.array_equal(got.over(players().kpts), players().kpts)


def test_as_many_pictures_are_read_at_any_rate():
    assert len(gestures.around(100, 30)) == len(gestures.around(100, 60)) == len(gestures.around(100, 120)) == 9
    assert set(gestures.around(100, 60)) <= set(range(0, 200, 2))


@pytest.mark.parametrize(
    "hand, told, name",
    [
        ((0.9, 7.0, 12.0), "block", "topspin"),
        ((0.9, 2.2, 5.0), "topspin", "drive"),  # the hand climbs, slowly: no topspin
        ((0.2, 2.2, 5.0), "topspin", "drive"),
        ((0.2, 2.2, 3.0), "drive", "block"),
        ((0.4, 2.2, 3.0), "topspin", "drive"),  # a block does not climb
        ((0.9, 7.0, 12.0), "flick", "flick"),
        ((0.9, 7.0, 12.0), "smash", "topspin"),
        ((0.2, 7.0, 12.0), "smash", "smash"),
        ((0.9, 7.0, 12.0), "push", "push"),
        ((0.9, 7.0, None), "block", "block"),  # not read on every picture
    ],
)
def test_an_attack_is_named_from_every_picture(monkeypatch, hand, told, name):
    monkeypatch.setattr(shots, "_told", lambda *a: told)
    assert shots.kind([], 0, FPS, close=shots.Swing(*hand)) == name
    assert shots.kind([], 0, FPS) == told
