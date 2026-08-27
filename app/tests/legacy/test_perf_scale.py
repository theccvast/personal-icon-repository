"""批次 13 性能与规模验证：游标分页、EXPLAIN 索引契约、外链精确查询、基准。

直接 SQL 直插构造万级 fixture（不经文件系统/同步管线）；断言以分页正确性
与索引契约为主，耗时上界仅防回归性退化。生产查询结构变更时需同步本文件的
索引契约测试（见各 _SQL 常量）。
"""

import time

import pytest

from icon_library import db
from icon_library.bootstrap import create_app
from icon_library.config import build_paths
from icon_library.transactions import transaction

from .support import make_paths

SINGLE_LIB = "L_aaaaaaaa"
SECOND_LIB = "L_bbbbbbbb"

GIT_SINGLE = 10_000
GIT_MULTI_A = 5_000
GIT_MULTI_B = 5_000
UPLOAD_MULTI = 2_000


# ---- 种子：直接 SQL 直插（icon + icon_location） ----

def _insert_git_library(conn, library_id, *, directory_name):
    conn.execute(
        "INSERT INTO library (library_id, original_name, display_name,"
        " source_type, source_url, directory_name, tracked_branch,"
        " last_remote_revision, last_sync_attempt_at, last_successful_sync_at,"
        " auto_sync_enabled)"
        " VALUES (?, ?, ?, 'git', ?, ?, 'main', ?, 0, 0, 1)",
        (
            library_id,
            directory_name,
            directory_name,
            f"https://example.com/{directory_name}.git",
            directory_name,
            "a" * 40,
        ),
    )


def _seed_git_icons(conn, library_id, count, *, name_kind="plain", id_offset=0):
    """name_kind=plain：唯一升序名；name_kind=dups：每 40 个同名 + 大小写混排。"""
    rows = []
    locs = []
    for i in range(count):
        if name_kind == "dups":
            display = f"icon-{i % 40:02d}"
            if i % 7 == 0:
                display = display.upper()
        else:
            display = f"icon-{i:05d}"
        original = f"path/{i}.svg"
        icon_id = f"I_{i + id_offset:08x}"
        rows.append(
            (icon_id, library_id, original, display, f"{i:064x}", "alive", "alive")
        )
        locs.append(
            (
                library_id,
                f"local/{i}.svg",
                icon_id,
                original,
                f"{i:040x}",
            )
        )
    conn.executemany(
        "INSERT INTO icon (icon_id, library_id, original_name, display_name,"
        " content_hash, source_status, user_status)"
        " VALUES (?, ?, ?, ?, ?, ?, ?)",
        rows,
    )
    conn.executemany(
        "INSERT INTO icon_location (library_id, local_path, icon_id,"
        " source_path, source_blob_id) VALUES (?, ?, ?, ?, ?)",
        locs,
    )


def _seed_upload_icons(conn, count, *, id_offset):
    rows = []
    locs = []
    for i in range(count):
        name = f"upload-{i:05d}.svg"
        icon_id = f"I_{i + id_offset:08x}"
        rows.append((icon_id, name, name, f"{9000000 + i:064x}"))
        locs.append((name, icon_id))
    conn.executemany(
        "INSERT INTO icon (icon_id, library_id, original_name, display_name,"
        " content_hash, source_status, user_status)"
        " VALUES (?, 'upload', ?, ?, ?, 'alive', 'alive')",
        rows,
    )
    conn.executemany(
        "INSERT INTO icon_location (library_id, local_path, icon_id,"
        " source_path, source_blob_id) VALUES ('upload', ?, ?, NULL, NULL)",
        locs,
    )


@pytest.fixture(scope="module")
def single_paths(tmp_path_factory):
    paths = make_paths(tmp_path_factory.mktemp("perf-single"))
    with transaction(paths) as conn:
        _insert_git_library(conn, SINGLE_LIB, directory_name="perf-a")
        _seed_git_icons(conn, SINGLE_LIB, GIT_SINGLE)
    return paths


@pytest.fixture(scope="module")
def single_client(single_paths):
    return create_app(paths=single_paths).test_client()


@pytest.fixture(scope="module")
def multi_paths(tmp_path_factory):
    paths = make_paths(tmp_path_factory.mktemp("perf-multi"))
    with transaction(paths) as conn:
        _insert_git_library(conn, SINGLE_LIB, directory_name="perf-a")
        _insert_git_library(conn, SECOND_LIB, directory_name="perf-b")
        _seed_git_icons(conn, SINGLE_LIB, GIT_MULTI_A, name_kind="dups")
        _seed_git_icons(
            conn, SECOND_LIB, GIT_MULTI_B, name_kind="dups", id_offset=0x10000000
        )
        _seed_upload_icons(conn, UPLOAD_MULTI, id_offset=0x20000000)
    return paths


