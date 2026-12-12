"""Q-001~Q-004：Search API / 分页补位 / Candidate Resolve。"""

import hashlib
import io
import time

import pytest
from PIL import Image

from icon_library import candidates, db, schema
from icon_library.ids import UPLOAD_SOURCE_ID
from icon_library.publish import publish_create


@pytest.fixture(autouse=True)
def _disable_builtin_remote_sources(app, app_paths):
    """Search API 测试只验证本地结果；禁用启动时创建的远端内置来源。"""
    conn = db.connect(app_paths)
    try:
        conn.execute(
            "UPDATE source SET enabled = 0 "
            "WHERE source_type IN ('api', 'resolver') AND builtin = 1 "
            "AND enabled IS NOT NULL"
        )
        conn.commit()
    finally:
        conn.close()


def _png() -> bytes:
    buf = io.BytesIO()
    Image.new("RGBA", (8, 8), (0, 255, 0, 255)).save(buf, "PNG")
    return buf.getvalue()


def _webp() -> bytes:
    buf = io.BytesIO()
    Image.new("RGBA", (8, 8), (0, 255, 0, 255)).save(buf, "WEBP")
    return buf.getvalue()


@pytest.fixture
def initialized(upload_source_paths):
    return upload_source_paths


def _create(initialized, tmp_path, filename):
    src = tmp_path / "staged.png"
    src.write_bytes(_png())
    icon_id = "I_" + hashlib.sha1(filename.encode()).hexdigest()[:8]
    publish_create(
        initialized,
        icon_id=icon_id,
        source_id=UPLOAD_SOURCE_ID,
        filename=filename,
        content_hash="a" * 64,
        staged_source=src,
    )
    return icon_id


def test_simple_search_returns_group(initialized, tmp_path, client):
    _create(initialized, tmp_path, "github.png")
    resp = client.post("/api/search", json={"origin": "simple", "input": "github"})
    assert resp.status_code == 200
    body = resp.get_json()
    assert body["group_id"].startswith("grp_")
    assert body["total"] == 1
    assert body["items"][0]["display_name"] == "github.png"
    assert body["items"][0]["origin"] == "local"


def test_advanced_search_same_pipeline(initialized, tmp_path, client):
    _create(initialized, tmp_path, "gitlab.png")
    resp = client.post("/api/search", json={"origin": "advanced", "name": "gitlab"})
    assert resp.status_code == 200
    body = resp.get_json()
    assert body["items"][0]["display_name"] == "gitlab.png"


def test_next_page_backfill(initialized, tmp_path, client):
    for name in ("github.png", "github2.png", "github3.png"):
        _create(initialized, tmp_path, name)
    first = client.post("/api/search", json={"origin": "simple", "input": "github", "target": 1}).get_json()
    assert len(first["items"]) == 1
    assert first["position"] == 1
    nxt = client.post("/api/search/next", json={"group_id": first["group_id"], "position": first["position"]}).get_json()
    assert len(nxt["items"]) == 2
    assert nxt["position"] == 3
    assert nxt["total"] == 3


def test_candidate_resolve_local(initialized, tmp_path, client):
    icon_id = _create(initialized, tmp_path, "github.png")
    body = client.post("/api/search", json={"origin": "simple", "input": "github"}).get_json()
    item = body["items"][0]
    resp = client.post("/api/candidate/resolve", json={"group_id": body["group_id"], "candidate_id": item["candidate_id"]})
    assert resp.status_code == 200
    resolved = resp.get_json()
    assert resolved == {
        "resolved": True,
        "origin": "local",
        "candidate_id": item["candidate_id"],
    }
    assert "icon_id" not in resolved
    assert "source_id" not in resolved
    assert "fetch_locator" not in resolved


def test_candidate_resolve_remote_materialized(client):
    store = candidates.get_store()
    group_id = store.create_group()
    store.add_candidate(
        group_id,
        candidates.Candidate(
            candidate_id="cand_rmt",
            origin="remote",
            display_name="x.png",
            source_id="S_aaaaaaaa",
            provider_type="iconify",
            fetch_locator={"url": "https://private.example/internal/icon.svg"},
        ),
    )
    store.set_materialized(
        group_id,
        "cand_rmt",
        candidates.MaterializedAsset(
            temp_original="/tmp/internal-candidate-original.tmp",
            final_url="https://private.example/internal/icon.svg",
        ),
    )
    resp = client.post(
        "/api/candidate/resolve",
        json={"group_id": group_id, "candidate_id": "cand_rmt"},
    )
    assert resp.status_code == 200
    resolved = resp.get_json()
    assert resolved == {
        "resolved": True,
        "origin": "remote",
        "candidate_id": "cand_rmt",
    }
    assert "icon_id" not in resolved
    assert "source_id" not in resolved
    assert "fetch_locator" not in resolved
    assert "provider_type" not in resolved


def test_candidate_resolve_remote_unmaterialized(client):
    store = candidates.get_store()
    group_id = store.create_group()
    store.add_candidate(
        group_id,
        candidates.Candidate(
            candidate_id="cand_rmt",
            origin="remote",
            display_name="x.png",
            source_id="S_aaaaaaaa",
            provider_type="iconify",
            fetch_locator={"url": "https://private.example/internal/icon.svg"},
        ),
    )
    resp = client.post(
        "/api/candidate/resolve",
        json={"group_id": group_id, "candidate_id": "cand_rmt"},
    )
    assert resp.status_code == 400
    assert resp.get_json()["error"]["code"] == "candidate_not_materialized"


def test_candidate_resolve_group_missing(client):
    resp = client.post("/api/candidate/resolve", json={"group_id": "grp_nonexist", "candidate_id": "cand_x"})
    assert resp.status_code == 404
    assert resp.get_json()["error"]["code"] == "group_not_found"


