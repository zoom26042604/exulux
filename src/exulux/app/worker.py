"""The only thread that talks to Path of Building, and the order of what it is asked."""
from __future__ import annotations

from concurrent.futures import Future
from itertools import count
from queue import PriorityQueue
from threading import Lock, Thread, get_ident

_NOW, _PAGE, _END = range(3)


class Worker:
    """Does one thing at a time: first the changes, in order, then the pages, starting with the last one asked."""

    def __init__(self) -> None:
        self._queue: PriorityQueue = PriorityQueue()
        self._number, self._lock, self._closed = count(1), Lock(), False
        self._thread = Thread(target=self._run, name="Path of Building", daemon=True)
        self._thread.start()

    def submit(self, f, *args, page: bool = False, **kwargs) -> Future:
        answer: Future = Future()
        with self._lock:
            if self._closed:
                raise RuntimeError("Exulux is closing.")
            n = next(self._number)
            self._queue.put((_PAGE, -n, (answer, f, args, kwargs)) if page else (_NOW, n, (answer, f, args, kwargs)))
        return answer

    def waiting(self) -> int:
        return self._queue.qsize()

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
        while (job := self._queue.get()[2]) is not None:
            answer, f, args, kwargs = job
            try:
                result = f(*args, **kwargs)
            except BaseException as e:  # given back to the one who asked
                answer.set_exception(e)
            else:
                answer.set_result(result)
            del job, answer, f, args, kwargs  # a calculation can hold a lot of memory