@pytest.fixture(scope="module")
def multi_client(multi_paths):
    return create_app(paths=multi_paths).test_client()


# ---- 分页：不重不漏、游标与页大小无关、服务端硬限 ----

def _walk_ids(client, *, page_size, source="all"):
    ids = []
    cursor = None
    while True:
        params = {"page_size": page_size, "source": source}
        if cursor is not None:
            params["after_display_name"] = cursor["after_display_name"]
            params["after_icon_id"] = cursor["after_icon_id"]
        rv = client.get("/api/icons", query_string=params)
        assert rv.status_code == 200, rv.get_data(as_text=True)
        body = rv.get_json()
        ids.extend(item["icon_id"] for item in body["items"])
        if body["next_cursor"] is None:
            return ids
        cursor = body["next_cursor"]


def _expected_ids(library_id, count, id_offset=0):
    return sorted(f"I_{i + id_offset:08x}" for i in range(count))


def test_pagination_walk_covers_all_single_library(single_client):
    ids = _walk_ids(single_client, page_size=180, source=SINGLE_LIB)
    assert len(ids) == GIT_SINGLE
    assert ids == _expected_ids(SINGLE_LIB, GIT_SINGLE)


def test_pagination_walk_page_size_independent(single_client):
    ids_60 = _walk_ids(single_client, page_size=60, source=SINGLE_LIB)
    ids_180 = _walk_ids(single_client, page_size=180, source=SINGLE_LIB)
    assert ids_60 == ids_180


def test_page_size_capped_at_180(single_client):
    rv = single_client.get(
        "/api/icons", query_string={"page_size": 999, "source": SINGLE_LIB}
    )
    assert rv.status_code == 200
    assert len(rv.get_json()["items"]) == 180


def test_pagination_walk_multi_library_no_dup_or_miss(multi_client):
    ids = _walk_ids(multi_client, page_size=180, source="all")
    assert len(ids) == GIT_MULTI_A + GIT_MULTI_B + UPLOAD_MULTI
    assert len(set(ids)) == len(ids)


def test_pagination_walk_upload_filter(multi_client):
    ids = _walk_ids(multi_client, page_size=180, source="upload")
    assert len(ids) == UPLOAD_MULTI
    assert all(i.startswith("I_2") for i in ids)


# ---- EXPLAIN QUERY PLAN 索引契约 ----

_PAGE_LIBRARY_SQL = (
    "SELECT i.icon_id FROM icon i"
    " JOIN icon_location l"
    "   ON l.icon_id = i.icon_id AND l.library_id = i.library_id"
    " WHERE i.user_status = 'alive' AND i.source_status = 'alive'"
    " AND i.library_id = ?"
    " ORDER BY i.display_name COLLATE NOCASE ASC, i.icon_id ASC LIMIT 61"
)
_PAGE_ALL_SQL = (
    "SELECT i.icon_id FROM icon i"
    " JOIN icon_location l"
    "   ON l.icon_id = i.icon_id AND l.library_id = i.library_id"
    " WHERE i.user_status = 'alive' AND i.source_status = 'alive'"
    " ORDER BY i.display_name COLLATE NOCASE ASC, i.icon_id ASC LIMIT 61"
)
_PAGE_SEARCH_SQL = (
    "SELECT i.icon_id FROM icon i"
    " WHERE i.user_status = 'alive' AND i.source_status = 'alive'"
    " AND i.display_name LIKE ? ESCAPE '\\' COLLATE NOCASE"
    " ORDER BY i.display_name COLLATE NOCASE ASC, i.icon_id ASC LIMIT 61"
)
_AUTO_SYNC_SQL = (
    "SELECT library_id FROM library"
    " WHERE source_type = 'git' AND auto_sync_enabled = 1"
    " AND (? - last_sync_attempt_at) >= ?"
)
_DUPLICATES_SQL = (
    "SELECT i.original_name, i.content_hash FROM icon i"
    " WHERE i.library_id = ? AND i.user_status = 'alive'"
    " GROUP BY i.original_name, i.content_hash HAVING COUNT(*) > 1"
)
_ASSET_ID_SQL = (
    "SELECT i.content_hash, l.local_path, lib.directory_name"
    " FROM icon i"
    " JOIN icon_location l"
    "   ON l.icon_id = i.icon_id AND l.library_id = i.library_id"
    " JOIN library lib ON lib.library_id = i.library_id"
    " WHERE i.icon_id = ?"
)
_ASSET_UPLOAD_SQL = (
    "SELECT i.content_hash, l.local_path FROM icon_location l"
    " JOIN icon i ON i.icon_id = l.icon_id AND i.library_id = l.library_id"
    " WHERE l.library_id = 'upload' AND l.local_path = ?"
)
_ASSET_LIBRARY_SQL = (
    "SELECT i.content_hash, l.local_path, lib.directory_name"
    " FROM icon_location l"
    " JOIN icon i ON i.icon_id = l.icon_id AND i.library_id = l.library_id"
    " JOIN library lib ON lib.library_id = l.library_id"
    " WHERE l.library_id = ? AND l.source_path = ?"
)


