"""GET /api/icons 列表查询与 PATCH 改名单测（PRD 13.7、8.3.3、批次 8）。"""

import pytest

from icon_library.bootstrap import create_app
from icon_library.config import build_paths
from icon_library.transactions import transaction

from .support import insert_git_library, make_paths, png_bytes, write_upload_file

HASH_A = "1" * 64
HASH_B = "2" * 64
LIB = "L_aaaaaaaa"


@pytest.fixture
def paths(tmp_path):
    return make_paths(tmp_path)


@pytest.fixture
def client(paths):
    return create_app(paths=paths).test_client()


def add_git_icon(paths, library_id, *, icon_id, source_path,
                 content_hash=HASH_A, display_name=None):
    name = source_path.rsplit("/", 1)[-1]
    with transaction(paths) as conn:
        conn.execute(
            "INSERT INTO icon (icon_id, library_id, original_name, display_name,"
            " content_hash, source_status, user_status)"
            " VALUES (?, ?, ?, ?, ?, 'alive', 'alive')",
            (icon_id, library_id, name, display_name or name, content_hash),
        )
        conn.execute(
            "INSERT INTO icon_location (library_id, local_path, icon_id,"
            " source_path, source_blob_id) VALUES (?, ?, ?, ?, ?)",
            (library_id, source_path, icon_id, source_path, "b" * 40),
        )


def add_upload_icon(paths, *, icon_id, filename, content=None):
    write_upload_file(paths, filename, content or png_bytes())
    with transaction(paths) as conn:
        conn.execute(
            "INSERT INTO icon (icon_id, library_id, original_name, display_name,"
            " content_hash, source_status, user_status)"
            " VALUES (?, 'upload', ?, ?, ?, 'alive', 'alive')",
            (icon_id, filename, filename, HASH_B),
        )
        conn.execute(
            "INSERT INTO icon_location (library_id, local_path, icon_id,"
            " source_path, source_blob_id) VALUES ('upload', ?, ?, NULL, NULL)",
            (filename, icon_id),
        )


def icon_ids(body):
    return [item["icon_id"] for item in body["items"]]


# ---- GET /api/icons：基础与排序 ----


def test_list_icons_empty(client):
    resp = client.get("/api/icons")
    assert resp.status_code == 200
    body = resp.get_json()
    assert body["items"] == []
    assert body["next_cursor"] is None


def test_list_icons_sorted_nocase_then_id(client, paths):
    insert_git_library(paths)
    add_git_icon(paths, LIB, icon_id="I_00000003", source_path="docker.svg",
                 display_name="Docker")
    add_git_icon(paths, LIB, icon_id="I_00000001", source_path="alpha.svg")
    add_git_icon(paths, LIB, icon_id="I_00000002", source_path="docker2.svg",
                 display_name="docker")
    resp = client.get("/api/icons")
    assert resp.status_code == 200
    assert icon_ids(resp.get_json()) == [
        "I_00000001", "I_00000002", "I_00000003"
    ]


def test_list_icons_item_shape(client, paths):
    insert_git_library(paths, display_name="Demo")
    add_git_icon(paths, LIB, icon_id="I_00000001", source_path="a.svg")
    item = client.get("/api/icons").get_json()["items"][0]
    assert item["icon_id"] == "I_00000001"
    assert item["display_name"] == "a.svg"
    assert item["original_name"] == "a.svg"
    assert item["library_id"] == LIB
    assert item["library_name"] == "Demo"
    assert item["format"] == "svg"
    assert item["thumbnail_url"] == "/api/icons/I_00000001/thumbnail"
    assert item["source_status"] == "alive"
    assert item["user_status"] == "alive"
    assert item["source_path"] == "a.svg"


def test_list_icons_upload_library_name(client, paths):
    add_upload_icon(paths, icon_id="I_00000001", filename="a.png")
    item = client.get("/api/icons").get_json()["items"][0]
    assert item["library_id"] == "upload"
    assert item["library_name"] == "Upload"


# ---- GET /api/icons：分页游标 ----


