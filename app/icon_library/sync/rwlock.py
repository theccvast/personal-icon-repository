"""进程内读写锁（PRD 8.5.3）。

发布期间，受影响 Library 的读取入口（外链、管理读取）持共享锁，发布持
独占锁。锁按 Library 粒度维护；当前读取入口在后续批次接入，本批先提供
发布侧独占获取。
"""

import threading
from contextlib import contextmanager


class RWLock:
    """写优先的读写锁：等待写者时不再放行新读者。"""

    def __init__(self):
        self._condition = threading.Condition()
        self._readers = 0
        self._writer = False
        self._waiting_writers = 0

    @contextmanager
    def read(self):
        with self._condition:
            while self._writer or self._waiting_writers > 0:
                self._condition.wait()
            self._readers += 1
        try:
            yield
        finally:
            with self._condition:
                self._readers -= 1
                if self._readers == 0:
                    self._condition.notify_all()

    @contextmanager
    def write(self):
        with self._condition:
            self._waiting_writers += 1
            try:
                while self._writer or self._readers > 0:
                    self._condition.wait()
                self._writer = True
            finally:
                self._waiting_writers -= 1
        try:
            yield
        finally:
            with self._condition:
                self._writer = False
                self._condition.notify_all()


_locks: dict[str, RWLock] = {}
_guard = threading.Lock()


def library_lock(library_id: str) -> RWLock:
    """按 Library 获取进程内读写锁实例（发布与后续读取入口共用）。"""
    with _guard:
        return _locks.setdefault(library_id, RWLock())
