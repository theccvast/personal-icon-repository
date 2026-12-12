"""P-001~P-005：Candidate Materialization / Temporary Original / 自动补位 / Save 复用。"""

import hashlib
import io
import os
import tempfile
from pathlib import Path

import pytest
from PIL import Image

from icon_library import candidates, db, github_provider, materialize, remote_json, schema, source
from icon_library.ids import UPLOAD_SOURCE_ID, generate_icon_id
from icon_library.publish import publish_create
from icon_library.remote_fetch import FetchContext, TemporaryRemoteAsset
from icon_library.providers import get_provider, register_provider
from icon_library.search import from_advanced, from_browser, search_local


def _png() -> bytes:
    buf = io.BytesIO()
    Image.new("RGBA", (8, 8), (0, 255, 0, 255)).save(buf, "PNG")
    return buf.getvalue()


def _tmp_png() -> str:
    fd, name = tempfile.mkstemp(suffix=".png")
    with os.fdopen(fd, "wb") as writer:
        writer.write(_png())
    return name


def _asset(url: str) -> TemporaryRemoteAsset:
    path = _tmp_png()
    size = os.path.getsize(path)
    return TemporaryRemoteAsset(Path(path), url, {}, size)


@pytest.fixture
def initialized(app_paths):
    schema.initialize(app_paths)
    return app_paths


@pytest.fixture
def api_source(initialized):
    return source.create_source(
        initialized, name="Materialize API Source",
        source_type="api", provider_type="iconify",
    )


def _candidate(cid, name, locator, origin="remote", *, source_id=None, provider_type=None):
    return candidates.Candidate(
        candidate_id=cid,
        origin=origin,
        display_name=name,
        fetch_locator=locator,
        source_id=source_id,
        provider_type=provider_type,
    )


class _MaterializeGuardProvider:
    provider_type = "materialize_guard"
    immutable_config_keys = frozenset()

    def validate_config(self, config):
        return dict(config)

    def identity_locator(self, config):
        return {"repository_url": config["repository_url"]}




def test_materialize_remote(initialized, api_source, monkeypatch):
    store = candidates.CandidateGroupStore()
    group_id = store.create_group()
    cand = _candidate("cand_1", "github.png", {"url": "https://api.iconify.design/mdi/github.png"}, source_id=api_source["source_id"], provider_type="iconify")
    store.add_candidate(group_id, cand)
    monkeypatch.setattr(materialize, "fetch_remote_asset", lambda url, **kw: _asset(url))
    projection = materialize.materialize_candidate(initialized, cand, group_id, store)
    assert projection["candidate_id"] == "cand_1"
    assert projection["display_name"] == "github.png"
    assert projection["source_name"] == api_source["name"]
    assert projection["format"] == "png"
    assert projection["file_size"] > 0
    assert not {
        "source_id", "icon_id", "fetch_locator", "provider_type", "metadata"
    }.intersection(projection)
    materialized = store.get_materialized(group_id, cand.candidate_id)
    assert materialized.temp_original is not None
    assert materialized.final_url == "https://api.iconify.design/mdi/github.png"


def test_removed_source_blocks_remote_fetch_and_cached_candidate(initialized, monkeypatch):
    register_provider(_MaterializeGuardProvider())
    item = source.create_source(
        initialized,
        name="Fetch Guard",
        source_type="git",
        provider_type="materialize_guard",
        config={"repository_url": "https://github.com/owner/repo"},
    )
    source.remove_provider_configuration(initialized, item["source_id"])

    store = candidates.CandidateGroupStore()
    group_id = store.create_group()
    cand = _candidate(
        "cand_removed",
        "icon.png",
        {"url": "https://example.com/icon.png"},
        source_id=item["source_id"],
        provider_type="materialize_guard",
    )
    store.add_candidate(group_id, cand)
    fetch_calls = []
    monkeypatch.setattr(
        materialize,
        "fetch_remote_asset",
        lambda url, **kw: fetch_calls.append(url),
    )

    with pytest.raises(materialize.MaterializationError) as exc:
        materialize.materialize_candidate(initialized, cand, group_id, store)
    assert exc.value.code == "source_configuration_removed"
    assert fetch_calls == []

    # 已物化缓存也不能绕过配置移除状态继续返回该远端候选。
    store.set_materialized(
        group_id,
        cand.candidate_id,
        candidates.MaterializedAsset(
            temp_original="/tmp/original.png",
            thumbnail="/tmp/thumbnail.webp",
            format="png",
        ),
    )
    projections, position = materialize.materialize_range_until(
        initialized, group_id, [cand], store, target=1, start=0
    )
    assert projections == []
    assert position == 1
    assert fetch_calls == []