def test_list_icons_pagination_cursor(client, paths):
    insert_git_library(paths)
    for index in range(1, 7):
        add_git_icon(paths, LIB, icon_id=f"I_0000000{index}",
                     source_path=f"icon{index}.svg")
    first = client.get("/api/icons?page_size=4").get_json()
    assert len(first["items"]) == 4
    assert first["next_cursor"] is not None
    second = client.get(
        "/api/icons",
        query_string={
            "page_size": 4,
            "after_display_name": first["next_cursor"]["after_display_name"],
            "after_icon_id": first["next_cursor"]["after_icon_id"],
        },
    ).get_json()
    assert icon_ids(second) == [
        "I_00000005", "I_00000006"
    ]
    assert second["next_cursor"] is None
    combined = icon_ids(first) + icon_ids(second)
    assert combined == sorted(combined)


def test_list_icons_page_size_cap_and_errors(client, paths):
    insert_git_library(paths)
    for index in range(1, 4):
        add_git_icon(paths, LIB, icon_id=f"I_0000000{index}",
                     source_path=f"icon{index}.svg")
    resp = client.get("/api/icons?page_size=99999")
    assert resp.status_code == 200
    assert len(resp.get_json()["items"]) == 3
    resp = client.get("/api/icons?page_size=abc")
    assert resp.status_code == 400
    resp = client.get("/api/icons?page_size=0")
    assert resp.status_code == 400


# ---- GET /api/icons：筛选与搜索 ----


def test_list_icons_source_filter(client, paths):
    insert_git_library(paths, library_id=LIB)
    insert_git_library(paths, library_id="L_bbbbbbbb", source_url="https://x.test/r2",
                       directory_name="lib2")
    add_git_icon(paths, LIB, icon_id="I_00000001", source_path="a.svg")
    add_git_icon(paths, "L_bbbbbbbb", icon_id="I_00000002", source_path="b.svg")
    add_upload_icon(paths, icon_id="I_00000003", filename="c.png")
    assert icon_ids(client.get("/api/icons").get_json()) == [
        "I_00000001", "I_00000002", "I_00000003"
    ]
    assert icon_ids(client.get("/api/icons?source=upload").get_json()) == [
        "I_00000003"
    ]
    assert icon_ids(client.get("/api/icons?source=L_bbbbbbbb").get_json()) == [
        "I_00000002"
    ]
    resp = client.get("/api/icons?source=bogus")
    assert resp.status_code == 400
    assert resp.get_json()["error"]["code"] == "invalid_source"


def test_list_icons_search_fields(client, paths):
    insert_git_library(paths)
    add_git_icon(paths, LIB, icon_id="I_00000001", source_path="docker.svg",
                 display_name="容器图标")
    add_git_icon(paths, LIB, icon_id="I_00000002", source_path="other.svg",
                 display_name="docker")
    resp = client.get("/api/icons?q=docker")
    assert icon_ids(resp.get_json()) == ["I_00000002"]
    resp = client.get("/api/icons?q=docker&fields=original_name")
    assert icon_ids(resp.get_json()) == ["I_00000001"]
    resp = client.get("/api/icons?q=docker&fields=both")
    assert icon_ids(resp.get_json()) == ["I_00000002", "I_00000001"]
    resp = client.get("/api/icons?q=%E5%AE%B9%E5%99%A8")
    assert icon_ids(resp.get_json()) == ["I_00000001"]
    resp = client.get("/api/icons?fields=title")
    assert resp.status_code == 400
    assert resp.get_json()["error"]["code"] == "invalid_fields"


def test_list_icons_formats_filter(client, paths):
    insert_git_library(paths)
    add_git_icon(paths, LIB, icon_id="I_00000001", source_path="a.svg")
    add_git_icon(paths, LIB, icon_id="I_00000002", source_path="b.png")
    add_git_icon(paths, LIB, icon_id="I_00000003", source_path="c.jpeg")
    assert icon_ids(client.get("/api/icons?formats=svg,png").get_json()) == [
        "I_00000001", "I_00000002"
    ]
    assert icon_ids(client.get("/api/icons?formats=jpg").get_json()) == [
        "I_00000003"
    ]
    resp = client.get("/api/icons?formats=psd")
    assert resp.status_code == 400
    assert resp.get_json()["error"]["code"] == "invalid_formats"


def test_list_icons_search_escapes_like_patterns(client, paths):
    insert_git_library(paths)
    add_git_icon(paths, LIB, icon_id="I_00000001", source_path="100%.svg")
    add_git_icon(paths, LIB, icon_id="I_00000002", source_path="abc.svg")
    resp = client.get("/api/icons?q=%25")
    assert icon_ids(resp.get_json()) == ["I_00000001"]


