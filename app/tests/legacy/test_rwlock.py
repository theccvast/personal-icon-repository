"""发布读写锁测试（PRD 8.5.3）。"""

import threading
import time

from icon_library.sync.rwlock import RWLock, library_lock


def test_writer_excludes_readers():
    lock = RWLock()
    release = threading.Event()
    entered = threading.Event()

    def writer():
        with lock.write():
            entered.set()
            release.wait(timeout=10)

    thread = threading.Thread(target=writer)
    thread.start()
    assert entered.wait(timeout=10)
    reader_entered = []

    def reader():
        with lock.read():
            reader_entered.append(True)

    reader_thread = threading.Thread(target=reader)
    reader_thread.start()
    reader_thread.join(timeout=0.3)
    assert reader_entered == []  # 写锁持有期间读者被阻塞
    release.set()
    thread.join(timeout=10)
    reader_thread.join(timeout=10)
    assert reader_entered == [True]


def test_multiple_readers_allowed():
    lock = RWLock()
    active = 0
    peak = 0
    guard = threading.Lock()
    release = threading.Event()

    def reader():
        nonlocal active, peak
        with lock.read():
            with guard:
                active += 1
                peak = max(peak, active)
            release.wait(timeout=10)
            with guard:
                active -= 1

    threads = [threading.Thread(target=reader) for _ in range(3)]
    for thread in threads:
        thread.start()
    time.sleep(0.2)
    assert peak == 3  # 多个读者可同时持锁
    release.set()
    for thread in threads:
        thread.join(timeout=10)


def test_writer_preferred_over_new_readers():
    lock = RWLock()
    reader_holding = threading.Event()
    writer_waiting = threading.Event()
    writer_got_lock = threading.Event()

    def reader():
        with lock.read():
            reader_holding.set()
            time.sleep(0.5)

    def writer():
        with lock.write():
            writer_got_lock.set()

    reader_thread = threading.Thread(target=reader)
    reader_thread.start()
    assert reader_holding.wait(timeout=10)

    writer_thread = threading.Thread(target=writer)
    writer_thread.start()
    time.sleep(0.1)
    writer_waiting.set()

    # 新读者在写者等待期间不得进入
    new_reader_entered = []

    def new_reader():
        with lock.read():
            new_reader_entered.append(True)

    new_reader_thread = threading.Thread(target=new_reader)
    new_reader_thread.start()
    new_reader_thread.join(timeout=0.3)
    assert new_reader_entered == []
    writer_thread.join(timeout=10)
    new_reader_thread.join(timeout=10)
    assert writer_got_lock.is_set()
    assert new_reader_entered == [True]


def test_library_lock_returns_shared_instance():
    first = library_lock("L_aaaaaaaa")
    second = library_lock("L_aaaaaaaa")
    other = library_lock("L_bbbbbbbb")
    assert first is second
    assert first is not other