def test_download_url_github():
    locator = {"owner": "a", "repo": "b", "ref": "main", "path": "icons/x.svg"}
    assert materialize._download_url(locator) == "https://raw.githubusercontent.com/a/b/main/icons/x.svg"


def test_materialize_local(upload_source_paths, monkeypatch):
    store = candidates.CandidateGroupStore()
    group_id = store.create_group()
    cand = candidates.Candidate(
        candidate_id="cand_l",
        origin="local",
        display_name="a.png",
        icon_id="I_aaaaaaaa",
        source_id=UPLOAD_SOURCE_ID,
    )
    store.add_candidate(group_id, cand)
    projection = materialize.materialize_candidate(upload_source_paths, cand, group_id, store)
    assert projection["origin"] == "local"
    assert projection["display_name"] == "a.png"
    assert projection["source_name"] == "Upload"
    assert projection["format"] == "png"
    assert projection["file_size"] is None
    assert "source_id" not in projection
    assert "icon_id" not in projection



def test_local_candidate_source_name_is_live_registry_data(
    initialized, api_source, tmp_path, monkeypatch
):
    filename = "github-local.png"
    staged = tmp_path / filename
    content = _png()
    staged.write_bytes(content)
    icon_id = "I_12345678"
    publish_create(
        initialized,
        icon_id=icon_id,
        source_id=api_source["source_id"],
        filename=filename,
        content_hash=hashlib.sha256(content).hexdigest(),
        staged_source=staged,
    )

    context = from_advanced(name="github")
    local_items = search_local(initialized, context)
    assert len(local_items) == 1
    assert local_items[0]["icon_id"] == icon_id
    assert local_items[0]["source_id"] == api_source["source_id"]

    store = candidates.CandidateGroupStore()
    built = candidates.build_candidate_group(
        context, {"raw_results": [], "items": local_items}, store=store
    )
    group_id = built["group_id"]
    group = store.get_group(group_id)
    candidate = group.candidates[0]
    assert candidate.icon_id == icon_id
    assert candidate.source_id == api_source["source_id"]
    assert not hasattr(candidate, "source_name")

    initial_projection = materialize.materialize_candidate(
        initialized, candidate, group_id, store
    )
    assert initial_projection["source_name"] == "Materialize API Source"
    assert "source_id" not in initial_projection
    assert "icon_id" not in initial_projection

    source.update_source(
        initialized, api_source["source_id"], name="Renamed Local Source"
    )
    cached_projection, position = materialize.materialize_range_until(
        initialized, group_id, group.candidates, store, target=1, start=0
    )
    assert position == 1
    assert cached_projection[0]["source_name"] == "Renamed Local Source"

    # Removing Provider Configuration retains the Source Identity and its display name.
    source.remove_provider_configuration(initialized, api_source["source_id"])
    cached_after_removal, _ = materialize.materialize_range_until(
        initialized, group_id, group.candidates, store, target=1, start=0
    )
    assert cached_after_removal[0]["source_name"] == "Renamed Local Source"
    items_after_removal = search_local(initialized, context)
    assert len(items_after_removal) == 1
    assert items_after_removal[0]["source_id"] == api_source["source_id"]

    second_store = candidates.CandidateGroupStore()
    second_group = candidates.build_candidate_group(
        context,
        {"raw_results": [], "items": items_after_removal},
        store=second_store,
    )
    second_candidate = second_store.get_group(second_group["group_id"]).candidates[0]
    projection_after_removal = materialize.materialize_candidate(
        initialized, second_candidate, second_group["group_id"], second_store
    )
    assert projection_after_removal["source_name"] == "Renamed Local Source"

    formal = materialize.formal_path(
        initialized, {"icon_id": icon_id, "filename": filename}
    )
    original_bytes = formal.read_bytes()
    conn = db.connect(initialized)
    try:
        before_icon = conn.execute(
            "SELECT source_id, content_hash FROM icon WHERE icon_id = ?",
            (icon_id,),
        ).fetchone()
        before_source_count = conn.execute("SELECT count(*) FROM source").fetchone()[0]
    finally:
        conn.close()

    def unexpected_publish(*args, **kwargs):
        pytest.fail("Local Candidate must reuse the existing Local Icon without Publish")

    monkeypatch.setattr(materialize, "publish_create", unexpected_publish)
    monkeypatch.setattr(materialize, "publish_overwrite", unexpected_publish)
    saved = materialize.save_candidate(
        initialized, second_group["group_id"], second_candidate.candidate_id,
        store=second_store,
    )
    assert saved["icon_id"] == icon_id
    assert saved["origin"] == "local"
    assert formal.read_bytes() == original_bytes

    conn = db.connect(initialized)
    try:
        after_icon = conn.execute(
            "SELECT source_id, content_hash FROM icon WHERE icon_id = ?",
            (icon_id,),
        ).fetchone()
        after_source_count = conn.execute("SELECT count(*) FROM source").fetchone()[0]
    finally:
        conn.close()
    assert tuple(after_icon) == tuple(before_icon)
    assert after_source_count == before_source_count
    store.close_group(group_id)


