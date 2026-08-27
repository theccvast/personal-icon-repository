"""A-003 Characterization Test：transactions.py 事务提交/回滚/关闭。"""

import sqlite3

import pytest

from icon_library import db, transactions


def test_transaction_commits(app_paths):
    with transactions.transaction(app_paths) as conn:
        conn.execute("CREATE TABLE t (id INTEGER PRIMARY KEY, v TEXT)")
        conn.execute("INSERT INTO t (v) VALUES ('a')")
    conn = db.connect(app_paths)
    try:
        assert conn.execute("SELECT v FROM t").fetchone()["v"] == "a"
    finally:
        conn.close()


def test_transaction_rolls_back_dml_on_error(app_paths):
    conn = db.connect(app_paths)
    conn.execute("CREATE TABLE t (id INTEGER PRIMARY KEY, v TEXT)")
    conn.execute("INSERT INTO t (v) VALUES ('seed')")
    conn.commit()
    conn.close()

    with pytest.raises(RuntimeError):
        with transactions.transaction(app_paths) as conn:
            conn.execute("INSERT INTO t (v) VALUES ('bad')")
            raise RuntimeError("boom")

    conn = db.connect(app_paths)
    try:
        values = [row["v"] for row in conn.execute("SELECT v FROM t")]
        assert values == ["seed"]
    finally:
        conn.close()


def test_transaction_closes_connection(app_paths):
    with transactions.transaction(app_paths) as conn:
        assert conn is not None
    with pytest.raises(sqlite3.ProgrammingError):
        conn.execute("SELECT 1")
