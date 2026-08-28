"""Phase T：Homepage Adapter 业务核心（T-003~T-009）。"""

from pathlib import Path

import pytest
from ruamel.yaml import YAML

from icon_library.integrations.homepage import adapter
from icon_library.integrations.homepage import config as homepage_config
from icon_library.integrations.homepage import yaml_io


@pytest.fixture
def homepage_dir(tmp_path):
    directory = tmp_path / "homepage"
    directory.mkdir()
    return directory


@pytest.fixture
def bookmarks(homepage_dir):
    path = homepage_dir / "bookmarks.yaml"
    path.write_text(
        """# 顶层注释
- General:
    - Blog:
        abbr: PD
        icon: /images/hugo.png
        href: https://example.com/
        unknown_field: keep
    - 中文名:
        name: "带引号"
        href: 'https://example.com/中文?x=1'
        description: "这是描述 带:冒号 #井号"
- Services:
    - Github:
        abbr: GH
        icon: github.png
        href: https://github.com
""",
        encoding="utf-8",
    )
    return path


def _set_homepage_env(monkeypatch, homepage_dir):
    monkeypatch.setenv("ICON_REPOSITORY_HOMEPAGE_CONFIG_DIR", str(homepage_dir))


# ---- T-003 Round-trip 基线 ----


def test_roundtrip_preserves_unknown_fields_and_comments(monkeypatch, bookmarks, homepage_dir):
    _set_homepage_env(monkeypatch, homepage_dir)
    data = yaml_io.load_document(bookmarks)
    dumped = yaml_io.dump_document(data)
    # 未知字段、注释、键序、中文字符串、单引号均应保留
    assert "unknown_field: keep" in dumped
    assert "# 顶层注释" in dumped
    assert "这是描述" in dumped
    assert "href: 'https://example.com/中文?x=1'" in dumped
    # 再回读语义一致：仍为 3 个 group
    reloaded = YAML(typ="rt").load(dumped)
    assert len(reloaded) == 2


def test_roundtrip_description_omit_when_empty():
    # T-008：无内容则字段完全不出现，不写 description: ""
    data = yaml_io.load_text("- A:\n    - X:\n        href: https://x.example\n")
    fields = data[0]["A"][0]["X"]
    assert "description" not in fields
    dumped = yaml_io.dump_document(data)
    assert 'description: ""' not in dumped


# ---- T-004 Group Reader ----


def test_read_groups(monkeypatch, bookmarks, homepage_dir):
    _set_homepage_env(monkeypatch, homepage_dir)
    assert adapter.read_groups(homepage_dir.parent / "unused") == [
        "General",
        "Services",
    ]


def test_read_groups_missing_bookmarks_raises_not_ready(monkeypatch, homepage_dir):
    _set_homepage_env(monkeypatch, homepage_dir)
    with pytest.raises(adapter.IntegrationNotReady):
        adapter.read_groups(homepage_dir.parent)


# ---- T-005 Bookmark Match Preflight ----


def test_preflight_same_url_and_conflict(monkeypatch, bookmarks, homepage_dir):
    _set_homepage_env(monkeypatch, homepage_dir)
    data = yaml_io.load_document(bookmarks)
    # same URL → 提示（不 block），但同 group+name+href 会 block
    flags = adapter.bookmark_match_flags(
        data,
        url="https://github.com",
        group="Services",
        name="Github",
        href="https://github.com",
    )
    assert flags["same_url"] is True
    assert flags["exact_conflict"] is True


def test_preflight_same_base_domain_weak_hint(monkeypatch, bookmarks, homepage_dir):
    _set_homepage_env(monkeypatch, homepage_dir)
    data = yaml_io.load_document(bookmarks)
    flags = adapter.bookmark_match_flags(
        data,
        url="https://github.com/other",
        group="NewGroup",
        name="OtherRepo",
        href="https://github.com/owner/repo",
    )
    assert flags["same_base_domain"] is True
    assert flags["exact_conflict"] is False


# ---- T-006 Final Recheck ----


def test_final_recheck_uses_current_file(monkeypatch, bookmarks, homepage_dir):
    _set_homepage_env(monkeypatch, homepage_dir)
    # 当前文件已存在同 group+name+href → True
    assert adapter.final_recheck(
        homepage_dir.parent, group="Services", name="Github", href="https://github.com"
    ) is True


def test_final_recheck_no_conflict(monkeypatch, bookmarks, homepage_dir):
    _set_homepage_env(monkeypatch, homepage_dir)
    assert adapter.final_recheck(
        homepage_dir.parent, group="Media", name="New", href="https://media.example"
    ) is False


# ---- T-009 Icon Base URL ----


def test_effective_icon_base_url_default(monkeypatch, app_paths):
    monkeypatch.delenv("ICON_REPOSITORY_BASE_URL", raising=False)
    assert adapter.effective_icon_base_url(app_paths) == ""


def test_effective_icon_base_url_override(monkeypatch, app_paths):
    monkeypatch.setenv("ICON_REPOSITORY_BASE_URL", "https://pir.example")
    homepage_config.update_config(app_paths, {"homepage_icon_base_url": "https://cdn.example/"})
    assert adapter.effective_icon_base_url(app_paths) == "https://cdn.example"


# ---- build_bookmark：icon 拼接 + description 省略 ----


def test_build_bookmark_icon_and_description(monkeypatch, app_paths):
    monkeypatch.setenv("ICON_REPOSITORY_BASE_URL", "https://pir.example")
    fields = adapter.build_bookmark(
        app_paths, {"href": "https://x.example"}, icon_id="I_AAAA1111",
        description="说明",
    )
    assert fields["icon"] == "https://pir.example/I_AAAA1111"
    assert fields["href"] == "https://x.example"
    assert fields["description"] == "说明"


def test_build_bookmark_description_omitted_when_empty(monkeypatch, app_paths):
    monkeypatch.delenv("ICON_REPOSITORY_BASE_URL", raising=False)
    fields = adapter.build_bookmark(app_paths, {"href": "https://x.example"}, icon_id="I_AAAA1111")
    assert "description" not in fields