def test_remote_candidate_source_name_is_live_registry_data(
    initialized, api_source, monkeypatch
):
    store = candidates.CandidateGroupStore()
    group_id = store.create_group()
    candidate = candidates.Candidate(
        candidate_id="cand_remote_source_name",
        origin="remote",
        display_name="github",
        provider_type="iconify",
        source_id=api_source["source_id"],
        fetch_locator={"url": "https://api.iconify.design/mdi/github.svg"},
        metadata={"source_url": "https://misleading.example/not-the-source.svg"},
    )
    store.add_candidate(group_id, candidate)
    monkeypatch.setattr(
        materialize, "fetch_remote_asset", lambda url, **kw: _asset(url)
    )

    projection = materialize.materialize_candidate(
        initialized, candidate, group_id, store
    )
    assert projection["source_name"] == "Materialize API Source"
    assert projection["display_name"] == "github.png"
    assert set(projection) == {
        "candidate_id", "thumbnail", "display_name", "source_name", "origin",
        "format", "width", "height", "file_size",
    }

    source.update_source(
        initialized, api_source["source_id"], name="Renamed Remote Source"
    )
    cached, position = materialize.materialize_range_until(
        initialized, group_id, [candidate], store, target=1, start=0
    )
    assert position == 1
    assert cached[0]["source_name"] == "Renamed Remote Source"
    assert cached[0]["display_name"] == projection["display_name"]


def test_materialize_range_backfill(initialized, api_source, monkeypatch):
    store = candidates.CandidateGroupStore()
    group_id = store.create_group()
    c1 = _candidate("cand_1", "fail.png", {"url": "https://x/fail.png"}, source_id=api_source["source_id"], provider_type="iconify")
    c2 = _candidate("cand_2", "ok.png", {"url": "https://x/ok.png"}, source_id=api_source["source_id"], provider_type="iconify")
    store.add_candidate(group_id, c1)
    store.add_candidate(group_id, c2)

    def fake(url, **kw):
        if "fail" in url:
            raise RuntimeError("boom")
        return _asset(url)

    monkeypatch.setattr(materialize, "fetch_remote_asset", fake)
    results = materialize.materialize_range(initialized, group_id, [c1, c2], store, target=10)
    assert [r["display_name"] for r in results] == ["ok.png"]


def test_save_uses_temp_original_no_second_get(initialized, api_source, monkeypatch):
    store = candidates.CandidateGroupStore()
    group_id = store.create_group()
    cand = _candidate("cand_1", "github.png", {"url": "https://x/github.png"}, source_id=api_source["source_id"], provider_type="iconify")
    store.add_candidate(group_id, cand)
    calls = []

    def fake(url, **kw):
        calls.append(url)
        return _asset(url)

    monkeypatch.setattr(materialize, "fetch_remote_asset", fake)
    materialize.materialize_range(initialized, group_id, [cand], store, target=1)
    assert len(calls) == 1
    saved = materialize.save_candidate(initialized, group_id, cand.candidate_id, store=store)
    assert saved["icon_id"].startswith("I_")
    assert len(calls) == 1  # Save 不触发第二次 GET
    assert store.get_group(group_id) is None  # O-006：保存后关闭组
    conn = db.connect(initialized)
    try:
        row = conn.execute(
            "SELECT source_url FROM icon WHERE icon_id = ?", (saved["icon_id"],)
        ).fetchone()
    finally:
        conn.close()
    assert row["source_url"] == "https://x/github.png"



