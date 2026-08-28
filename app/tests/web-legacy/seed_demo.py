"""批次 8 Playwright 测试演示数据种子。

生成：1 个 Git Library、30 个 Git 图标（含 3 对重复候选）、70 个 Upload
图标；图标写入本地文件并生成缩略图。用法：
    python seed_demo.py <data_dir>
"""

import sys
from pathlib import Path

from icon_library import thumbnails
from icon_library.config import build_paths
from icon_library.libraries.identity import write_identity_file
from icon_library.schema import initialize
from icon_library.transactions import transaction

GIT_LIBRARY_ID = "L_aaaaaaaa"
HASH_A = "1" * 64
HASH_B = "2" * 64
HASH_C = "3" * 64


def svg_bytes(color: str) -> bytes:
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" width="64" height="64">'
        f'<rect width="64" height="64" fill="{color}"/></svg>'
    ).encode()


def png_bytes(color=(32, 96, 160, 255)) -> bytes:
    import io

    from PIL import Image

    output = io.BytesIO()
    Image.new("RGBA", (4, 4), color).save(output, format="PNG")
    return output.getvalue()


def seed(data_dir: Path) -> None:
    paths = build_paths(config_dir=data_dir / "config", icons_dir=data_dir / "icons")
    paths.ensure_dirs()
    initialize(paths)

    with transaction(paths) as conn:
        conn.execute(
            "INSERT INTO library (library_id, original_name, display_name,"
            " source_type, source_url, directory_name, tracked_branch,"
            " last_remote_revision, last_sync_attempt_at,"
            " last_successful_sync_at, auto_sync_enabled, sync_status)"
            " VALUES (?, ?, ?, 'git', ?, ?, 'main', ?, 0, 0, 0, 'ready')",
            (GIT_LIBRARY_ID, "Demo Library", "Demo Library",
             "https://example.com/demo", "lib", "a" * 40),
        )
        _insert_git_icons(conn, paths)
        _insert_pending_fixtures(conn, paths)
        _insert_notifications(conn)

    for icon_id, file_path in _PENDING_THUMBNAILS:
        thumbnails.generate_thumbnail(paths, icon_id, str(file_path))


_PENDING_THUMBNAILS = []


def _insert_git_icons(conn, paths) -> None:
    """30 个普通 Git 图标 + 6 个重复候选（3 对同文件名同 Hash 不同路径）。"""
    base = paths.libraries_dir / "lib"
    base.mkdir(parents=True, exist_ok=True)
    write_identity_file(base, GIT_LIBRARY_ID, "Demo Library",
                        "https://example.com/demo")
    seq = 0

    def add(icon_id, source_path, content_hash, content):
        nonlocal seq
        seq += 1
        name = source_path.rsplit("/", 1)[-1]
        conn.execute(
            "INSERT INTO icon (icon_id, library_id, original_name, display_name,"
            " content_hash, source_status, user_status)"
            " VALUES (?, ?, ?, ?, ?, 'alive', 'alive')",
            (icon_id, GIT_LIBRARY_ID, name, name, content_hash),
        )
        conn.execute(
            "INSERT INTO icon_location (library_id, local_path, icon_id,"
            " source_path, source_blob_id) VALUES (?, ?, ?, ?, ?)",
            (GIT_LIBRARY_ID, source_path, icon_id, source_path, "b" * 40),
        )
        file_path = base / source_path
        file_path.parent.mkdir(parents=True, exist_ok=True)
        file_path.write_bytes(content)
        _PENDING_THUMBNAILS.append((icon_id, file_path))

    colors = [
        "#3366cc", "#cc3366", "#33cc66", "#cc6633", "#6633cc", "#33cccc",
        "#cccc33", "#9933cc", "#cc9933", "#339966", "#996633", "#336699",
    ]
    for index in range(30):
        add(
            f"I_{index + 1:08x}",
            f"icons/git-{index:02d}.svg",
            HASH_B,
            svg_bytes(colors[index % len(colors)]),
        )
    pair_colors = ["#111111", "#222222", "#333333"]
    for pair, color in enumerate(pair_colors):
        content = svg_bytes(color)
        offset = 30 + pair * 2
        add(
            f"I_{offset + 1:08x}", f"dup/docker-{pair}.svg", HASH_A, content
        )
        add(
            f"I_{offset + 2:08x}", f"dup/legacy/docker-{pair}.svg", HASH_A, content
        )

    upload_dir = paths.upload_dir
    upload_dir.mkdir(parents=True, exist_ok=True)
    upload_colors = [
        (240, 98, 146), (101, 116, 205), (121, 192, 255), (255, 179, 71),
        (129, 212, 250), (174, 213, 129), (255, 138, 128), (255, 213, 79),
    ]
    for index in range(70):
        icon_id = f"I_{100 + index:08x}"
        filename = f"upload-{index:02d}.png"
        file_path = upload_dir / filename
        file_path.write_bytes(png_bytes(upload_colors[index % len(upload_colors)]))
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
        _PENDING_THUMBNAILS.append((icon_id, file_path))


