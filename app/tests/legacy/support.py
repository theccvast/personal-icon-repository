"""测试夹具（图片构造思路提取自旧 tests/support.py）。"""

import io

from PIL import Image


def png_bytes(size=(2, 3), color=(32, 96, 160, 255)):
    output = io.BytesIO()
    Image.new("RGBA", size, color).save(output, format="PNG")
    return output.getvalue()


def svg_bytes(width=32, height=32, color="#3366cc"):
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}"'
        f' height="{height}"><rect width="{width}" height="{height}"'
        f' fill="{color}"/></svg>'
    ).encode()


def gif_bytes():
    frames = [
        Image.new("RGBA", (64, 32), (255, 0, 0, 255)),
        Image.new("RGBA", (64, 32), (0, 255, 0, 255)),
    ]
    output = io.BytesIO()
    frames[0].save(
        output, format="GIF", save_all=True, append_images=frames[1:],
        duration=100, loop=0,
    )
    return output.getvalue()


def ico_bytes():
    output = io.BytesIO()
    Image.new("RGBA", (48, 48), (0, 0, 255, 255)).save(
        output, format="ICO", sizes=[(16, 16), (32, 32), (48, 48)]
    )
    return output.getvalue()


def write_upload_file(paths, filename, content):
    paths.upload_dir.mkdir(parents=True, exist_ok=True)
    target = paths.upload_dir / filename
    target.write_bytes(content)
    return target


# ---- 批次 5：Git fixture 与路径初始化 ----

def git(*args, cwd=None) -> str:
    """执行 git 命令并返回 stdout；失败断言。"""
    import subprocess

    result = subprocess.run(
        ["git", *args],
        cwd=cwd,
        capture_output=True,
        text=True,
        check=False,
    )
    assert result.returncode == 0, result.stderr
    return result.stdout.strip()


def commit_git(repo, message) -> str:
    git("-c", "user.email=test@test", "-c", "user.name=test",
        "commit", "-qm", message, cwd=repo)
    return git("rev-parse", "HEAD", cwd=repo)


def make_git_source(base_dir, name="src", files=None, allow_filter=True):
    """创建本地 git fixture 源仓库；返回仓库目录 Path。

    allow_filter=True 时开启 `uploadpack.allowFilter`，使 file:// 协议
    支持真实的 `blob:none` partial clone（PRD 8.5.2 依赖验证）。
    """
    repo = base_dir / name
    repo.mkdir(parents=True, exist_ok=True)
    git("init", "-q", "-b", "main", cwd=repo)
    if allow_filter:
        git("config", "uploadpack.allowFilter", "true", cwd=repo)
    write_git_files(repo, files or {})
    return repo


def write_git_files(repo, files: dict, message="update") -> str:
    """files: {相对路径: bytes}；写盘、add、commit，返回新 commit sha。"""
    for relative, content in files.items():
        target = repo / relative
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(content)
    git("add", "-A", cwd=repo)
    return commit_git(repo, message)


def remove_git_files(repo, paths, message="remove") -> str:
    for relative in paths:
        (repo / relative).unlink()
    git("add", "-A", cwd=repo)
    return commit_git(repo, message)


def git_url(repo) -> str:
    return "file://" + str(repo.resolve())


def make_paths(tmp_path):
    """初始化独立的 config/icons 目录与 Schema（引擎级测试用）。"""
    from icon_library import schema
    from icon_library.config import build_paths

    paths = build_paths(config_dir=tmp_path / "config", icons_dir=tmp_path / "icons")
    paths.ensure_dirs()
    schema.initialize(paths)
    return paths


def insert_git_library(
    paths,
    library_id="L_aaaaaaaa",
    *,
    source_url="https://example.com/repo",
    directory_name="lib",
    display_name=None,
    tracked_branch="main",
    revision="a" * 40,
    auto_sync_enabled=0,
):
    """直接插入一条 Git Library 行（引擎/管理器测试的既有库前提）。"""
    from icon_library.transactions import transaction

    with transaction(paths) as conn:
        conn.execute(
            "INSERT INTO library (library_id, original_name, display_name,"
            " source_type, source_url, directory_name, tracked_branch,"
            " last_remote_revision, last_sync_attempt_at, last_successful_sync_at,"
            " auto_sync_enabled, sync_status)"
            " VALUES (?, ?, ?, 'git', ?, ?, ?, ?, 0, 0, ?, 'ready')",
            (
                library_id,
                directory_name,
                display_name or directory_name,
                source_url,
                directory_name,
                tracked_branch,
                revision,
                auto_sync_enabled,
            ),
        )


def head_revision(repo) -> str:
    """返回仓库当前 HEAD 的 Commit SHA（不产生提交）。"""
    return git("rev-parse", "HEAD", cwd=repo)


def preallocate_library(
    paths, source_url, branch=None, *, auto_sync_enabled=1, sync_dirs=None,
) -> str:
    """预分配 Library 行（PRD 8.1.1），返回 Library ID（引擎/API 测试用）。"""
    from icon_library.libraries.registry import preallocate_library as _preallocate

    return _preallocate(
        paths, source_url, branch,
        auto_sync_enabled=auto_sync_enabled, sync_dirs=sync_dirs or [],
    )