def test_save_not_materialized_raises(initialized):
    store = candidates.CandidateGroupStore()
    group_id = store.create_group()
    cand = _candidate("cand_9", "x.png", {"url": "https://x/x.png"})
    store.add_candidate(group_id, cand)
    with pytest.raises(materialize.SaveError) as exc:
        materialize.save_candidate(initialized, group_id, cand.candidate_id, store=store)
    assert exc.value.code == "candidate_not_materialized"


def test_materialize_failure_no_notification(initialized, api_source, monkeypatch):
    store = candidates.CandidateGroupStore()
    group_id = store.create_group()
    cand = _candidate("cand_1", "fail.png", {"url": "https://x/fail.png"}, source_id=api_source["source_id"], provider_type="iconify")
    store.add_candidate(group_id, cand)
    monkeypatch.setattr(materialize, "fetch_remote_asset", lambda url, **kw: (_ for _ in ()).throw(RuntimeError("boom")))
    materialize.materialize_range(initialized, group_id, [cand], store, target=1)
    conn = db.connect(initialized)
    try:
        notification_count = conn.execute("SELECT count(*) FROM notification").fetchone()[0]
        pending_count = conn.execute("SELECT count(*) FROM pending_issue").fetchone()[0]
    finally:
        conn.close()
    assert notification_count == 0
    assert pending_count == 0


def test_save_records_final_url_after_redirect(initialized, api_source, fake_remote, monkeypatch):
    import icon_library.remote_fetch as remote_fetch

    monkeypatch.setattr(
        remote_fetch,
        "_validate_remote_host",
        lambda hostname, *, context, page_url=None: {"127.0.0.1"},
    )
    store = candidates.CandidateGroupStore()
    group_id = store.create_group()
    final = fake_remote.url("/final.png")
    fake_remote.route("/start.png", status=302, headers={"Location": final}, body=b"")
    fake_remote.route("/final.png", status=200, body=_png())
    cand = _candidate("cand_1", "github.png", {"url": fake_remote.url("/start.png")}, source_id=api_source["source_id"], provider_type="iconify")
    store.add_candidate(group_id, cand)
    materialize.materialize_range(initialized, group_id, [cand], store, target=1)
    saved = materialize.save_candidate(initialized, group_id, cand.candidate_id, store=store)
    conn = db.connect(initialized)
    try:
        row = conn.execute(
            "SELECT source_url FROM icon WHERE icon_id = ?", (saved["icon_id"],)
        ).fetchone()
    finally:
        conn.close()
    assert row["source_url"] == final


def test_save_candidate_expired_group(initialized, api_source, monkeypatch):
    import time as _time

    store = candidates.CandidateGroupStore()
    group_id = store.create_group()
    cand = _candidate("cand_1", "github.png", {"url": "https://x/github.png"}, source_id=api_source["source_id"], provider_type="iconify")
    store.add_candidate(group_id, cand)
    monkeypatch.setattr(materialize, "fetch_remote_asset", lambda url, **kw: _asset(url))
    materialize.materialize_range(initialized, group_id, [cand], store, target=1)
    future_seconds = _time.time() + store.ttl + 60
    monkeypatch.setattr("icon_library.materialize.time.time", lambda: future_seconds)
    with pytest.raises(materialize.SaveError) as exc:
        materialize.save_candidate(initialized, group_id, cand.candidate_id, store=store)
    assert exc.value.code == "group_expired"
    conn = db.connect(initialized)
    try:
        count = conn.execute("SELECT count(*) FROM icon").fetchone()[0]
    finally:
        conn.close()
    assert count == 0