# ---- PATCH /api/icons/{id}：改名 ----


def test_rename_icon_success(client, paths):
    insert_git_library(paths)
    add_git_icon(paths, LIB, icon_id="I_00000001", source_path="a.svg")
    resp = client.patch("/api/icons/I_00000001", json={"display_name": "新名字"})
    assert resp.status_code == 200
    assert resp.get_json() == {"icon_id": "I_00000001", "display_name": "新名字"}


def test_rename_icon_conflict_same_source_nocase(client, paths):
    insert_git_library(paths)
    add_git_icon(paths, LIB, icon_id="I_00000001", source_path="a.svg",
                 display_name="Docker")
    add_git_icon(paths, LIB, icon_id="I_00000002", source_path="b.svg",
                 display_name="docker")
    resp = client.patch("/api/icons/I_00000001", json={"display_name": "docker"})
    assert resp.status_code == 409
    assert resp.get_json()["error"]["code"] == "conflict_name_exists"


def test_rename_icon_allowed_across_sources(client, paths):
    insert_git_library(paths, library_id=LIB)
    insert_git_library(paths, library_id="L_bbbbbbbb", source_url="https://x.test/r2",
                       directory_name="lib2")
    add_git_icon(paths, LIB, icon_id="I_00000001", source_path="a.svg",
                 display_name="same")
    add_git_icon(paths, "L_bbbbbbbb", icon_id="I_00000002", source_path="b.svg",
                 display_name="same")
    resp = client.patch("/api/icons/I_00000001", json={"display_name": "same"})
    assert resp.status_code == 200


def test_rename_icon_rejects_upload_and_bad_input(client, paths):
    add_upload_icon(paths, icon_id="I_00000001", filename="a.png")
    resp = client.patch("/api/icons/I_00000001", json={"display_name": "x"})
    assert resp.status_code == 400
    assert resp.get_json()["error"]["code"] == "unsupported_icon_source"
    insert_git_library(paths)
    add_git_icon(paths, LIB, icon_id="I_00000002", source_path="a.svg")
    resp = client.patch("/api/icons/I_00000002", json={"display_name": "  "})
    assert resp.status_code == 400
    assert resp.get_json()["error"]["code"] == "invalid_display_name"
    resp = client.patch("/api/icons/I_00000002", json={"display_name": "x", "other": 1})
    assert resp.status_code == 400
    assert resp.get_json()["error"]["code"] == "unknown_field"
    resp = client.patch("/api/icons/I_deadbeef", json={"display_name": "x"})
    assert resp.status_code == 404


def test_deleted_icons_hidden_from_list(client, paths):
    """远端先删（deleted/alive）与用户已删（alive/deleted）不出现在卡片。"""
    insert_git_library(paths)
    add_git_icon(paths, "L_aaaaaaaa", icon_id="I_00000001", source_path="a.png")
    with transaction(paths) as conn:
        conn.execute(
            "UPDATE icon SET source_status = 'deleted'"
            " WHERE icon_id = 'I_00000001'"
        )
    add_git_icon(paths, "L_aaaaaaaa", icon_id="I_00000002", source_path="b.png")
    with transaction(paths) as conn:
        conn.execute(
            "UPDATE icon SET user_status = 'deleted'"
            " WHERE icon_id = 'I_00000002'"
        )

    body = client.get("/api/icons").get_json()
    assert body["items"] == []


def test_list_icons_returns_total_count(client, paths):
    """游标模式与页码模式都返回 total_count（决策记录：页码跳转与动态 offset）。"""
    insert_git_library(paths)
    for index in range(1, 7):
        add_git_icon(paths, LIB, icon_id=f"I_0000000{index}",
                     source_path=f"icon{index}.svg")
    cursor_body = client.get("/api/icons?page_size=4").get_json()
    assert cursor_body["total_count"] == 6
    page_body = client.get("/api/icons?page_size=4&page=1").get_json()
    assert page_body["total_count"] == 6


