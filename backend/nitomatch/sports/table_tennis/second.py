"""Where a ball would bounce a second time if nobody hit it: what makes a serve or a return short or not.

The opponent nearly always hits it first, so this place is worked out from the part of the flight that was seen. The
ball leaves its first bounce with an unknown velocity: the one that suits the pictures best is found by least squares,
held by how it arrived and by what a table leaves of a ball's speed. The camera hardly tells a ball that goes away from
one that goes up, so these laws matter as much as the pictures.

Checked on 117 balls of twelve matches that nobody hit and that did bounce twice: 83 of them within 20 cm when a
little over half of the flight is used (docs/table-tennis.md).
"""

from __future__ import annotations

import numpy as np

from .ball import Track
from .reading import BOUNCE, DRAG_K, Event, Eye
from .table import NET_Y

LOOK_S = 0.4  # the ball is looked at this long after its bounce, or until it is hit
ALONG, UP = 0.8, 0.88  # what the table leaves of a ball's speed, along it and upwards
ALONG_SD, ASIDE_SD = 0.6, 0.35  # m/s: what its spin adds or takes, along its way and across it
UP_SD = 0.15, 0.1  # m/s, and a share of the speed it came down at
FALL, FALL_SD = -9.8, 1.0  # m/s2
PLACE_SD = 0.06  # metres: how far off the first bounce may be
WHEN, WHEN_SD = np.arange(-0.75, 0.76, 0.25), 0.3  # frames: how early or late it may be
SEEN_PX = 2.0
FITS_M = 0.025  # half of what was seen is this close to the flight found, or it tells nothing
FARTHEST = 4.0  # metres from the first bounce: beyond, the flight was misread


def arrival(a: Event, b: Event, fps: float) -> np.ndarray:
    """The ball's velocity (m/s) when it reaches `b`, coming from `a`."""
    T = (b.f - a.f) / fps
    v = (b.p - a.p) / T
    return np.array([0.9 * v[0], 0.9 * v[1], v[2] + 0.5 * a.fall * T])


def _leaves(b: Event, came: np.ndarray, t: np.ndarray, xy: np.ndarray, eye: Eye, fps: float) -> tuple:
    """What suits best the ball seen at `xy`, `t` seconds after the bounce `b`: its velocity when it leaves the table
    (3), the pull it flies under, and how far from `b.p` it really bounced (2). And how far from it the ball was seen
    (the median, pixels)."""
    flat = max(float(np.hypot(*came[:2])), 0.3)
    way = came[:2] / flat
    want = np.array([ALONG * came[0], ALONG * came[1], UP * abs(came[2]), FALL, 0.0, 0.0])
    turn = np.eye(6)
    turn[:2, 0], turn[:2, 1] = way, (-way[1], way[0])
    sd = np.array([ALONG_SD, ASIDE_SD, UP_SD[0] + UP_SD[1] * abs(came[2]), FALL_SD, PLACE_SD, PLACE_SD])
    hold = turn @ np.diag(1 / sd**2) @ turn.T
    # the ball is at p + v t + g t^2 / 2: linear in what is looked for, once multiplied by its depth
    base = eye.P[:, :3] @ b.p + eye.P[:, 3]
    rows = [eye.P[k, :3] - xy[:, k, None] * eye.P[2, :3] for k in (0, 1)]
    y = np.concatenate([xy[:, k] * base[2] - base[k] for k in (0, 1)]) / (base[2] * SEEN_PX)
    best, out, miss = np.inf, want, np.inf
    for late in WHEN:
        s = t - late / fps
        A = np.vstack([np.c_[r * s[:, None], r[:, 2] * s * s / 2, r[:, :2]] for r in rows]) / (base[2] * SEEN_PX)
        w = np.ones(len(y))
        for _ in range(4):  # a hand or a shoe may be among what was seen
            x = np.linalg.solve((A * w[:, None]).T @ A + hold, (A * w[:, None]).T @ y + hold @ want)
            off = np.abs(A @ x - y)
            w = 1.0 / np.maximum(1.0, off / 2)
        cost = np.where(off < 2, off**2, 4 * off - 4).sum() + (x - want) @ hold @ (x - want) + (late / WHEN_SD) ** 2
        if cost < best:
            best, out = cost, x
            miss = float(np.median(np.hypot(*(A @ x - y).reshape(2, -1)))) * SEEN_PX if len(t) else np.inf
    return out, miss


def place(b: Event, came: np.ndarray, t: np.ndarray, xy: np.ndarray, eye: Eye, fps: float) -> np.ndarray | None:
    """Where (table metres, the table going on for ever) the ball that bounced at `b` comes down again,
    None when its flight does not tell."""
    x, miss = _leaves(b, came, t, xy, eye, fps)
    flat = float(np.hypot(*x[:2]))
    if miss > FITS_M * eye.scale(b.p) or x[2] <= 0 or x[3] > -5.0 or flat < 1e-6:
        return None
    far = np.log1p(DRAG_K * flat * -2 * x[2] / x[3]) / DRAG_K
    p = b.p[:2] + x[4:6] + far * x[:2] / flat
    onwards = (p[1] - b.p[1]) * np.sign(b.p[1] - NET_Y)
    return p if 0.0 < onwards and far < FARTHEST else None


def bounces(events: list[Event], tr: Track, f0: int, eye: Eye, fps: float) -> None:
    """Writes in each bounce seen, but a serve's first one, where the ball would have bounced again. `tr`: the ball's
    track, its sample i being frame f0 + i."""
    for i, b in enumerate(events):
        a = events[i - 1] if i else None
        if b.kind != BOUNCE or a is None or a.hidden or b.hidden or b.f <= a.f:
            continue
        nxt = events[i + 1] if i + 1 < len(events) and not events[i + 1].hidden else None
        until = min(b.f + LOOK_S * fps, nxt.f if nxt else np.inf)
        f = np.arange(max(0, int(np.ceil(b.f + 0.4)) - f0), min(len(tr.seen), int(until - 0.4) - f0 + 1))
        f = f[tr.seen[f]]
        b.again = place(b, arrival(a, b, fps), (f + f0 - b.f) / fps, tr.xy[f], eye, fps)