def test_save_source_url_none_without_final_url(initialized, api_source, tmp_path):
    store = candidates.CandidateGroupStore()
    group_id = store.create_group()
    cand = _candidate("cand_1", "github.png", {"url": "https://x/github.png"}, source_id=api_source["source_id"], provider_type="iconify")
    store.add_candidate(group_id, cand)
    temp = tmp_path / "cand.png"
    temp.write_bytes(_png())
    store.set_materialized(
        group_id,
        cand.candidate_id,
        candidates.MaterializedAsset(
            temp_original=str(temp), content_hash="a" * 64, format="png"
        ),
    )
    store.add_temp_path(group_id, str(temp))
    saved = materialize.save_candidate(initialized, group_id, cand.candidate_id, store=store)
    conn = db.connect(initialized)
    try:
        row = conn.execute(
            "SELECT source_url FROM icon WHERE icon_id = ?", (saved["icon_id"],)
        ).fetchone()
    finally:
        conn.close()
    assert row["source_url"] is None


def test_projection_thumbnail_urls(initialized, api_source, monkeypatch):
    store = candidates.CandidateGroupStore()
    group_id = store.create_group()
    remote = _candidate("cand_1", "github.png", {"url": "https://x/github.png"}, source_id=api_source["source_id"], provider_type="iconify")
    store.add_candidate(group_id, remote)
    monkeypatch.setattr(materialize, "fetch_remote_asset", lambda url, **kw: _asset(url))
    proj = materialize.materialize_candidate(initialized, remote, group_id, store)
    assert proj["thumbnail"] == f"/api/candidates/{group_id}/cand_1/thumbnail"

    local = candidates.Candidate(
        candidate_id="cand_l",
        origin="local",
        display_name="a.png",
        icon_id="I_aaaaaaaa",
        source_id=api_source["source_id"],
    )
    store.add_candidate(group_id, local)
    proj_local = materialize.materialize_candidate(initialized, local, group_id, store)
    assert proj_local["thumbnail"] == "/api/icons/I_aaaaaaaa/thumbnail"
    assert proj_local["source_name"] == api_source["name"]


def test_materialize_remote_no_extension_display_name(initialized, api_source, monkeypatch):
    """Iconify/Grida/Open Icon 形态：display_name 无扩展名也可物化（P-001）。"""
    store = candidates.CandidateGroupStore()
    group_id = store.create_group()
    cand = candidates.Candidate(
        candidate_id="cand_1", origin="remote", display_name="github",
        source_id=api_source["source_id"], provider_type="iconify",
        fetch_locator={"url": "https://api.iconify.design/mdi/github.svg"},
    )
    store.add_candidate(group_id, cand)
    monkeypatch.setattr(materialize, "fetch_remote_asset", lambda url, **kw: _asset(url))
    results = materialize.materialize_range(initialized, group_id, [cand], store, target=10)
    assert len(results) == 1
    assert results[0]["display_name"] == "github.png"
    assert results[0]["source_name"] == api_source["name"]
    assert results[0]["format"] == "png"
    assert store.get_materialized(group_id, "cand_1") is not None


def test_save_candidate_derives_filename_from_actual_format(initialized, api_source, monkeypatch):
    """保存时 display_name 无扩展名，从实际格式派生合法最终文件名（P-005）。"""
    store = candidates.CandidateGroupStore()
    group_id = store.create_group()
    cand = candidates.Candidate(
        candidate_id="cand_1", origin="remote", display_name="github",
        source_id=api_source["source_id"], provider_type="iconify",
        fetch_locator={"url": "https://api.iconify.design/mdi/github.svg"},
    )
    store.add_candidate(group_id, cand)
    monkeypatch.setattr(materialize, "fetch_remote_asset", lambda url, **kw: _asset(url))
    projections = materialize.materialize_range(
        initialized, group_id, [cand], store, target=1
    )
    assert projections[0]["display_name"] == "github.png"
    saved = materialize.save_candidate(initialized, group_id, cand.candidate_id, store=store)
    conn = db.connect(initialized)
    try:
        row = conn.execute(
            "SELECT filename FROM icon WHERE icon_id = ?", (saved["icon_id"],)
        ).fetchone()
    finally:
        conn.close()
    assert row["filename"] == "github.png"
    assert row["filename"] == projections[0]["display_name"]