def test_list_icons_page_jump(client, paths):
    """page=N 按 offset 定位第 N 页，与游标首页数据一致（决策记录 1 条）。"""
    insert_git_library(paths)
    for index in range(1, 26):
        add_git_icon(paths, LIB, icon_id=f"I_{index:08d}",
                     source_path=f"icon{index:02d}.svg")
    first = client.get("/api/icons?page_size=10&page=1").get_json()
    second = client.get("/api/icons?page_size=10&page=2").get_json()
    third = client.get("/api/icons?page_size=10&page=3").get_json()
    assert icon_ids(first) == [
        "I_00000001", "I_00000002", "I_00000003", "I_00000004",
        "I_00000005", "I_00000006", "I_00000007", "I_00000008",
        "I_00000009", "I_00000010",
    ]
    assert icon_ids(second) == [
        "I_00000011", "I_00000012", "I_00000013", "I_00000014",
        "I_00000015", "I_00000016", "I_00000017", "I_00000018",
        "I_00000019", "I_00000020",
    ]
    assert icon_ids(third) == [
        "I_00000021", "I_00000022", "I_00000023", "I_00000024",
        "I_00000025",
    ]
    assert first["total_count"] == 25
    assert second["next_cursor"] is not None
    assert third["next_cursor"] is None
    cursor_first = client.get("/api/icons?page_size=10").get_json()
    assert icon_ids(cursor_first) == icon_ids(first)


def test_list_icons_page_out_of_range(client, paths):
    """页码超出总页数：返回空列表，total_count 仍为真实总数。"""
    insert_git_library(paths)
    for index in range(1, 6):
        add_git_icon(paths, LIB, icon_id=f"I_0000000{index}",
                     source_path=f"icon{index}.svg")
    body = client.get("/api/icons?page_size=4&page=99").get_json()
    assert body["items"] == []
    assert body["next_cursor"] is None
    assert body["total_count"] == 5


def test_list_icons_page_cursor_conflict(client, paths):
    """page 与 after_* 游标互斥：同时传入返回 400（决策记录 1 条）。"""
    insert_git_library(paths)
    add_git_icon(paths, LIB, icon_id="I_00000001", source_path="a.svg")
    resp = client.get(
        "/api/icons",
        query_string={
            "page": 2,
            "after_display_name": "a.svg",
            "after_icon_id": "I_00000001",
        },
    )
    assert resp.status_code == 400
    assert resp.get_json()["error"]["code"] == "conflicting_pagination"


def test_list_icons_page_invalid(client, paths):
    """非法页码（0、负数、非数字）返回 400。"""
    insert_git_library(paths)
    add_git_icon(paths, LIB, icon_id="I_00000001", source_path="a.svg")
    for bad in ("0", "-1", "abc"):
        resp = client.get("/api/icons", query_string={"page": bad})
        assert resp.status_code == 400
        assert resp.get_json()["error"]["code"] == "invalid_page"


def test_initial_letter_filter_nocase(client, paths):
    """initial：A-Z 大小写不敏感；# 收纳非字母开头（决策记录-图标首字母快速筛选）。"""
    insert_git_library(paths)
    add_git_icon(paths, LIB, icon_id="I_00000001", source_path="alpha.svg",
                 display_name="Alpha")
    add_git_icon(paths, LIB, icon_id="I_00000002", source_path="apple.svg")
    add_git_icon(paths, LIB, icon_id="I_00000003", source_path="docker.svg")
    add_git_icon(paths, LIB, icon_id="I_00000004", source_path="123.svg")
    add_git_icon(paths, LIB, icon_id="I_00000005", source_path="图标.svg")

    resp = client.get("/api/icons?initial=a")
    assert resp.status_code == 200
    assert icon_ids(resp.get_json()) == ["I_00000001", "I_00000002"]

    resp = client.get("/api/icons?initial=D")
    assert icon_ids(resp.get_json()) == ["I_00000003"]

    resp = client.get("/api/icons?initial=%23")
    assert resp.status_code == 200
    assert icon_ids(resp.get_json()) == ["I_00000004", "I_00000005"]


def test_initial_letter_filter_with_source_and_search(client, paths):
    """initial 与来源/搜索叠加（二次筛选）。"""
    insert_git_library(paths)
    add_git_icon(paths, LIB, icon_id="I_00000001", source_path="alpha.svg")
    add_upload_icon(paths, icon_id="I_00000002", filename="apple.png")
    resp = client.get("/api/icons?initial=a&source=upload")
    assert icon_ids(resp.get_json()) == ["I_00000002"]


def test_initial_invalid_400(client):
    for value in ("ab", "1", "@", "A2"):
        resp = client.get("/api/icons", query_string={"initial": value})
        assert resp.status_code == 400
        assert resp.get_json()["error"]["code"] == "invalid_initial"