def _plan(paths, sql, params=()):
    conn = db.connect(paths)
    try:
        return [
            row["detail"]
            for row in conn.execute("EXPLAIN QUERY PLAN " + sql, params).fetchall()
        ]
    finally:
        conn.close()


def _assert_no_table_scan(paths, sql, params=()):
    plan = _plan(paths, sql, params)
    assert not any("SCAN TABLE" in line for line in plan), f"出现全表扫描:\n{plan}"


def test_explain_page_library_filter_uses_index(single_paths):
    plan = _plan(single_paths, _PAGE_LIBRARY_SQL, (SINGLE_LIB,))
    assert any("idx_icon_library_display_name" in line for line in plan)
    assert any("library_id=?" in line for line in plan)


def test_explain_page_all_uses_global_index(single_paths):
    plan = _plan(single_paths, _PAGE_ALL_SQL)
    assert any("idx_icon_display_name" in line for line in plan)
    assert not any("SCAN TABLE" in line for line in plan)


def test_explain_page_search_no_table_scan(single_paths):
    _assert_no_table_scan(single_paths, _PAGE_SEARCH_SQL, ("%icon%",))
    plan = _plan(single_paths, _PAGE_SEARCH_SQL, ("%icon%",))
    assert any("idx_icon_display_name" in line for line in plan)


def test_explain_auto_sync_scan_uses_partial_index(single_paths):
    plan = _plan(single_paths, _AUTO_SYNC_SQL, (1_000_000, 86_400))
    assert any("idx_library_auto_sync_due" in line for line in plan)
    assert not any("SCAN TABLE" in line for line in plan)


def test_explain_duplicates_no_table_scan(multi_paths):
    _assert_no_table_scan(multi_paths, _DUPLICATES_SQL, (SINGLE_LIB,))
    plan = _plan(multi_paths, _DUPLICATES_SQL, (SINGLE_LIB,))
    assert any("SEARCH i USING INDEX" in line for line in plan)


def test_explain_assets_use_exact_lookups(single_paths, multi_paths):
    _assert_no_table_scan(single_paths, _ASSET_ID_SQL, ("I_00000000",))
    plan = _plan(single_paths, _ASSET_ID_SQL, ("I_00000000",))
    assert any("(icon_id=?)" in line for line in plan)

    _assert_no_table_scan(multi_paths, _ASSET_UPLOAD_SQL, ("upload-00000.svg",))
    plan = _plan(multi_paths, _ASSET_UPLOAD_SQL, ("upload-00000.svg",))
    assert any("(library_id=? AND local_path=?)" in line for line in plan)

    _assert_no_table_scan(
        multi_paths, _ASSET_LIBRARY_SQL, (SINGLE_LIB, "path/0.svg")
    )
    plan = _plan(multi_paths, _ASSET_LIBRARY_SQL, (SINGLE_LIB, "path/0.svg"))
    assert any("(library_id=? AND source_path=?)" in line for line in plan)


# ---- 外链：万级 fixture 下精确命中与未命中 ----

def test_external_link_hit_serves_exact_file(single_paths, single_client):
    target = (
        single_paths.libraries_dir / "perf-a" / "local" / "0.svg"
    )
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_bytes(b"<svg xmlns='http://www.w3.org/2000/svg'/>")
    rv = single_client.get("/I_00000000")
    assert rv.status_code == 200
    assert rv.data == b"<svg xmlns='http://www.w3.org/2000/svg'/>"


def test_external_link_miss_returns_default_svg(single_client):
    rv = single_client.get("/I_deadbeef")
    assert rv.status_code == 200
    assert rv.mimetype == "image/svg+xml"
    assert rv.headers.get("Cache-Control") == "no-cache"


# ---- 基准：宽松上界，防回归性退化 ----

def test_benchmark_page_query_and_full_walk(single_client):
    t0 = time.time()
    for _ in range(20):
        rv = single_client.get(
            "/api/icons", query_string={"page_size": 180, "source": SINGLE_LIB}
        )
        assert rv.status_code == 200
        assert len(rv.get_json()["items"]) == 180
    page_elapsed = time.time() - t0
    assert page_elapsed < 5.0, f"20 次单页查询耗时 {page_elapsed:.2f}s"

    t0 = time.time()
    ids = _walk_ids(single_client, page_size=180, source=SINGLE_LIB)
    walk_elapsed = time.time() - t0
    assert len(ids) == GIT_SINGLE
    assert walk_elapsed < 10.0, f"万级全遍历耗时 {walk_elapsed:.2f}s"