def test_materialize_rejects_unsafe_svg_without_extension(initialized, api_source, monkeypatch, tmp_path):
    """无扩展名候选的 SVG 安全检查仍然生效（P-001 + C-007）。"""
    store = candidates.CandidateGroupStore()
    group_id = store.create_group()
    cand = candidates.Candidate(
        candidate_id="cand_1", origin="remote", display_name="github",
        source_id=api_source["source_id"], provider_type="iconify",
        fetch_locator={"url": "https://x/github.svg"},
    )
    store.add_candidate(group_id, cand)
    unsafe = b'<svg xmlns="http://www.w3.org/2000/svg"><script>alert(1)</script></svg>'

    def fake(url, **kw):
        path = tmp_path / "bad.svg"
        path.write_bytes(unsafe)
        return TemporaryRemoteAsset(path, url, {}, len(unsafe))

    monkeypatch.setattr(materialize, "fetch_remote_asset", fake)
    results = materialize.materialize_range(initialized, group_id, [cand], store, target=1)
    assert results == []


@pytest.mark.parametrize(
    "provider_type",
    ["github", "iconify", "grida", "open_icon", "url_icon_resolver"],
)
def test_remote_candidate_save_uses_source_identity_from_provider(
    initialized, monkeypatch, provider_type
):
    """D-005：五类 Provider 的 RawResult → Candidate → Save 全链路保留 Source ID。"""
    if provider_type == "github":
        source_type = "git"
        config = {
            "repository_url": "https://github.com/owner/repository",
            "branch": "main",
            "search_dirs": ["icons"],
        }
        context = from_advanced(name="github")
        monkeypatch.setattr(
            github_provider, "get_tree",
            lambda *_: [{"type": "blob", "path": "icons/github.png", "sha": "abc", "size": 10}],
        )
    elif provider_type == "url_icon_resolver":
        source_type = "resolver"
        config = {
            "endpoint_template": "https://resolver.example/favicon?url={url}",
            "input_mode": "url",
        }
        context = from_browser(url="https://github.com", domain="github.com", title="GitHub")
    else:
        source_type = "api"
        config = {}
        context = from_advanced(name="github")
        responses = {
            "iconify": {"icons": ["mdi:github"]},
            "grida": [{"vendor": "simple", "file": "github.svg", "name": "github"}],
            "open_icon": {"items": [{"name": "github"}]},
        }
        monkeypatch.setattr(remote_json, "get_json", lambda _url: responses[provider_type])

    source_item = source.create_source(
        initialized, name=f"D-005 {provider_type}", source_type=source_type,
        provider_type=provider_type, config=config,
    )
    raw_results = get_provider(provider_type).search(context, source_item)
    assert raw_results
    assert all(item.source_id == source_item["source_id"] for item in raw_results)

    store = candidates.CandidateGroupStore()
    group = candidates.build_candidate_group(
        context, {"raw_results": raw_results, "items": []}, store=store
    )
    candidate = store.get_group(group["group_id"]).candidates[0]
    assert candidate.source_id == source_item["source_id"]

    def fake_fetch(_url, **_kwargs):
        path = Path(_tmp_png())
        return TemporaryRemoteAsset(
            path, "https://cdn.example.com/final-icon.png", {}, path.stat().st_size
        )

    monkeypatch.setattr(materialize, "fetch_remote_asset", fake_fetch)
    materialize.materialize_candidate(initialized, candidate, group["group_id"], store)
    saved = materialize.save_candidate(
        initialized, group["group_id"], candidate.candidate_id,
        filename="provider-icon.png", store=store,
    )
    conn = db.connect(initialized)
    try:
        row = conn.execute(
            "SELECT source_id, source_url FROM icon WHERE icon_id = ?", (saved["icon_id"],)
        ).fetchone()
    finally:
        conn.close()
    assert row["source_id"] == source_item["source_id"]
    assert row["source_url"] == "https://cdn.example.com/final-icon.png"


