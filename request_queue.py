from collections import deque
from concurrent.futures import Future
from threading import Condition, Thread
from time import monotonic

import httpx
from google.genai import errors


class RequestQueue:
    """Run Gemini work off the Streamlit thread, with one retry at most."""

    def __init__(self, max_waiting=8):
        self.waiting = deque()
        self.ready = Condition()
        self.max_waiting = max_waiting
        Thread(target=self._work, daemon=True, name="gemini-queue").start()

    def submit(self, task, *args, **kwargs):
        future = Future()
        with self.ready:
            if len(self.waiting) >= self.max_waiting:
                raise ValueError("The tutor queue is full. Wait a moment and try again.")
            self.waiting.append((future, task, args, kwargs, monotonic() + 120, False))
            self.ready.notify()
        return future

    def _work(self):
        while True:
            with self.ready:
                self.ready.wait_for(lambda: bool(self.waiting))
                future, task, args, kwargs, deadline, retried = self.waiting.popleft()
            if monotonic() >= deadline:
                future.set_exception(ValueError("Your request waited too long. Please send it again."))
                continue
            try:
                future.set_result(task(*args, **kwargs))
            except Exception as error:
                temporary = isinstance(error, httpx.TimeoutException) or (
                    isinstance(error, errors.APIError) and error.code in (408, 503, 504)
                )
                if temporary and not retried and monotonic() < deadline:
                    with self.ready:
                        self.waiting.append((future, task, args, kwargs, deadline, True))
                else:
                    future.set_exception(error)
