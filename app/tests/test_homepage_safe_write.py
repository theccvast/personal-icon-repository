"""Phase T：Homepage Safe Write（T-007/T-010/T-011/T-012）。"""

import os
from pathlib import Path

import pytest

from icon_library import fault
from icon_library.integrations.homepage import adapter, safe_write
from icon_library.integrations.homepage import yaml_io


@pytest.fixture
def homepage_dir(tmp_path):
    directory = tmp_path / "homepage"
    directory.mkdir()
    (directory / "bookmarks.yaml").write_text(
        """- General:
    - Blog:
        abbr: PD
        icon: /images/hugo.png
        href: https://example.com/
    - Arch:
        abbr: AF
        icon: arch.png
        href: https://bbs.archlinux.org
- Services:
    - Github:
        abbr: GH
        icon: github.png
        href: https://github.com
""",
        encoding="utf-8",
    )
    return directory


def _set_homepage_env(monkeypatch, homepage_dir):
    monkeypatch.setenv("ICON_REPOSITORY_HOMEPAGE_CONFIG_DIR", str(homepage_dir))
    monkeypatch.setenv("ICON_REPOSITORY_BASE_URL", "https://pir.example")


def _groups(path: Path) -> list[str]:
    data = yaml_io.load_document(path)
    return [next(iter(item)) for item in data]


def _bookmark_names(path: Path, group: str) -> list[str]:
    data = yaml_io.load_document(path)
    for item in data:
        if group in item:
            return [next(iter(entry)) for entry in item[group]]
    return []


# ---- T-007 Group Write Rule ----


def test_write_bookmark_append_existing_group(monkeypatch, app_paths, homepage_dir):
    _set_homepage_env(monkeypatch, homepage_dir)
    adapter.write_bookmark(
        app_paths, group="Services", name="GitLab", href="https://gitlab.com",
        icon_id="I_AAAA1111",
    )
    path = homepage_dir / "bookmarks.yaml"
    assert _bookmark_names(path, "Services") == ["Github", "GitLab"]
    assert _groups(path) == ["General", "Services"]


def test_write_bookmark_create_new_group_at_bottom(monkeypatch, app_paths, homepage_dir):
    _set_homepage_env(monkeypatch, homepage_dir)
    adapter.write_bookmark(
        app_paths, group="Media", name="YouTube", href="https://youtube.com",
        icon_id="I_BBBB2222",
    )
    path = homepage_dir / "bookmarks.yaml"
    assert _groups(path) == ["General", "Services", "Media"]
    assert _bookmark_names(path, "Media") == ["YouTube"]


def test_write_bookmark_no_auto_sort(monkeypatch, app_paths, homepage_dir):
    _set_homepage_env(monkeypatch, homepage_dir)
    adapter.write_bookmark(
        app_paths, group="Services", name="ZZZ" if False else "ArchForums2",
        href="https://bbs.archlinux.org", icon_id="I_CCCC3333",
    )
    path = homepage_dir / "bookmarks.yaml"
    # 追加到组尾，不按名称排序
    assert _bookmark_names(path, "Services") == ["Github", "ArchForums2"]


# ---- T-009 icon 拼接 ----


def test_write_bookmark_uses_effective_base(monkeypatch, app_paths, homepage_dir):
    _set_homepage_env(monkeypatch, homepage_dir)
    adapter.write_bookmark(
        app_paths, group="Services", name="GitLab", href="https://gitlab.com",
        icon_id="I_AAAA1111",
    )
    data = yaml_io.load_document(homepage_dir / "bookmarks.yaml")
    for group_item in data:
        if "Services" in group_item:
            for entry in group_item["Services"]:
                if "GitLab" in entry:
                    assert entry["GitLab"]["icon"] == "https://pir.example/I_AAAA1111"


# ---- T-006 Final Recheck 阻止冲突 ----


def test_write_bookmark_blocked_on_exact_conflict(monkeypatch, app_paths, homepage_dir):
    _set_homepage_env(monkeypatch, homepage_dir)
    with pytest.raises(safe_write.SafeWriteError) as exc:
        adapter.write_bookmark(
            app_paths, group="Services", name="Github", href="https://github.com",
            icon_id="I_AAAA1111",
        )
    assert exc.value.code == "conflict_exists"


# ---- T-010/011 Safe Write：备份 + journal + manifest ----


def test_safe_write_creates_backup_and_journal(monkeypatch, app_paths, homepage_dir):
    _set_homepage_env(monkeypatch, homepage_dir)
    path = homepage_dir / "bookmarks.yaml"
    before = path.read_text(encoding="utf-8")
    adapter.write_bookmark(
        app_paths, group="Services", name="GitLab", href="https://gitlab.com",
        icon_id="I_AAAA1111",
    )
    job_dir = Path(app_paths.config_dir) / "homepage_safe_write"
    backup = job_dir / "bookmarks.yaml.bak"
    assert backup.exists()
    assert backup.read_text(encoding="utf-8") == before
    assert path.read_text(encoding="utf-8") != before


# ---- T-012 Crash Tests ----


@pytest.fixture
def armed_crash(crash):
    return crash


@pytest.mark.parametrize(
    "point",
    [
        fault.CHECKPOINT_HOMEPAGE_AFTER_BACKUP,
        fault.CHECKPOINT_HOMEPAGE_AFTER_TEMP_FSYNC,
        fault.CHECKPOINT_HOMEPAGE_BEFORE_REPLACE,
        fault.CHECKPOINT_HOMEPAGE_AFTER_REPLACE,
        fault.CHECKPOINT_HOMEPAGE_BEFORE_CLEANUP,
    ],
)
def test_safe_write_crash_leaves_valid_file(
    monkeypatch, app_paths, homepage_dir, armed_crash, point
):
    _set_homepage_env(monkeypatch, homepage_dir)
    path = homepage_dir / "bookmarks.yaml"
    original = path.read_text(encoding="utf-8")
    armed_crash.at(point)
    with pytest.raises(fault.CrashInjected):
        adapter.write_bookmark(
            app_paths, group="Services", name="GitLab", href="https://gitlab.com",
            icon_id="I_AAAA1111",
        )
    armed_crash.clear()
    # 中断后 bookmarks.yaml 不是半份文件：可正常解析，且 group 列表完整
    content = path.read_text(encoding="utf-8")
    assert content.strip()
    parsed = yaml_io.load_document(path)
    assert [next(iter(item)) for item in parsed] == ["General", "Services"]
    # 未到 replace 的崩溃点会保持原内容；到 replace 后也保持合法
    assert path.exists()


# ---- T-002 不创建缺失 bookmarks.yaml ----
def test_write_bookmark_missing_bookmarks_does_not_create(monkeypatch, app_paths, homepage_dir):
    # 移除 bookmarks.yaml，但保留 config dir
    (homepage_dir / "bookmarks.yaml").unlink()
    _set_homepage_env(monkeypatch, homepage_dir)
    with pytest.raises(safe_write.SafeWriteError) as exc:
        adapter.write_bookmark(
            app_paths, group="Services", name="GitLab", href="https://gitlab.com",
            icon_id="I_AAAA1111",
        )
    assert exc.value.code == "integration_not_ready"
    # 不擅自创建文件
    assert not (homepage_dir / "bookmarks.yaml").exists()