def test_remote_overwrite_uses_new_candidate_source_identity(
    initialized, monkeypatch, tmp_path
):
    """D-005：覆盖保留 Icon ID，但来源必须切换为本次 Candidate 的来源。"""
    old_source = source.create_source(
        initialized, name="Old API Source", source_type="api", provider_type="iconify"
    )
    new_source = source.create_source(
        initialized, name="New API Source", source_type="api", provider_type="grida"
    )
    icon_id = generate_icon_id()
    original = tmp_path / "original.png"
    original.write_bytes(_png())
    publish_create(
        initialized, icon_id=icon_id, source_id=old_source["source_id"],
        filename="shared.png", content_hash="a" * 64,
        source_url="https://old.example/shared.png", staged_source=original,
    )
    monkeypatch.setattr(
        remote_json, "get_json",
        lambda _url: [{"vendor": "simple", "file": "replacement.svg", "name": "replacement"}],
    )
    context = from_advanced(name="replacement")
    raw_results = get_provider("grida").search(context, new_source)
    assert raw_results and raw_results[0].source_id == new_source["source_id"]
    store = candidates.CandidateGroupStore()
    group = candidates.build_candidate_group(
        context, {"raw_results": raw_results, "items": []}, store=store
    )
    candidate = store.get_group(group["group_id"]).candidates[0]

    def fake_fetch(_url, **_kwargs):
        path = Path(_tmp_png())
        return TemporaryRemoteAsset(
            path, "https://cdn.example.com/replacement-final.png", {}, path.stat().st_size
        )

    monkeypatch.setattr(materialize, "fetch_remote_asset", fake_fetch)
    materialize.materialize_candidate(initialized, candidate, group["group_id"], store)
    saved = materialize.save_candidate(
        initialized, group["group_id"], candidate.candidate_id,
        filename="shared.png", force_overwrite=True, store=store,
    )
    conn = db.connect(initialized)
    try:
        rows = conn.execute("SELECT icon_id, source_id, source_url FROM icon").fetchall()
    finally:
        conn.close()
    assert saved["icon_id"] == icon_id
    assert len(rows) == 1
    assert rows[0]["icon_id"] == icon_id
    assert rows[0]["source_id"] == new_source["source_id"]
    assert rows[0]["source_url"] == "https://cdn.example.com/replacement-final.png"


def test_local_candidate_save_keeps_original_source_identity(
    initialized, monkeypatch, tmp_path
):
    """D-005：Local Candidate 返回原 Icon，不触发第二次 Publish 或来源改写。"""
    original_source = source.create_source(
        initialized, name="Existing API Source", source_type="api", provider_type="iconify"
    )
    icon_id = generate_icon_id()
    staged = tmp_path / "existing.png"
    staged.write_bytes(_png())
    publish_create(
        initialized, icon_id=icon_id, source_id=original_source["source_id"],
        filename="github.png", content_hash="b" * 64,
        source_url="https://cdn.example.com/original.png", staged_source=staged,
    )
    context = from_advanced(name="github")
    local_items = search_local(initialized, context)
    assert local_items and local_items[0]["source_id"] == original_source["source_id"]
    store = candidates.CandidateGroupStore()
    group = candidates.build_candidate_group(
        context, {"raw_results": [], "items": local_items}, store=store
    )
    candidate = store.get_group(group["group_id"]).candidates[0]
    assert candidate.origin == "local"
    assert candidate.source_id == original_source["source_id"]
    monkeypatch.setattr(
        materialize, "publish_create",
        lambda *args, **kwargs: pytest.fail("Local Candidate 不得再次 Publish"),
    )
    monkeypatch.setattr(
        materialize, "publish_overwrite",
        lambda *args, **kwargs: pytest.fail("Local Candidate 不得再次 Publish"),
    )
    saved = materialize.save_candidate(
        initialized, group["group_id"], candidate.candidate_id, store=store
    )
    conn = db.connect(initialized)
    try:
        rows = conn.execute(
            "SELECT icon_id, source_id FROM icon WHERE icon_id = ?", (icon_id,)
        ).fetchall()
    finally:
        conn.close()
    assert saved["icon_id"] == icon_id
    assert len(rows) == 1
    assert rows[0]["source_id"] == original_source["source_id"]


def test_save_remote_candidate_without_source_identity_rejects_without_inference(
    initialized, tmp_path
):
    """D-005：不得从 fetch_locator / final_url 推断缺失的 Source ID。"""
    store = candidates.CandidateGroupStore()
    group_id = store.create_group()
    cand = _candidate(
        "cand_missing_source", "github.png",
        {"url": "https://api.iconify.design/mdi/github.png"},
        provider_type="iconify",
    )
    store.add_candidate(group_id, cand)
    temp = tmp_path / "candidate.png"
    temp.write_bytes(_png())
    store.set_materialized(
        group_id, cand.candidate_id,
        candidates.MaterializedAsset(
            temp_original=str(temp), content_hash="c" * 64,
            format="png", final_url="https://cdn.example.com/github.png",
        ),
    )
    store.add_temp_path(group_id, str(temp))
    with pytest.raises(materialize.SaveError) as exc:
        materialize.save_candidate(initialized, group_id, cand.candidate_id, store=store)
    assert exc.value.code == "source_identity_missing"
    conn = db.connect(initialized)
    try:
        count = conn.execute("SELECT count(*) FROM icon").fetchone()[0]
    finally:
        conn.close()
    assert count == 0



