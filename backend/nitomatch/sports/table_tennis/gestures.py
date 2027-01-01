"""The hitter's pose on every picture around each stroke.

Poses are read ten times a second all along a rally (detect.py): enough to follow the players, not a stroke, which
lasts about a tenth of a second. Once the rallies are known, the pictures around each contact are read again, zoomed on
the one who hits: the network then costs several times less than on a whole picture.
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

import cv2
import numpy as np

from nitobad.cancel import checkpoint
from nitobad.config import settings
from nitobad.video import Capture

from .poses import Poses
from .reading import HIT
from .shots import HALF_S, pace

ROOM = 1.5  # the side of the zoom, for the player's larger side: an arm stretched out stays in
FAR_S = 4.0  # strokes further apart than this: what lies between is jumped over, not decoded
ZOOM = 384  # pixels: the player is then about as large as where the whole picture is read
TRUNK = slice(5, 13)  # shoulders to hips, elbows and wrists: what two readings of one person share


@dataclass
class Gestures:
    """The poses read around the strokes: `frames` (m,), `slots` (m,) the players' places, `kpts` (m, 17, 3)."""

    frames: np.ndarray
    slots: np.ndarray
    kpts: np.ndarray

    def over(self, kpts: np.ndarray) -> np.ndarray:
        """`Players.kpts` with these poses in place of those guessed between two readings."""
        out = kpts.copy()
        ok = self.frames < out.shape[1]
        out[self.slots[ok], self.frames[ok]] = self.kpts[ok]
        return out

    def seen(self, slot: int, f: int, fps: float) -> bool:
        """Whether the pictures around the contact at frame `f` were read, but for one or two."""
        wanted = around(f, fps)
        return int(np.isin(wanted, self.frames[self.slots == slot]).sum()) >= len(wanted) - 2


def around(f: int, fps: float) -> np.ndarray:
    """The frames read for a contact at frame `f`: always the same ones, whatever stroke asks for them."""
    step = pace(fps)
    k = int(round(HALF_S * fps / step))
    return (int(round(f / step)) + np.arange(-k, k + 1)) * step


def wanted(rallies: list, players, fps: float) -> dict[int, set[int]]:
    """Frame -> the places of the players whose pose is read on it."""
    out: dict[int, set[int]] = {}
    for r in rallies:
        for e in r.events:
            if e.kind != HIT or e.hidden:
                continue
            slot = players.slots(e.end)[0]
            for f in around(int(round(e.f)), fps):
                if 0 <= f < players.kpts.shape[1] and np.isfinite(players.bbox[slot, f]).all():
                    out.setdefault(int(f), set()).add(slot)
    return out


def read(video: Path, rallies: list, players, fps: float, size, shake=None) -> Gestures:
    """`size`: (width, height) of the pictures the players were found in; `shake`: the camera's movement."""
    todo = wanted(rallies, players, fps)
    found: list[tuple[int, int, np.ndarray]] = []
    if todo:
        pose, waiting = Poses(), []
        for f, picture in _pictures(video, sorted(todo), size, shake):
            for slot in sorted(todo[f]):
                waiting.append((f, slot, *_zoom(picture, players.bbox[slot, f])))
            if len(waiting) >= settings.batch_size:
                _poses(pose, waiting, players, found)
                waiting = []
                checkpoint()
        _poses(pose, waiting, players, found)
    return Gestures(
        np.array([f for f, _, _ in found], int),
        np.array([s for _, s, _ in found], int),
        np.array([k for _, _, k in found], np.float32).reshape(-1, 17, 3),
    )


def _pictures(video: Path, frames: list[int], size, shake):
    """(frame, its picture as the detection saw it), the others skipped without being converted."""
    w, h = size
    cap = Capture(video)
    far = FAR_S * (cap.get(cv2.CAP_PROP_FPS) or 30.0)
    try:
        at = -1
        for f in frames:
            if f - at > far:
                cap.set(cv2.CAP_PROP_POS_FRAMES, f)
                if int(cap.get(cv2.CAP_PROP_POS_FRAMES)) == f:
                    at = f - 1
                else:  # a file that cannot be jumped in: read from its start, one picture after the other
                    cap.release()
                    cap, at, far = Capture(video), -1, np.inf
            while at < f and cap.grab():
                at += 1
            if at < f:
                return
            ok, picture = cap.retrieve()
            if not ok or (shake is not None and not shake.ok(f)):
                continue
            if picture.shape[:2] != (h, w):
                picture = cv2.resize(picture, (w, h), interpolation=cv2.INTER_AREA)
            if shake is not None and shake.moving and not np.array_equal(shake.to_cur[f], np.eye(3)):
                picture = cv2.warpPerspective(
                    picture, shake.to_cur[f], (w, h), flags=cv2.INTER_LINEAR | cv2.WARP_INVERSE_MAP
                )
            yield f, picture
    finally:
        cap.release()


def _zoom(picture: np.ndarray, box: np.ndarray) -> tuple[np.ndarray, float, float, float]:
    """(a square around the player, where its corner is in the picture, pixels of the zoom per pixel)."""
    side = ROOM * max(box[2] - box[0], box[3] - box[1])
    k = ZOOM / side
    x0, y0 = (box[0] + box[2] - side) / 2, (box[1] + box[3] - side) / 2
    M = np.array([[k, 0, -k * x0], [0, k, -k * y0]])
    way = cv2.INTER_AREA if k < 1 else cv2.INTER_LINEAR
    return cv2.warpAffine(picture, M, (ZOOM, ZOOM), flags=way), float(x0), float(y0), float(k)


def _poses(pose: Poses, waiting: list, players, found: list) -> None:
    """The poses of these zooms, added to `found`. Of several people, the hitter is the one whose trunk and arms are
    where the two readings around tell them."""
    if not waiting:
        return
    for (f, slot, _, x0, y0, k), people in zip(waiting, pose.detect([w[2] for w in waiting], ZOOM)):
        told = players.kpts[slot, f]
        box = players.bbox[slot, f]
        best, off = None, 0.2 * (box[3] - box[1])
        for d in people:
            kp = np.asarray(d.kpts, np.float32).copy()
            kp[:, :2] = kp[:, :2] / k + [x0, y0]
            ok = (kp[TRUNK, 2] > 0.25) & np.isfinite(told[TRUNK, 0])
            if ok.sum() < 3:
                continue
            away = float(np.linalg.norm((kp - told)[TRUNK, :2], axis=1)[ok].mean())
            if away < off:
                best, off = kp, away
        if best is not None:
            found.append((f, slot, best))
