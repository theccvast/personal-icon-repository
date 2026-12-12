"""J-001~J-008：Search Context / Normalizer / FTS 索引维护 / Local Search。"""

import hashlib
import io

import pytest
from PIL import Image

from icon_library import candidates, db, schema, source
from icon_library.ids import UPLOAD_SOURCE_ID
from icon_library.publish import publish_create, publish_permanent_delete, publish_rename
from icon_library.search import (
    derive_domain,
    from_advanced,
    from_browser,
    normalize_simple,
    search_local,
)
from icon_library.trash import trash_icon


def _png() -> bytes:
    buf = io.BytesIO()
    Image.new("RGBA", (8, 8), (0, 255, 0, 255)).save(buf, "PNG")
    return buf.getvalue()


@pytest.fixture
def initialized(upload_source_paths):
    return upload_source_paths


def _create(initialized, tmp_path, filename, source_url=None, source_id=UPLOAD_SOURCE_ID):
    src = tmp_path / "staged.png"
    src.write_bytes(_png())
    icon_id = "I_" + hashlib.sha1(filename.encode()).hexdigest()[:8]
    publish_create(
        initialized,
        icon_id=icon_id,
        source_id=source_id,
        filename=filename,
        content_hash="a" * 64,
        source_url=source_url,
        staged_source=src,
    )
    return icon_id


def test_derive_domain_preserves_full_host():
    full, base = derive_domain("https://docs.github.com/icon.png")
    assert full == "docs.github.com"
    assert base == "github.com"


def test_normalize_simple_url():
    ctx = normalize_simple("https://www.github.com")
    assert ctx.name == "github"
    assert ctx.domain == "github.com"
    assert ctx.full_host == "www.github.com"
    assert "github" in ctx.keywords


def test_normalize_simple_no_semantic_expansion():
    ctx = normalize_simple("developer tools")
    assert "developer" in ctx.keywords
    assert "coding" not in ctx.keywords
    assert "repository" not in ctx.keywords


def test_from_advanced_ignores_empty():
    ctx = from_advanced(name="github", keywords=["git"], description="")
    assert ctx.name == "github"
    assert ctx.keywords == ["git"]
    assert ctx.description is None
    assert ctx.input_origin == "advanced_search"


def test_from_browser_structured():
    ctx = from_browser(
        url="https://github.com",
        domain="github.com",
        title="GitHub",
        description="d",
        icon_hints=[{
            "url": "https://github.com/favicon.ico",
            "rel": "icon",
            "type": "image/x-icon",
            "sizes": "32x32",
        }],
    )
    assert ctx.input_origin == "browser_extension"
    assert ctx.title == "GitHub"
    assert ctx.icon_hints[0] == {
        "url": "https://github.com/favicon.ico",
        "rel": "icon",
        "type": "image/x-icon",
        "sizes": "32x32",
    }


def test_publish_maintains_fts(initialized, tmp_path):
    icon_id = _create(initialized, tmp_path, "a.png", source_url="https://github.com/a.png")
    conn = db.connect(initialized)
    try:
        row = conn.execute(
            "SELECT * FROM icon_fts WHERE icon_id = ?", (icon_id,)
        ).fetchone()
    finally:
        conn.close()
    assert row is not None
    assert row["filename"] == "a.png"
    assert row["domain"] == "github.com"


def test_rename_updates_fts(initialized, tmp_path):
    icon_id = _create(initialized, tmp_path, "a.png", source_url="https://github.com/a.png")
    publish_rename(initialized, icon_id=icon_id, new_filename="b.png")
    conn = db.connect(initialized)
    try:
        row = conn.execute(
            "SELECT filename FROM icon_fts WHERE icon_id = ?", (icon_id,)
        ).fetchone()
    finally:
        conn.close()
    assert row["filename"] == "b.png"


def test_permanent_delete_removes_fts(initialized, tmp_path):
    icon_id = _create(initialized, tmp_path, "a.png")
    trash_icon(initialized, icon_id)
    publish_permanent_delete(initialized, icon_id=icon_id)
    conn = db.connect(initialized)
    try:
        row = conn.execute(
            "SELECT * FROM icon_fts WHERE icon_id = ?", (icon_id,)
        ).fetchone()
    finally:
        conn.close()
    assert row is None


def test_search_exact_filename_first(initialized, tmp_path):
    _create(initialized, tmp_path, "github.png")
    _create(initialized, tmp_path, "gitlab.png")
    items = search_local(initialized, from_advanced(name="github"))
    assert items
    assert items[0]["filename"] == "github.png"
    assert items[0]["matched_by"] == "filename_exact"


def test_search_domain_exact(initialized, tmp_path):
    _create(initialized, tmp_path, "icon-a.png", source_url="https://github.com/a.png")
    _create(initialized, tmp_path, "icon-b.png", source_url="https://gitlab.com/b.png")
    items = search_local(initialized, from_advanced(domain="github.com"))
    assert items
    assert all(item["filename"] == "icon-a.png" for item in items)


def test_search_partial(initialized, tmp_path):
    _create(initialized, tmp_path, "github-logo.png")
    items = search_local(initialized, from_advanced(name="github"))
    assert items
    assert items[0]["filename"] == "github-logo.png"
    assert items[0]["matched_by"] in ("filename_partial", "fts")


def test_search_unrelated_filtered(initialized, tmp_path):
    _create(initialized, tmp_path, "google.png")
    items = search_local(initialized, from_advanced(name="github"))
    assert all(item["filename"] != "google.png" for item in items)


def test_search_api(initialized, tmp_path, client):
    _create(initialized, tmp_path, "github.png")
    resp = client.post("/api/search", json={"origin": "simple", "input": "github"})
    assert resp.status_code == 200
    body = resp.get_json()
    assert body["group_id"].startswith("grp_")
    assert body["total"] == 1
    items = body["items"]
    assert items and items[0]["display_name"] == "github.png"
    assert items[0]["origin"] == "local"
    group_obj = candidates.get_store().get_group(body["group_id"])
    assert group_obj.candidates[0].source_id == UPLOAD_SOURCE_ID


def test_search_local_preserves_source_id_for_each_source(initialized, tmp_path):
    iconify_source = source.create_source(
        initialized,
        name="Iconify Source",
        source_type="api",
        provider_type="iconify",
    )
    grida_source = source.create_source(
        initialized,
        name="Grida Source",
        source_type="api",
        provider_type="grida",
    )

    iconify_icon_id = _create(
        initialized, tmp_path, "github-iconify.png",
        source_id=iconify_source["source_id"],
    )
    grida_icon_id = _create(
        initialized, tmp_path, "github-grida.png",
        source_id=grida_source["source_id"],
    )

    items = search_local(initialized, from_advanced(name="github"))
    by_icon_id = {item["icon_id"]: item for item in items}

    assert by_icon_id[iconify_icon_id]["source_id"] == iconify_source["source_id"]
    assert by_icon_id[grida_icon_id]["source_id"] == grida_source["source_id"]
