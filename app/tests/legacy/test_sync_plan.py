"""同步计划生成（PRD 8.5.2 步骤 3-4、8.6）。"""

from icon_library.sync.plan import build_plan, plan_has_changes
from icon_library.transactions import transaction

from .support import insert_git_library, make_paths

HASH = "0" * 64


def add_icon(conn, library_id, *, icon_id, source_path, blob_id,
             source_status="alive", user_status="alive"):
    conn.execute(
        "INSERT INTO icon (icon_id, library_id, original_name, display_name,"
        " content_hash, source_status, user_status)"
        " VALUES (?, ?, ?, ?, ?, ?, ?)",
        (icon_id, library_id, source_path.rsplit("/", 1)[-1],
         source_path.rsplit("/", 1)[-1], HASH, source_status, user_status),
    )
    conn.execute(
        "INSERT INTO icon_location (library_id, local_path, icon_id, source_path,"
        " source_blob_id) VALUES (?, ?, ?, ?, ?)",
        (library_id, source_path, icon_id, source_path, blob_id),
    )


def add_ignore(conn, library_id, *, icon_id, source_path, blob_id, reason="user_deleted"):
    conn.execute(
        "INSERT INTO icon_ignore (library_id, source_path, source_blob_id, icon_id,"
        " reason, created_at) VALUES (?, ?, ?, ?, ?, 1)",
        (library_id, source_path, blob_id, icon_id, reason),
    )


def add_conflict(conn, library_id, *, source_path, existing_icon_id,
                 existing_blob_id, remote_blob_id, kind="reused_after_user_deleted"):
    conn.execute(
        "INSERT INTO icon_sync_conflict (library_id, source_path,"
        " existing_icon_id, existing_source_blob_id, remote_blob_id, kind,"
        " remote_revision, detected_at, last_seen_at)"
        " VALUES (?, ?, ?, ?, ?, ?, 'rev', 1, 1)",
        (library_id, source_path, existing_icon_id, existing_blob_id,
         remote_blob_id, kind),
    )


def empty_plan():
    return {
        "create": [], "replace": [], "migrate": [], "remote_deleted": [],
        "conflicts": [], "conflict_stale": [], "ignore_restores": [],
    }


def tree(entries):
    """entries: [(path, blob)] → 计划层目录树。"""
    return [
        {"source_path": path, "blob_id": blob, "size": 1} for path, blob in entries
    ]


def test_new_path_create(tmp_path):
    paths = make_paths(tmp_path)
    insert_git_library(paths)
    with transaction(paths) as conn:
        plan = build_plan(conn, "L_aaaaaaaa", tree([("a.png", "b1")]), "rev")
    assert plan["create"] == [{"source_path": "a.png", "blob_id": "b1", "size": 1}]
    assert plan["replace"] == [] and plan["remote_deleted"] == []
    assert plan_has_changes(plan)


def test_unchanged_skipped(tmp_path):
    paths = make_paths(tmp_path)
    insert_git_library(paths)
    with transaction(paths) as conn:
        add_icon(conn, "L_aaaaaaaa", icon_id="I_00000001", source_path="a.png", blob_id="b1")
        plan = build_plan(conn, "L_aaaaaaaa", tree([("a.png", "b1")]), "rev")
    assert plan == empty_plan()
    assert not plan_has_changes(plan)


def test_same_path_new_blob_replace(tmp_path):
    paths = make_paths(tmp_path)
    insert_git_library(paths)
    with transaction(paths) as conn:
        add_icon(conn, "L_aaaaaaaa", icon_id="I_00000001", source_path="a.png", blob_id="b1")
        plan = build_plan(conn, "L_aaaaaaaa", tree([("a.png", "b2")]), "rev")
    assert plan["replace"][0]["icon_id"] == "I_00000001"
    assert plan["replace"][0]["blob_id"] == "b2"
    assert plan["create"] == [] and plan["remote_deleted"] == []


