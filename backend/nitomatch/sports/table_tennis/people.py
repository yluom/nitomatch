"""The people of the pictures, looked for in parallel with the ball.

The networks of the ball and of the players take turns on the graphics card, and Python runs one thing at a time: while
the people of eight pictures are looked for, the search for the ball waits. On Apple's cards the people are looked for
in a second program, which shares the memory of the graphics card with this one: the people found are the same.

The pictures go through shared memory (as in nitobad/render_pool.py) and stay there until their people are known: if the
second program stops, for want of memory say, its pictures are read here and the analysis goes on.
"""

from __future__ import annotations

import multiprocessing as mp
import os
import threading
from collections import deque
from concurrent.futures import ProcessPoolExecutor, wait
from concurrent.futures.process import BrokenProcessPool
from multiprocessing import shared_memory

import numpy as np

from nitobad.cancel import POLL_S, checkpoint
from nitobad.detect import Detection

AHEAD = 4  # batches given ahead: past it, the search for the ball waits for the people
SHORT_S = 120.0  # a shorter video is over before a second program has clearly saved the time it takes to start

# filled in the second program by _start
_poses = None
_memory: shared_memory.SharedMemory | None = None
_slots: np.ndarray | None = None


def worth_it(seconds: float) -> bool:
    """Whether a second program is started. Nothing in it is Apple's own: the other cards, which would hold the networks
    twice in a memory of their own, and the processor alone were not measured."""
    from nitobad.device import current

    return seconds >= SHORT_S and current().kind == "mps"


def _start(make, memory: str, shape: tuple[int, ...]) -> None:
    global _poses, _memory, _slots
    threading.Thread(target=_leave_with_parent, daemon=True).start()
    _memory = shared_memory.SharedMemory(name=memory)
    _slots = np.ndarray(shape, np.uint8, buffer=_memory.buf)
    _poses = make()


def _leave_with_parent() -> None:
    """The app may be killed: nobody would then stop this program."""
    mp.parent_process().join()
    os._exit(1)


def _find(slots: list[int], imgsz: int) -> list[list[Detection]]:
    return _poses.detect([_slots[i] for i in slots], imgsz)


class People:
    """`ask` hands pictures out, `result` gives the people of each, in the order they were asked for. `make` loads what
    finds them (poses.Poses); `apart`: in a second program."""

    def __init__(self, make, batch: int, shape: tuple[int, int, int], imgsz: int, apart: bool):
        self.make, self.imgsz = make, imgsz
        self.poses = None if apart else make()  # loaded in one program only
        self.frames: list[int] = []
        self.found: list[list[Detection]] = []
        self.pending: deque = deque()  # (frames, slots, what the second program will answer), oldest first
        self.pool = self.memory = self.slots = None
        if apart:
            every = (AHEAD * batch, *shape)
            self.memory = shared_memory.SharedMemory(create=True, size=int(np.prod(every)))
            self.slots = np.ndarray(every, np.uint8, buffer=self.memory.buf)
            self.free = list(range(len(self.slots)))
            self.pool = ProcessPoolExecutor(1, mp.get_context("spawn"), _start, (make, self.memory.name, every))

    def ask(self, part: list[tuple[int, np.ndarray]]) -> None:
        """`part`: a batch at most, frames and their pictures."""
        while self.pool and len(self.free) < len(part):
            self._oldest()
        if self.pool is None:
            self._keep([f for f, _ in part], self._here([im for _, im in part]))
            return
        slots = [self.free.pop() for _ in part]
        for i, (_, im) in zip(slots, part):
            self.slots[i] = im
        try:
            answer = self.pool.submit(_find, slots, self.imgsz)
        except BrokenProcessPool:
            answer = None  # read here, in its turn
        self.pending.append(([f for f, _ in part], slots, answer))
        while self.pending and answer and self.pending[0][2].done():
            self._oldest()

    def _oldest(self) -> None:
        frames, slots, answer = self.pending[0]
        try:
            if answer is None:
                raise BrokenProcessPool
            while not answer.done():
                checkpoint()
                wait([answer], timeout=POLL_S)
            found = answer.result()
        except BrokenProcessPool:
            print("[table tennis] the program that looked for the players stopped: they are looked for here instead")
            for frames, slots, _ in self.pending:
                self._keep(frames, self._here([self.slots[i] for i in slots]))
            self.pending.clear()
            self.close()
            return
        self.pending.popleft()
        self.free += slots
        self._keep(frames, found)

    def _here(self, pictures: list[np.ndarray]) -> list[list[Detection]]:
        self.poses = self.poses or self.make()
        return self.poses.detect(pictures, self.imgsz)

    def _keep(self, frames: list[int], found: list[list[Detection]]) -> None:
        self.frames += frames
        self.found += found

    def result(self) -> tuple[list[int], list[list[Detection]]]:
        while self.pending:
            self._oldest()
        return self.frames, self.found

    def close(self) -> None:
        """Stops the second program: what it was still looking for is not wanted any more."""
        if self.pool is None:
            return
        self.pool.shutdown(cancel_futures=True)
        self.pool = self.slots = None
        self.memory.close()
        self.memory.unlink()
        self.memory = None
