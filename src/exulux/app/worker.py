"""The only thread that talks to Path of Building, and the order of what it is asked."""
from __future__ import annotations

from concurrent.futures import Future
from itertools import count
from queue import PriorityQueue
from threading import Lock, Thread, get_ident

_NOW, _PAGE, _AHEAD, _END = range(4)


class Paused(Exception):
    """A calculation gave its place to something more urgent."""


class Worker:
    """Does one thing at a time: first the changes, in order, then the pages, starting with the last one asked,
    and what is calculated in advance when nothing else is left. A page can stop halfway for something more urgent: it starts
    again after it, from the results it already kept."""

    def __init__(self) -> None:
        self._queue: PriorityQueue = PriorityQueue()
        self._number, self._lock, self._closed = count(1), Lock(), False
        self._running = _NOW, 0  # place in the queue of what runs now
        self._thread = Thread(target=self._run, name="Path of Building", daemon=True)
        self._thread.start()

    def submit(self, f, *args, page: bool = False, ahead: bool = False, **kwargs) -> Future:
        answer: Future = Future()
        with self._lock:
            if self._closed:
                raise RuntimeError("Exulux is closing.")
            n = next(self._number)
            rank, order = (_AHEAD, n) if ahead else (_PAGE, -n) if page else (_NOW, n)
            self._queue.put((rank, order, (answer, f, args, kwargs)))
        return answer

    def waiting(self) -> int:
        return self._queue.qsize()

    def give_way(self) -> None:
        """Called where a calculation can stop without harm: what it already found is kept."""
        rank = self._running[0]
        if rank == _NOW:
            return
        with self._queue.mutex:
            urgent = bool(self._queue.queue) and self._queue.queue[0][:2] < self._running
        if urgent or self._closed and rank == _AHEAD:
            raise Paused

    def ahead(self) -> bool:
        """True while what runs was asked in advance."""
        return self._running[0] == _AHEAD

    def inside(self) -> bool:
        """True when called from this thread, which must not wait for itself."""
        return get_ident() == self._thread.ident

    def shutdown(self) -> None:
        """Ends once everything already asked is done."""
        with self._lock:
            if not self._closed:
                self._closed = True
                self._queue.put((_END, 0, None))
        self._thread.join()

    def _run(self) -> None:
        while True:
            rank, order, job = self._queue.get()
            if job is None:
                return
            self._running = rank, order
            answer, f, args, kwargs = job
            try:
                result = f(*args, **kwargs)
            except Paused as e:
                if rank == _PAGE:
                    self._queue.put((rank, order, job))
                else:
                    answer.set_exception(e)
            except BaseException as e:  # given back to the one who asked
                answer.set_exception(e)
            else:
                answer.set_result(result)
            del job, answer, f, args, kwargs  # a calculation can hold a lot of memory
