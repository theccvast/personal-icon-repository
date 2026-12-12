"""F-003 Source Browse 管理页接线的静态 UI 契约测试。"""

import re
import shutil
import subprocess
from pathlib import Path

import pytest


APP_ROOT = Path(__file__).resolve().parents[1]
SOURCES_JS = APP_ROOT / "icon_library" / "static" / "js" / "sources.js"
SOURCES_HTML = APP_ROOT / "icon_library" / "templates" / "sources.html"
BASE_HTML = APP_ROOT / "icon_library" / "templates" / "base.html"
APP_CSS = APP_ROOT / "icon_library" / "static" / "css" / "app.css"
ICONS_JS = APP_ROOT / "icon_library" / "static" / "js" / "icons.js"


def test_browse_entry_is_rendered_only_for_explicitly_browsable_sources():
    script = SOURCES_JS.read_text(encoding="utf-8")

    assert '${s.browsable === true ?' in script
    assert 'alert("可浏览 "' not in script


def test_browse_cards_use_candidate_projection_without_internal_locator_fields():
    script = SOURCES_JS.read_text(encoding="utf-8")
    start = script.index("function renderBrowseCard")
    end = script.index("function refreshBrowseControls", start)
    renderer = script[start:end]

    assert "item.thumbnail" in renderer
    assert "item.display_name" in renderer
    assert "item.source_name" in renderer
    assert "item.candidate_id" in renderer
    assert "item.source_id" not in renderer
    assert "item.fetch_locator" not in renderer


def test_browse_reuses_shared_pagination_cancel_and_save_contracts():
    script = SOURCES_JS.read_text(encoding="utf-8")

    assert 'api("/api/search/next"' in script
    assert 'api("/api/search/cancel"' in script
    assert 'api("/api/candidate/save"' in script
    assert 'window.location.assign("/icons")' in script
    assert 'window.addEventListener("pagehide"' in script
    assert 'navigator.sendBeacon("/api/search/cancel", body)' in script

    payload_match = re.search(
        r"const payload = \{\s*"
        r"group_id: state\.groupId,\s*"
        r"candidate_id: candidateId,\s*"
        r"filename: filename,\s*"
        r"force_overwrite: false,\s*"
        r"\};",
        script,
    )
    assert payload_match is not None
    payload = payload_match.group(0)
    assert "source_id" not in payload
    assert "fetch_locator" not in payload
    assert "payload.force_overwrite = true" in script
    assert "preview.textContent = input.value.trim()" in script


def test_browse_ui_assets_are_cache_busted_and_styled():
    sources_html = SOURCES_HTML.read_text(encoding="utf-8")
    base_html = BASE_HTML.read_text(encoding="utf-8")
    css = APP_CSS.read_text(encoding="utf-8")
    icons_js = ICONS_JS.read_text(encoding="utf-8")

    assert "filename='js/sources.js') }}?v=3" in sources_html
    assert "filename='css/app.css') }}?v=4" in base_html
    assert ".browse-grid" in css
    assert ".browse-card" in css
    assert ".browse-filename-input" in css
    assert "item.source_name || item.library_name" in icons_js


def test_sources_js_has_valid_javascript_syntax():
    node = shutil.which("node")
    if node is None:
        pytest.skip("当前测试环境未安装 Node.js，跳过 JavaScript 语法检查")

    result = subprocess.run(
        [node, "--check", str(SOURCES_JS)],
        capture_output=True,
        text=True,
        check=False,
    )
    assert result.returncode == 0, result.stderr