def _insert_pending_fixtures(conn, paths) -> None:
    """批次 11 场景：1 条远端先删 + 1 条路径复用冲突。"""
    base = paths.libraries_dir / "lib"
    conn.execute(
        "INSERT INTO icon (icon_id, library_id, original_name, display_name,"
        " content_hash, source_status, user_status)"
        " VALUES ('I_00000025', ?, 'remote-deleted.svg', 'remote-deleted.svg',"
        " ?, 'deleted', 'alive')",
        (GIT_LIBRARY_ID, HASH_C),
    )
    conn.execute(
        "INSERT INTO icon_location (library_id, local_path, icon_id, source_path,"
        " source_blob_id) VALUES (?, 'icons/remote-deleted.svg',"
        " 'I_00000025', 'icons/remote-deleted.svg', 'b1')",
        (GIT_LIBRARY_ID,),
    )
    remote_path = base / "icons" / "remote-deleted.svg"
    remote_path.parent.mkdir(parents=True, exist_ok=True)
    remote_path.write_bytes(svg_bytes("#444444"))
    _PENDING_THUMBNAILS.append(("I_00000025", remote_path))

    conn.execute(
        "INSERT INTO icon (icon_id, library_id, original_name, display_name,"
        " content_hash, source_status, user_status)"
        " VALUES ('I_00000026', ?, 'conflict.svg', 'conflict.svg',"
        " ?, 'alive', 'deleted')",
        (GIT_LIBRARY_ID, HASH_C),
    )
    conn.execute(
        "INSERT INTO icon_location (library_id, local_path, icon_id, source_path,"
        " source_blob_id) VALUES (?, 'icons/conflict.svg',"
        " 'I_00000026', 'icons/conflict.svg', 'b2')",
        (GIT_LIBRARY_ID,),
    )
    conn.execute(
        "INSERT INTO icon_ignore (library_id, source_path, source_blob_id,"
        " icon_id, reason, created_at)"
        " VALUES (?, 'icons/conflict.svg', 'b2', 'I_00000026',"
        " 'user_deleted', 1)",
        (GIT_LIBRARY_ID,),
    )
    conn.execute(
        "INSERT INTO icon_sync_conflict (library_id, source_path,"
        " existing_icon_id, existing_source_blob_id, remote_blob_id, kind,"
        " remote_revision, detected_at, last_seen_at)"
        " VALUES (?, 'icons/conflict.svg', 'I_00000026', 'b2', 'b3',"
        " 'reused_after_user_deleted', ?, 1, 1)",
        (GIT_LIBRARY_ID, "a" * 40),
    )
    conflict_path = base / "icons" / "conflict.svg"
    conflict_path.write_bytes(svg_bytes("#555555"))
    _PENDING_THUMBNAILS.append(("I_00000026", conflict_path))


def _insert_notifications(conn) -> None:
    """批次 11 场景：1 条已读同步失败 + 1 条未读同步冲突（identity 异常由启动扫描写入）。"""
    import time

    now = int(time.time())
    conn.execute(
        "INSERT INTO notification (kind, library_id, library_name, ref_id,"
        " summary, created_at, read_at)"
        " VALUES ('sync_failed', ?, 'Demo Library', NULL, '同步失败：测试通知', ?, ?)",
        (GIT_LIBRARY_ID, now - 100, now - 90),
    )
    conn.execute(
        "INSERT INTO notification (kind, library_id, library_name, ref_id,"
        " summary, created_at, read_at)"
        " VALUES ('sync_conflict', ?, 'Demo Library', NULL, '同步冲突：测试通知', ?, NULL)",
        (GIT_LIBRARY_ID, now - 50),
    )


if __name__ == "__main__":
    seed(Path(sys.argv[1]))
    print("seeded:", len(_PENDING_THUMBNAILS), "icons")