def test_search_next_invalid_position(initialized, tmp_path, client):
    _create(initialized, tmp_path, "github.png")
    body = client.post("/api/search", json={"origin": "simple", "input": "github"}).get_json()
    resp = client.post("/api/search/next", json={"group_id": body["group_id"], "position": -1})
    assert resp.status_code == 400
    assert resp.get_json()["error"]["code"] == "invalid_position"



def test_new_search_supersedes_previous_group(initialized, tmp_path, client):
    _create(initialized, tmp_path, "github.png")
    first = client.post("/api/search", json={"origin": "simple", "input": "github"}).get_json()
    second = client.post(
        "/api/search",
        json={"origin": "simple", "input": "github", "supersede_group_id": first["group_id"]},
    ).get_json()
    assert first["group_id"] != second["group_id"]
    assert candidates.get_store().get_group(first["group_id"]) is None
    assert candidates.get_store().get_group(second["group_id"]) is not None


def test_search_without_supersede_keeps_previous_group(initialized, tmp_path, client):
    _create(initialized, tmp_path, "github.png")
    first = client.post("/api/search", json={"origin": "simple", "input": "github"}).get_json()
    second = client.post("/api/search", json={"origin": "simple", "input": "github"}).get_json()
    assert first["group_id"] != second["group_id"]
    # 未传 supersede_group_id：不全局作废其他组的候选
    assert candidates.get_store().get_group(first["group_id"]) is not None
    assert candidates.get_store().get_group(second["group_id"]) is not None


def test_candidate_thumbnail_serves_materialized(client, tmp_path):
    store = candidates.get_store()
    group_id = store.create_group()
    store.add_candidate(
        group_id,
        candidates.Candidate(
            candidate_id="cand_thumb", origin="remote", display_name="a.png",
            fetch_locator={"url": "https://x/a.png"},
        ),
    )
    thumb = tmp_path / "thumb.webp"
    thumb.write_bytes(_webp())
    store.set_materialized(
        group_id, "cand_thumb",
        candidates.MaterializedAsset(thumbnail=str(thumb), format="webp"),
    )
    resp = client.get(f"/api/candidates/{group_id}/cand_thumb/thumbnail")
    assert resp.status_code == 200
    assert resp.mimetype == "image/webp"
    assert resp.data == _webp()


def test_candidate_thumbnail_unknown_group(client):
    resp = client.get("/api/candidates/grp_nope/cand_x/thumbnail")
    assert resp.status_code == 404
    assert resp.get_json()["error"]["code"] == "group_not_found"


def test_candidate_thumbnail_closed_group(client):
    store = candidates.get_store()
    group_id = store.create_group()
    store.close_group(group_id)
    resp = client.get(f"/api/candidates/{group_id}/cand_x/thumbnail")
    assert resp.status_code == 404
    assert resp.get_json()["error"]["code"] == "group_not_found"


def test_candidate_thumbnail_expired_group(client, monkeypatch):
    store = candidates.get_store()
    group_id = store.create_group()
    future_seconds = time.time() + store.ttl + 60
    monkeypatch.setattr("icon_library.api.search.time.time", lambda: future_seconds)
    resp = client.get(f"/api/candidates/{group_id}/cand_x/thumbnail")
    assert resp.status_code == 404
    assert resp.get_json()["error"]["code"] == "group_not_found"


def test_candidate_thumbnail_not_materialized(client):
    store = candidates.get_store()
    group_id = store.create_group()
    store.add_candidate(
        group_id,
        candidates.Candidate(
            candidate_id="cand_x", origin="remote", display_name="a.png",
            fetch_locator={"url": "https://x/a.png"},
        ),
    )
    resp = client.get(f"/api/candidates/{group_id}/cand_x/thumbnail")
    assert resp.status_code == 404
    assert resp.get_json()["error"]["code"] == "candidate_not_materialized"


def test_candidate_resolve_expired_group(client, monkeypatch):
    store = candidates.get_store()
    group_id = store.create_group()
    store.add_candidate(
        group_id,
        candidates.Candidate(
            candidate_id="cand_x", origin="remote", display_name="x.png",
            fetch_locator={"url": "https://x/x.png"},
        ),
    )
    future_seconds = time.time() + store.ttl + 60
    monkeypatch.setattr("icon_library.api.search.time.time", lambda: future_seconds)
    resp = client.post(
        "/api/candidate/resolve",
        json={"group_id": group_id, "candidate_id": "cand_x"},
    )
    assert resp.status_code == 404
    assert resp.get_json()["error"]["code"] == "group_not_found"


def test_search_cancel_closes_group(initialized, tmp_path, client):
    _create(initialized, tmp_path, "github.png")
    body = client.post("/api/search", json={"origin": "simple", "input": "github"}).get_json()
    resp = client.post("/api/search/cancel", json={"group_id": body["group_id"]})
    assert resp.status_code == 200
    assert candidates.get_store().get_group(body["group_id"]) is None


def test_search_cancel_missing_group(client):
    resp = client.post("/api/search/cancel", json={"group_id": "grp_nonexist"})
    assert resp.status_code == 404
    assert resp.get_json()["error"]["code"] == "group_not_found"

def test_search_management_batch_target(initialized, tmp_path, client):
    for i in range(12):
        _create(initialized, tmp_path, "github{0}.png".format(i))
    default = client.post("/api/search", json={"origin": "simple", "input": "github"}).get_json()
    assert len(default["items"]) == 10
    assert default["total"] == 12
    batch = client.post("/api/search", json={"origin": "simple", "input": "github", "target": 24}).get_json()
    assert len(batch["items"]) == 12
    assert batch["position"] == 12
    assert batch["total"] == 12