def test_user_deleted_new_blob_conflict(tmp_path):
    paths = make_paths(tmp_path)
    insert_git_library(paths)
    with transaction(paths) as conn:
        add_icon(conn, "L_aaaaaaaa", icon_id="I_00000001", source_path="a.png", blob_id="b1")
        add_ignore(conn, "L_aaaaaaaa", icon_id="I_00000001", source_path="a.png", blob_id="b1")
        plan = build_plan(conn, "L_aaaaaaaa", tree([("a.png", "b2")]), "rev")
    assert len(plan["conflicts"]) == 1
    conflict = plan["conflicts"][0]
    assert conflict["kind"] == "reused_after_user_deleted"
    assert conflict["source_path"] == "a.png"
    assert conflict["existing_icon_id"] == "I_00000001"
    assert conflict["remote_blob_id"] == "b2"
    assert conflict["remote_revision"] == "rev"
    assert conflict["conflict_id"] is None
    assert plan_has_changes(plan)


def test_remote_deleted(tmp_path):
    paths = make_paths(tmp_path)
    insert_git_library(paths)
    with transaction(paths) as conn:
        add_icon(conn, "L_aaaaaaaa", icon_id="I_00000001", source_path="a.png", blob_id="b1")
        plan = build_plan(conn, "L_aaaaaaaa", tree([("other.png", "b9")]), "rev")
    assert plan["remote_deleted"] == ["a.png"]
    assert plan["create"][0]["source_path"] == "other.png"


def test_remote_deleted_already_deleted_skipped(tmp_path):
    paths = make_paths(tmp_path)
    insert_git_library(paths)
    with transaction(paths) as conn:
        add_icon(conn, "L_aaaaaaaa", icon_id="I_00000001", source_path="a.png",
                 blob_id="b1", source_status="deleted")
        plan = build_plan(conn, "L_aaaaaaaa", tree([]), "rev")
    assert plan["remote_deleted"] == []


def test_remote_deleted_with_ignore_skipped(tmp_path):
    paths = make_paths(tmp_path)
    insert_git_library(paths)
    with transaction(paths) as conn:
        add_icon(conn, "L_aaaaaaaa", icon_id="I_00000001", source_path="a.png", blob_id="b1")
        add_ignore(conn, "L_aaaaaaaa", icon_id="I_00000001", source_path="a.png",
                   blob_id="b1", reason="preserve_source_deleted")
        plan = build_plan(conn, "L_aaaaaaaa", tree([]), "rev")
    assert plan["remote_deleted"] == []


def test_user_deleted_with_new_blob_conflict(tmp_path):
    paths = make_paths(tmp_path)
    insert_git_library(paths)
    with transaction(paths) as conn:
        add_icon(conn, "L_aaaaaaaa", icon_id="I_00000001", source_path="a.png",
                 blob_id="b1", user_status="deleted")
        add_ignore(conn, "L_aaaaaaaa", icon_id="I_00000001", source_path="a.png", blob_id="b1")
        plan = build_plan(conn, "L_aaaaaaaa", tree([("a.png", "b2")]), "rev")
    assert plan["conflicts"][0]["kind"] == "reused_after_user_deleted"
    assert plan["replace"] == [] and plan["remote_deleted"] == []


def test_preserve_same_blob_restores(tmp_path):
    paths = make_paths(tmp_path)
    insert_git_library(paths)
    with transaction(paths) as conn:
        add_icon(conn, "L_aaaaaaaa", icon_id="I_00000001", source_path="a.png", blob_id="b1")
        add_ignore(conn, "L_aaaaaaaa", icon_id="I_00000001", source_path="a.png",
                   blob_id="b1", reason="preserve_source_deleted")
        plan = build_plan(conn, "L_aaaaaaaa", tree([("a.png", "b1")]), "rev")
    assert plan["ignore_restores"] == [
        {"source_path": "a.png", "icon_id": "I_00000001", "conflict_id": None}
    ]
    assert plan["conflicts"] == [] and plan["conflict_stale"] == []
    assert plan_has_changes(plan)


def test_user_deleted_same_blob_skipped(tmp_path):
    paths = make_paths(tmp_path)
    insert_git_library(paths)
    with transaction(paths) as conn:
        add_icon(conn, "L_aaaaaaaa", icon_id="I_00000001", source_path="a.png", blob_id="b1")
        add_ignore(conn, "L_aaaaaaaa", icon_id="I_00000001", source_path="a.png", blob_id="b1")
        plan = build_plan(conn, "L_aaaaaaaa", tree([("a.png", "b1")]), "rev")
    assert plan == empty_plan()
    assert not plan_has_changes(plan)


