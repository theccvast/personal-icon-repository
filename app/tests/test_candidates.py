"""O-001~O-006：Hard Filter / Same-source 去重 / Soft Evaluation / Candidate Group Store。"""

from icon_library import candidates, evaluation
from icon_library.providers import RawResult
from icon_library.search import from_advanced


def _rr(provider_type="iconify", source_id="S_aaaaaaaa", display_name="github", url="https://api.iconify.design/mdi/github.svg"):
    return RawResult(
        provider_type=provider_type,
        source_id=source_id,
        display_name=display_name,
        fetch_locator={"url": url},
    )


def test_hard_filter_remote_dedupes_and_filters():
    rr1 = _rr()
    rr2 = _rr()  # 同 source 同一 locator 重复
    rr3 = _rr(display_name="no_locator", url="")  # fetch_locator 为空
    rr4 = _rr(provider_type="grida", source_id="S_bbbbbbbb")  # 跨 source 不合并
    filtered = evaluation.hard_filter_remote([rr1, rr2, rr3, rr4])
    assert len(filtered) == 2
    assert {r.source_id for r in filtered} == {"S_aaaaaaaa", "S_bbbbbbbb"}


def test_hard_filter_remote_unsupported_format():
    rr = _rr(display_name="notes", url="https://api.example.com/notes.txt")
    assert evaluation.hard_filter_remote([rr]) == []


def test_hard_filter_local_missing():
    items = [
        {"icon_id": "I_aaaaaaaa", "filename": "a.png", "file_status": "available", "source_url": None, "score": 1, "matched_by": None},
        {"icon_id": "I_bbbbbbbb", "filename": "b.png", "file_status": "missing", "source_url": None, "score": 1, "matched_by": None},
    ]
    assert len(evaluation.hard_filter_local(items)) == 1
    assert evaluation.hard_filter_local(items)[0]["filename"] == "a.png"


def test_build_group_remote_exact_before_local_partial():
    dispatch = {
        "raw_results": [_rr()],
        "items": [
            {
                "icon_id": "I_aaaaaaaa",
                "source_id": "S_aaaaaaaa",
                "filename": "github-logo.png",
                "file_status": "available",
                "source_url": None,
                "score": 120,
                "matched_by": "filename_partial",
            }
        ],
    }
    store = candidates.CandidateGroupStore()
    group = candidates.build_candidate_group(
        from_advanced(name="github"), dispatch, store=store
    )
    assert group["items"][0]["origin"] == "remote"
    assert group["items"][0]["display_name"] == "github"
    assert group["items"][1]["origin"] == "local"
    remote_candidate = store.get_group(group["group_id"]).candidates[0]
    assert remote_candidate.source_id == "S_aaaaaaaa"
    assert not hasattr(remote_candidate, "source_name")


def test_store_close_and_sweep():
    store = candidates.CandidateGroupStore(ttl=1)
    group_id = store.create_group()
    store.add_candidate(group_id, candidates.Candidate(candidate_id="cand_1", origin="remote", display_name="x"))
    assert store.get_group(group_id) is not None
    store.close_group(group_id)
    assert store.get_group(group_id) is None

    group_id2 = store.create_group()
    import time

    assert store.sweep_expired(now_ms=(int(time.time()) + 2) * 1000) == 1
    assert store.get_group(group_id2) is None



def test_close_all_groups():
    store = candidates.CandidateGroupStore()
    g1 = store.create_group()
    g2 = store.create_group()
    assert store.close_all_groups() == 2
    assert store.get_group(g1) is None
    assert store.get_group(g2) is None


def test_candidate_sweeper_daemon_and_stop():
    sweeper = candidates.CandidateSweeper()
    assert sweeper._thread.daemon is True
    sweeper.stop()

def test_build_group_skips_remote_without_source_identity():
    context = from_advanced(name="github")
    group = candidates.build_candidate_group(
        context,
        {"raw_results": [_rr(source_id=None)], "items": []},
        store=candidates.CandidateGroupStore(),
    )
    assert group["items"] == []


def test_build_group_preserves_local_source_and_icon_ids():
    context = from_advanced(name="github")
    store = candidates.CandidateGroupStore()
    group = candidates.build_candidate_group(
        context,
        {
            "raw_results": [],
            "items": [
                {
                    "icon_id": "I_aaaaaaaa",
                    "source_id": "S_aaaaaaaa",
                    "filename": "github-a.png",
                    "file_status": "available",
                },
                {
                    "icon_id": "I_bbbbbbbb",
                    "source_id": "S_bbbbbbbb",
                    "filename": "github-b.png",
                    "file_status": "available",
                },
                {
                    "icon_id": "I_cccccccc",
                    "source_id": None,
                    "filename": "github-without-source.png",
                    "file_status": "available",
                },
                {
                    "icon_id": None,
                    "source_id": "S_dddddddd",
                    "filename": "github-without-icon-id.png",
                    "file_status": "available",
                },
            ],
        },
        store=store,
    )

    by_icon_id = {item["icon_id"]: item for item in group["items"]}
    assert set(by_icon_id) == {"I_aaaaaaaa", "I_bbbbbbbb"}
    assert by_icon_id["I_aaaaaaaa"]["source_id"] == "S_aaaaaaaa"
    assert by_icon_id["I_bbbbbbbb"]["source_id"] == "S_bbbbbbbb"
    assert all(item["origin"] == "local" for item in by_icon_id.values())


def test_candidate_to_dict():
    candidate = candidates.Candidate(candidate_id="cand_aa", origin="remote", display_name="github")
    item = candidates.candidate_to_dict(candidate)
    assert item["candidate_id"] == "cand_aa"
    assert item["origin"] == "remote"


def test_build_group_supersedes_only_specified_group():
    store = candidates.CandidateGroupStore()
    ctx = from_advanced(name="github")
    dispatch = {"raw_results": [], "items": []}
    first = candidates.build_candidate_group(ctx, dispatch, store=store)
    second = candidates.build_candidate_group(ctx, dispatch, store=store)
    # 未指定 supersede 时，旧组保留（管理页 / 扩展可并存）
    assert store.get_group(first["group_id"]) is not None
    assert store.get_group(second["group_id"]) is not None
    third = candidates.build_candidate_group(
        ctx, dispatch, store=store, supersede_group_id=second["group_id"]
    )
    # 只关闭指定旧组，不影响其他入口的组
    assert store.get_group(second["group_id"]) is None
    assert store.get_group(first["group_id"]) is not None
    assert store.get_group(third["group_id"]) is not None
