"""P-001~P-005：Candidate Materialization / Temporary Original / 自动补位 / Save 复用。"""

import io
import os
import tempfile
from pathlib import Path

import pytest
from PIL import Image

from icon_library import candidates, db, materialize, schema
from icon_library.remote_fetch import TemporaryRemoteAsset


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


def _candidate(cid, name, locator, origin="remote"):
    return candidates.Candidate(
        candidate_id=cid, origin=origin, display_name=name, fetch_locator=locator
    )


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
    assert store.get_materialized(group_id, cand.candidate_id).temp_original is not None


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