def test_preserve_new_blob_conflict(tmp_path):
    paths = make_paths(tmp_path)
    insert_git_library(paths)
    with transaction(paths) as conn:
        add_icon(conn, "L_aaaaaaaa", icon_id="I_00000001", source_path="a.png", blob_id="b1")
        add_ignore(conn, "L_aaaaaaaa", icon_id="I_00000001", source_path="a.png",
                   blob_id="b1", reason="preserve_source_deleted")
        plan = build_plan(conn, "L_aaaaaaaa", tree([("a.png", "b2")]), "rev")
    assert plan["conflicts"][0]["kind"] == "reused_after_preserve"


def test_open_conflict_updated_with_existing_id(tmp_path):
    paths = make_paths(tmp_path)
    insert_git_library(paths)
    with transaction(paths) as conn:
        add_icon(conn, "L_aaaaaaaa", icon_id="I_00000001", source_path="a.png", blob_id="b1")
        add_ignore(conn, "L_aaaaaaaa", icon_id="I_00000001", source_path="a.png",
                   blob_id="b1", reason="preserve_source_deleted")
        add_conflict(conn, "L_aaaaaaaa", source_path="a.png",
                     existing_icon_id="I_00000001", existing_blob_id="b1",
                     remote_blob_id="b2", kind="reused_after_preserve")
        plan = build_plan(conn, "L_aaaaaaaa", tree([("a.png", "b3")]), "rev2")
    assert plan["conflicts"][0]["remote_blob_id"] == "b3"
    assert plan["conflicts"][0]["remote_revision"] == "rev2"
    assert plan["conflicts"][0]["conflict_id"] is not None


def test_open_conflict_stale_when_remote_gone(tmp_path):
    paths = make_paths(tmp_path)
    insert_git_library(paths)
    with transaction(paths) as conn:
        add_icon(conn, "L_aaaaaaaa", icon_id="I_00000001", source_path="a.png", blob_id="b1")
        add_ignore(conn, "L_aaaaaaaa", icon_id="I_00000001", source_path="a.png",
                   blob_id="b1", reason="preserve_source_deleted")
        add_conflict(conn, "L_aaaaaaaa", source_path="a.png",
                     existing_icon_id="I_00000001", existing_blob_id="b1",
                     remote_blob_id="b2", kind="reused_after_preserve")
        plan = build_plan(conn, "L_aaaaaaaa", tree([]), "rev")
    assert plan["conflict_stale"] == ["a.png"]
    assert plan["conflicts"] == []


def test_open_conflict_blob_reverted_preserve_restores(tmp_path):
    paths = make_paths(tmp_path)
    insert_git_library(paths)
    with transaction(paths) as conn:
        add_icon(conn, "L_aaaaaaaa", icon_id="I_00000001", source_path="a.png", blob_id="b1")
        add_ignore(conn, "L_aaaaaaaa", icon_id="I_00000001", source_path="a.png",
                   blob_id="b1", reason="preserve_source_deleted")
        add_conflict(conn, "L_aaaaaaaa", source_path="a.png",
                     existing_icon_id="I_00000001", existing_blob_id="b1",
                     remote_blob_id="b2", kind="reused_after_preserve")
        plan = build_plan(conn, "L_aaaaaaaa", tree([("a.png", "b1")]), "rev")
    assert plan["ignore_restores"][0]["conflict_id"] is not None
    assert plan["conflict_stale"] == ["a.png"]


def test_deleted_alive_no_ignore_same_blob_skipped(tmp_path):
    paths = make_paths(tmp_path)
    insert_git_library(paths)
    with transaction(paths) as conn:
        add_icon(conn, "L_aaaaaaaa", icon_id="I_00000001", source_path="a.png",
                 blob_id="b1", source_status="deleted")
        plan = build_plan(conn, "L_aaaaaaaa", tree([("a.png", "b1")]), "rev")
    assert plan == empty_plan()
    assert not plan_has_changes(plan)


def test_deleted_alive_no_ignore_new_blob_skipped(tmp_path):
    paths = make_paths(tmp_path)
    insert_git_library(paths)
    with transaction(paths) as conn:
        add_icon(conn, "L_aaaaaaaa", icon_id="I_00000001", source_path="a.png",
                 blob_id="b1", source_status="deleted")
        plan = build_plan(conn, "L_aaaaaaaa", tree([("a.png", "b2")]), "rev")
    assert plan == empty_plan()
    assert not plan_has_changes(plan)