def test_fetch_context_by_provider_type(initialized, monkeypatch):
    """物化按候选来源选择 FetchContext（D-002）。"""
    captured = {}

    def fake(url, **kw):
        captured["context"] = kw.get("context")
        return _asset(url)

    monkeypatch.setattr(materialize, "fetch_remote_asset", fake)
    store = candidates.CandidateGroupStore()
    cases = (
        ("github", FetchContext.CONFIGURED_SOURCE, "git",
         {"repository_url": "https://github.com/materialize/test", "branch": "main", "search_dirs": ["icons"]}),
        ("url_icon_resolver", FetchContext.URL_RESOLVER_RESULT, "resolver",
         {"endpoint_template": "https://resolver.example/favicon?url={url}", "input_mode": "url"}),
        ("iconify", FetchContext.API_PROVIDER_ASSET, "api", {}),
    )
    for provider_type, expected, source_type, config in cases:
        source_item = source.create_source(
            initialized, name=f"Fetch Context {provider_type}",
            source_type=source_type, provider_type=provider_type, config=config,
        )
        group_id = store.create_group()
        cand = candidates.Candidate(
            candidate_id=f"cand_{provider_type}", origin="remote", display_name="a.png",
            provider_type=provider_type, source_id=source_item["source_id"],
            fetch_locator={"url": "https://x/a.png"},
        )
        store.add_candidate(group_id, cand)
        materialize.materialize_candidate(initialized, cand, group_id, store)
        assert captured["context"] == expected, provider_type

def test_browser_hint_fetch_context_is_explicit_and_passes_page_url(initialized, monkeypatch):
    captured = {}

    def fake(url, **kwargs):
        captured.update(kwargs)
        return _asset(url)

    source.ensure_builtin_sources(initialized)
    monkeypatch.setattr(materialize, "fetch_remote_asset", fake)
    store = candidates.CandidateGroupStore()
    group_id = store.create_group()
    page_url = "http://192.168.1.10/dashboard"
    candidate = candidates.Candidate(
        candidate_id="cand_browser_hint",
        origin="remote",
        display_name="favicon.ico",
        source_id=UPLOAD_SOURCE_ID,
        fetch_locator={"url": "http://192.168.1.10/favicon.ico"},
        fetch_context=FetchContext.BROWSER_AUTO_HINT.value,
        page_url=page_url,
    )
    store.add_candidate(group_id, candidate)
    projection = materialize.materialize_candidate(initialized, candidate, group_id, store)
    assert projection["source_name"] == "Upload"
    assert captured["context"] == FetchContext.BROWSER_AUTO_HINT
    assert captured["page_url"] == page_url

@pytest.mark.parametrize("cleanup", ["close", "expire"])
def test_browser_hint_temporary_assets_follow_group_lifecycle(
    initialized, monkeypatch, cleanup
):
    source.ensure_builtin_sources(initialized)
    monkeypatch.setattr(materialize, "fetch_remote_asset", lambda url, **kw: _asset(url))
    store = candidates.CandidateGroupStore()
    group_id = store.create_group()
    group = store.get_group(group_id)
    candidate = candidates.Candidate(
        candidate_id="cand_browser_hint_cleanup",
        origin="remote",
        display_name="favicon.ico",
        source_id=UPLOAD_SOURCE_ID,
        fetch_locator={"url": "https://example.com/favicon.ico"},
        fetch_context=FetchContext.BROWSER_AUTO_HINT.value,
        page_url="https://example.com/",
    )
    store.add_candidate(group_id, candidate)
    materialize.materialize_candidate(initialized, candidate, group_id, store)
    asset = store.get_materialized(group_id, candidate.candidate_id)
    original = Path(asset.temp_original)
    thumbnail = Path(asset.thumbnail)
    assert original.is_file()
    assert thumbnail.is_file()

    if cleanup == "close":
        store.close_group(group_id)
    else:
        assert store.sweep_expired(
            now_ms=group.created_at + group.ttl * 1000
        ) == 1

    assert not original.exists()
    assert not thumbnail.exists()
