"""P-001~P-005：Candidate Materialization / Temporary Original / 自动补位 / Save 复用。"""

import io
import os
import tempfile
from pathlib import Path

import pytest
from PIL import Image

from icon_library import candidates, db, materialize, schema, source
from icon_library.remote_fetch import FetchContext, TemporaryRemoteAsset
from icon_library.providers import register_provider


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




def test_materialize_remote(initialized, monkeypatch):
    store = candidates.CandidateGroupStore()
    group_id = store.create_group()
    cand = _candidate("cand_1", "github.png", {"url": "https://api.iconify.design/mdi/github.png"})
    store.add_candidate(group_id, cand)
    monkeypatch.setattr(materialize, "fetch_remote_asset", lambda url, **kw: _asset(url))
    projection = materialize.materialize_candidate(initialized, cand, group_id, store)
    assert projection["candidate_id"] == "cand_1"
    assert projection["format"] == "png"
    assert projection["file_size"] > 0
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


def test_materialize_local(initialized, monkeypatch):
    store = candidates.CandidateGroupStore()
    group_id = store.create_group()
    cand = candidates.Candidate(candidate_id="cand_l", origin="local", display_name="a.png", icon_id="I_aaaaaaaa")
    store.add_candidate(group_id, cand)
    projection = materialize.materialize_candidate(initialized, cand, group_id, store)
    assert projection["origin"] == "local"
    assert projection["format"] == "png"
    assert projection["file_size"] is None


def test_materialize_range_backfill(initialized, monkeypatch):
    store = candidates.CandidateGroupStore()
    group_id = store.create_group()
    c1 = _candidate("cand_1", "fail.png", {"url": "https://x/fail.png"})
    c2 = _candidate("cand_2", "ok.png", {"url": "https://x/ok.png"})
    store.add_candidate(group_id, c1)
    store.add_candidate(group_id, c2)

    def fake(url, **kw):
        if "fail" in url:
            raise RuntimeError("boom")
        return _asset(url)

    monkeypatch.setattr(materialize, "fetch_remote_asset", fake)
    results = materialize.materialize_range(initialized, group_id, [c1, c2], store, target=10)
    assert [r["display_name"] for r in results] == ["ok.png"]


def test_save_uses_temp_original_no_second_get(initialized, monkeypatch):
    store = candidates.CandidateGroupStore()
    group_id = store.create_group()
    cand = _candidate("cand_1", "github.png", {"url": "https://x/github.png"})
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


def test_materialize_failure_no_notification(initialized, monkeypatch):
    store = candidates.CandidateGroupStore()
    group_id = store.create_group()
    cand = _candidate("cand_1", "fail.png", {"url": "https://x/fail.png"})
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


def test_save_records_final_url_after_redirect(initialized, fake_remote, monkeypatch):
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
    cand = _candidate("cand_1", "github.png", {"url": fake_remote.url("/start.png")})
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


def test_save_candidate_expired_group(initialized, monkeypatch):
    import time as _time

    store = candidates.CandidateGroupStore()
    group_id = store.create_group()
    cand = _candidate("cand_1", "github.png", {"url": "https://x/github.png"})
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


def test_save_source_url_none_without_final_url(initialized, tmp_path):
    store = candidates.CandidateGroupStore()
    group_id = store.create_group()
    cand = _candidate("cand_1", "github.png", {"url": "https://x/github.png"})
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


def test_projection_thumbnail_urls(initialized, monkeypatch):
    store = candidates.CandidateGroupStore()
    group_id = store.create_group()
    remote = _candidate("cand_1", "github.png", {"url": "https://x/github.png"})
    store.add_candidate(group_id, remote)
    monkeypatch.setattr(materialize, "fetch_remote_asset", lambda url, **kw: _asset(url))
    proj = materialize.materialize_candidate(initialized, remote, group_id, store)
    assert proj["thumbnail"] == f"/api/candidates/{group_id}/cand_1/thumbnail"

    local = candidates.Candidate(
        candidate_id="cand_l", origin="local", display_name="a.png", icon_id="I_aaaaaaaa"
    )
    store.add_candidate(group_id, local)
    proj_local = materialize.materialize_candidate(initialized, local, group_id, store)
    assert proj_local["thumbnail"] == "/api/icons/I_aaaaaaaa/thumbnail"


def test_materialize_remote_no_extension_display_name(initialized, monkeypatch):
    """Iconify/Grida/Open Icon 形态：display_name 无扩展名也可物化（P-001）。"""
    store = candidates.CandidateGroupStore()
    group_id = store.create_group()
    cand = candidates.Candidate(
        candidate_id="cand_1", origin="remote", display_name="github",
        fetch_locator={"url": "https://api.iconify.design/mdi/github.svg"},
    )
    store.add_candidate(group_id, cand)
    monkeypatch.setattr(materialize, "fetch_remote_asset", lambda url, **kw: _asset(url))
    results = materialize.materialize_range(initialized, group_id, [cand], store, target=10)
    assert len(results) == 1
    assert results[0]["display_name"] == "github"
    assert results[0]["format"] == "png"
    assert store.get_materialized(group_id, "cand_1") is not None


def test_save_candidate_derives_filename_from_actual_format(initialized, monkeypatch):
    """保存时 display_name 无扩展名，从实际格式派生合法最终文件名（P-005）。"""
    store = candidates.CandidateGroupStore()
    group_id = store.create_group()
    cand = candidates.Candidate(
        candidate_id="cand_1", origin="remote", display_name="github",
        fetch_locator={"url": "https://api.iconify.design/mdi/github.svg"},
    )
    store.add_candidate(group_id, cand)
    monkeypatch.setattr(materialize, "fetch_remote_asset", lambda url, **kw: _asset(url))
    materialize.materialize_range(initialized, group_id, [cand], store, target=1)
    saved = materialize.save_candidate(initialized, group_id, cand.candidate_id, store=store)
    conn = db.connect(initialized)
    try:
        row = conn.execute(
            "SELECT filename FROM icon WHERE icon_id = ?", (saved["icon_id"],)
        ).fetchone()
    finally:
        conn.close()
    assert row["filename"] == "github.png"


def test_materialize_rejects_unsafe_svg_without_extension(initialized, monkeypatch, tmp_path):
    """无扩展名候选的 SVG 安全检查仍然生效（P-001 + C-007）。"""
    store = candidates.CandidateGroupStore()
    group_id = store.create_group()
    cand = candidates.Candidate(
        candidate_id="cand_1", origin="remote", display_name="github",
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


def test_fetch_context_by_provider_type(initialized, monkeypatch):
    """物化按候选来源选择 FetchContext（D-002）。"""
    captured = {}

    def fake(url, **kw):
        captured["context"] = kw.get("context")
        return _asset(url)

    monkeypatch.setattr(materialize, "fetch_remote_asset", fake)
    store = candidates.CandidateGroupStore()
    cases = (
        ("github", FetchContext.CONFIGURED_SOURCE),
        ("url_icon_resolver", FetchContext.URL_RESOLVER_RESULT),
        ("iconify", FetchContext.API_PROVIDER_ASSET),
    )
    for provider_type, expected in cases:
        group_id = store.create_group()
        cand = candidates.Candidate(
            candidate_id=f"cand_{provider_type}", origin="remote", display_name="a.png",
            provider_type=provider_type, fetch_locator={"url": "https://x/a.png"},
        )
        store.add_candidate(group_id, cand)
        materialize.materialize_candidate(initialized, cand, group_id, store)
        assert captured["context"] == expected, provider_type