def test_plan_is_library_scoped(tmp_path):
    """重复/计划严格以同一 Library 为边界（PRD 8.7.2 精神）。"""
    paths = make_paths(tmp_path)
    insert_git_library(paths, library_id="L_aaaaaaaa", directory_name="a")
    insert_git_library(
        paths, library_id="L_bbbbbbbb", directory_name="b",
        source_url="https://example.com/repo-b",
    )
    with transaction(paths) as conn:
        add_icon(conn, "L_aaaaaaaa", icon_id="I_00000001", source_path="a.png", blob_id="b1")
        plan = build_plan(conn, "L_bbbbbbbb", tree([("a.png", "b1")]), "rev")
    assert plan["create"] == [{"source_path": "a.png", "blob_id": "b1", "size": 1}]


# ---- 批次 14 补充：一对一正确路径迁移（PRD 11.4、8.6） ----

def test_plan_one_to_one_path_migration(tmp_path):
    paths = make_paths(tmp_path)
    insert_git_library(paths)
    with transaction(paths) as conn:
        add_icon(conn, "L_aaaaaaaa", icon_id="I_00000001",
                 source_path="old/a.png", blob_id="b1")
        plan = build_plan(conn, "L_aaaaaaaa", tree([("new/a.png", "b1")]), "rev")
    assert plan["migrate"] == [
        {
            "old_source_path": "old/a.png",
            "new_source_path": "new/a.png",
            "icon_id": "I_00000001",
            "local_path": "old/a.png",
            "blob_id": "b1",
        }
    ]
    assert plan["create"] == []
    assert plan["remote_deleted"] == []


def test_plan_migration_requires_same_blob(tmp_path):
    paths = make_paths(tmp_path)
    insert_git_library(paths)
    with transaction(paths) as conn:
        add_icon(conn, "L_aaaaaaaa", icon_id="I_00000001",
                 source_path="old/a.png", blob_id="b1")
        plan = build_plan(conn, "L_aaaaaaaa", tree([("new/a.png", "b2")]), "rev")
    assert plan["migrate"] == []
    assert plan["create"][0]["source_path"] == "new/a.png"
    assert plan["remote_deleted"] == ["old/a.png"]


def test_plan_migration_requires_same_filename(tmp_path):
    paths = make_paths(tmp_path)
    insert_git_library(paths)
    with transaction(paths) as conn:
        add_icon(conn, "L_aaaaaaaa", icon_id="I_00000001",
                 source_path="old/a.png", blob_id="b1")
        plan = build_plan(conn, "L_aaaaaaaa", tree([("new/b.png", "b1")]), "rev")
    assert plan["migrate"] == []
    assert plan["create"][0]["source_path"] == "new/b.png"
    assert plan["remote_deleted"] == ["old/a.png"]


def test_plan_migration_ambiguous_multi_old_skipped(tmp_path):
    """多个旧路径与单个新候选无法唯一对应：不猜测迁移（PRD 11.4）。"""
    paths = make_paths(tmp_path)
    insert_git_library(paths)
    with transaction(paths) as conn:
        add_icon(conn, "L_aaaaaaaa", icon_id="I_00000001",
                 source_path="x/a.png", blob_id="b1")
        add_icon(conn, "L_aaaaaaaa", icon_id="I_00000002",
                 source_path="y/a.png", blob_id="b1")
        plan = build_plan(conn, "L_aaaaaaaa", tree([("new/a.png", "b1")]), "rev")
    assert plan["migrate"] == []
    assert plan["create"][0]["source_path"] == "new/a.png"
    assert sorted(plan["remote_deleted"]) == ["x/a.png", "y/a.png"]


def test_plan_migration_not_when_old_ignored(tmp_path):
    """旧路径带 Ignore 时不属于可迁移对象（不进入 remote_deleted）。"""
    paths = make_paths(tmp_path)
    insert_git_library(paths)
    with transaction(paths) as conn:
        add_icon(conn, "L_aaaaaaaa", icon_id="I_00000001",
                 source_path="old/a.png", blob_id="b1")
        add_ignore(conn, "L_aaaaaaaa", icon_id="I_00000001",
                   source_path="old/a.png", blob_id="b1")
        plan = build_plan(conn, "L_aaaaaaaa", tree([("new/a.png", "b1")]), "rev")
    assert plan["migrate"] == []
    assert plan["create"][0]["source_path"] == "new/a.png"
    assert plan["remote_deleted"] == []
