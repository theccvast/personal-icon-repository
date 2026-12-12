"""L-001~L-008：GitHub Source Provider / preflight / search / browse。"""

import pytest

from icon_library import errors, github_provider, schema, source
from icon_library.providers import get_provider


@pytest.fixture
def initialized(app_paths):
    schema.initialize(app_paths)
    return app_paths


def _tree():
    return [
        {"type": "blob", "path": "icons/github.svg", "sha": "aaa", "size": 10},
        {"type": "blob", "path": "icons/gitlab.svg", "sha": "bbb", "size": 20},
        {"type": "blob", "path": "icons/note.txt", "sha": "ccc", "size": 5},
        {"type": "blob", "path": "other/github.svg", "sha": "ddd", "size": 15},
    ]


def test_github_provider_registered():
    assert get_provider("github") is not None


def test_validate_config_normalizes_url_and_explicit_branch():
    provider = get_provider("github")
    config = provider.validate_config({
        "repository_url": "https://GITHUB.com/owner/repo.git/",
        "branch": " main ",
        "search_dirs": ["icons"],
    })
    assert config["repository_url"] == "https://github.com/owner/repo"
    assert config["branch"] == "main"
    assert config["search_dirs"] == ["icons"]
    assert provider.identity_locator(config) == {
        "repository_url": "https://github.com/owner/repo",
        "branch": "main",
    }


def test_validate_config_requires_explicit_branch():
    provider = get_provider("github")
    with pytest.raises(errors.ApiError) as exc:
        provider.validate_config({
            "repository_url": "https://github.com/owner/repo",
            "search_dirs": ["icons"],
        })
    assert exc.value.code == "missing_branch"


def test_validate_config_rejects_ssh_url():
    provider = get_provider("github")
    with pytest.raises(ValueError):
        provider.validate_config({"repository_url": "git@github.com:owner/repo.git"})


def test_validate_config_rejects_bad_dirs():
    provider = get_provider("github")
    for bad in ["icons/sub", "..", "icons*", ""]:
        with pytest.raises(ValueError):
            provider.validate_config({
                "repository_url": "https://github.com/a/b",
                "branch": "main",
                "search_dirs": [bad],
            })


def test_parse_owner_repo():
    assert github_provider.parse_owner_repo("https://github.com/owner/repo") == ("owner", "repo")


def test_search_filters_by_search_dirs_and_term(initialized, monkeypatch):
    monkeypatch.setattr(github_provider, "get_tree", lambda o, r, ref: _tree())
    item = source.create_source(
        initialized,
        name="GitHub",
        source_type="git",
        provider_type="github",
        config={"repository_url": "https://github.com/owner/repo", "branch": "main", "search_dirs": ["icons"]},
    )
    from icon_library.search import from_advanced

    results = get_provider("github").search(from_advanced(name="github"), item)
    assert len(results) == 1
    assert results[0].display_name == "github.svg"
    assert results[0].source_id == item["source_id"]
    assert results[0].fetch_locator["path"] == "icons/github.svg"


def test_browse_returns_candidates(initialized, monkeypatch):
    monkeypatch.setattr(github_provider, "get_tree", lambda o, r, ref: _tree())
    item = source.create_source(
        initialized,
        name="GitHub",
        source_type="git",
        provider_type="github",
        config={"repository_url": "https://github.com/owner/repo", "branch": "main", "search_dirs": ["icons"]},
    )
    results = get_provider("github").browse(item)
    assert len(results) == 2  # github.svg + gitlab.svg（note.txt 非图标格式）
    assert [r.display_name for r in results] == ["github.svg", "gitlab.svg"]
    assert [r.fetch_locator["path"] for r in results] == [
        "icons/github.svg",
        "icons/gitlab.svg",
    ]
    assert all(r.source_id == item["source_id"] for r in results)
    assert all(r.provider_type == "github" for r in results)


def test_preflight(monkeypatch):
    monkeypatch.setattr(github_provider, "get_repository", lambda o, r: {"default_branch": "main"})
    monkeypatch.setattr(github_provider, "list_root_directories", lambda o, r: ["icons", "logos"])
    result = github_provider.preflight("https://github.com/owner/repo")
    assert result["repository_url"] == "https://github.com/owner/repo"
    assert result["default_branch"] == "main"
    assert result["top_level_dirs"] == ["icons", "logos"]


def test_preflight_rejects_missing_default_branch(monkeypatch):
    monkeypatch.setattr(github_provider, "get_repository", lambda o, r: {})
    monkeypatch.setattr(github_provider, "list_root_directories", lambda o, r: ["icons"])
    with pytest.raises(errors.ApiError) as exc:
        github_provider.preflight("https://github.com/owner/repo")
    assert exc.value.code == "github_default_branch_missing"


def test_preflight_rejects_bad_url():
    with pytest.raises(errors.ApiError) as exc:
        github_provider.preflight("git@github.com:owner/repo.git")
    assert exc.value.code == "library_url_invalid"
# ---- L-003 身份字段护栏 ----

def test_update_repository_url_rejected(initialized):
    item = source.create_source(
        initialized, name="GitHub", source_type="git", provider_type="github",
        config={"repository_url": "https://github.com/owner/repo", "branch": "main", "search_dirs": ["icons"]},
    )
    with pytest.raises(errors.ApiError) as exc:
        source.update_source(
            initialized, item["source_id"],
            config={"repository_url": "https://github.com/other/repo", "search_dirs": ["icons"]},
        )
    assert exc.value.code == "immutable_source_identity"


def test_update_branch_rejected(initialized):
    item = source.create_source(
        initialized, name="GitHub", source_type="git", provider_type="github",
        config={"repository_url": "https://github.com/owner/repo", "branch": "main", "search_dirs": ["icons"]},
    )
    with pytest.raises(errors.ApiError) as exc:
        source.update_source(
            initialized, item["source_id"],
            config={"repository_url": "https://github.com/owner/repo", "branch": "dev", "search_dirs": ["icons"]},
        )
    assert exc.value.code == "immutable_source_identity"


def test_create_source_reuses_same_repository_and_branch_identity(initialized):
    first = source.create_source(
        initialized,
        name="GitHub original",
        source_type="git",
        provider_type="github",
        config={
            "repository_url": "https://github.com/owner/repo",
            "branch": "main",
            "search_dirs": ["icons"],
        },
    )
    repeated = source.create_source(
        initialized,
        name="Different display name",
        source_type="git",
        provider_type="github",
        config={
            "repository_url": "https://GITHUB.com/owner/repo.git/",
            "branch": "main",
            "search_dirs": ["logos"],
        },
    )
    assert repeated["source_id"] == first["source_id"]
    assert repeated["identity_key"] == first["identity_key"]
    assert repeated["identity_locator"] == {
        "repository_url": "https://github.com/owner/repo",
        "branch": "main",
    }
    # 重复创建只复用既有 Source，不隐式覆盖名称或运行配置。
    assert repeated["name"] == "GitHub original"
    assert repeated["config"]["search_dirs"] == ["icons"]
    assert len([x for x in source.list_sources(initialized) if x["provider_type"] == "github"]) == 1


def test_same_repository_different_branches_have_different_source_ids(initialized):
    main = source.create_source(
        initialized, name="main", source_type="git", provider_type="github",
        config={"repository_url": "https://github.com/owner/repo", "branch": "main"},
    )
    dev = source.create_source(
        initialized, name="dev", source_type="git", provider_type="github",
        config={"repository_url": "https://github.com/owner/repo", "branch": "dev"},
    )
    assert main["source_id"] != dev["source_id"]
    assert main["identity_key"] != dev["identity_key"]


def test_different_repositories_have_different_source_ids(initialized):
    first = source.create_source(
        initialized, name="first", source_type="git", provider_type="github",
        config={"repository_url": "https://github.com/owner/repo", "branch": "main"},
    )
    second = source.create_source(
        initialized, name="second", source_type="git", provider_type="github",
        config={"repository_url": "https://github.com/owner/other", "branch": "main"},
    )
    assert first["source_id"] != second["source_id"]


def test_github_identity_locator_excludes_search_dirs(initialized):
    provider = get_provider("github")
    icons = provider.validate_config({
        "repository_url": "https://github.com/owner/repo",
        "branch": "main",
        "search_dirs": ["icons"],
    })
    logos = provider.validate_config({
        "repository_url": "https://github.com/owner/repo",
        "branch": "main",
        "search_dirs": ["logos"],
    })
    assert provider.identity_locator(icons) == provider.identity_locator(logos)


def test_github_source_creation_requires_branch_api(initialized, client):
    response = client.post("/api/sources", json={
        "name": "GitHub",
        "source_type": "git",
        "provider_type": "github",
        "config": {"repository_url": "https://github.com/owner/repo"},
    })
    assert response.status_code == 400
    assert response.get_json()["error"]["code"] == "missing_branch"


def test_github_api_creation_reuses_existing_identity(initialized, client):
    payload = {
        "name": "GitHub",
        "source_type": "git",
        "provider_type": "github",
        "config": {
            "repository_url": "https://github.com/owner/repo",
            "branch": "main",
            "search_dirs": ["icons"],
        },
    }
    first = client.post("/api/sources", json=payload)
    repeated = client.post("/api/sources", json={**payload, "name": "Another name"})
    assert first.status_code == 201
    assert repeated.status_code == 200
    assert repeated.get_json()["source_id"] == first.get_json()["source_id"]


def test_update_search_dirs_only_keeps_identity(initialized):
    item = source.create_source(
        initialized, name="GitHub", source_type="git", provider_type="github",
        config={"repository_url": "https://github.com/owner/repo", "branch": "main", "search_dirs": ["icons"]},
    )
    updated = source.update_source(
        initialized, item["source_id"], config={"search_dirs": ["icons", "logos"]}
    )
    assert updated["source_id"] == item["source_id"]
    assert updated["identity_key"] == item["identity_key"]
    assert updated["identity_locator"] == item["identity_locator"]
    assert updated["config"]["repository_url"] == "https://github.com/owner/repo"
    assert updated["config"]["branch"] == "main"
    assert updated["config"]["search_dirs"] == ["icons", "logos"]


def test_update_same_repository_url_allowed(initialized):
    item = source.create_source(
        initialized, name="GitHub", source_type="git", provider_type="github",
        config={"repository_url": "https://github.com/owner/repo", "branch": "main", "search_dirs": ["icons"]},
    )
    updated = source.update_source(
        initialized, item["source_id"],
        config={"repository_url": "https://github.com/owner/repo", "search_dirs": ["icons", "logos"]},
    )
    assert updated["config"]["search_dirs"] == ["icons", "logos"]


# ---- L-007 Structured Reader 接入 ----

def _github_item(initialized):
    return source.create_source(
        initialized, name="GitHub", source_type="git", provider_type="github",
        config={"repository_url": "https://github.com/owner/repo", "branch": "main", "search_dirs": ["icons"]},
    )


def test_search_reads_metadata_json(initialized, monkeypatch):
    monkeypatch.setattr(github_provider, "get_tree", lambda o, r, ref: [
        {"type": "blob", "path": "icons/catalog.json", "sha": "aaa", "size": 10},
    ])
    monkeypatch.setattr(github_provider, "get_file_json", lambda o, r, ref, path: {
        "icons": [
            {"name": "github", "file": "icons/github.svg"},
            {"name": "gitlab", "file": "icons/gitlab.svg"},
        ]
    })
    item = _github_item(initialized)
    from icon_library.search import from_advanced

    results = get_provider("github").search(from_advanced(name="github"), item)
    assert len(results) == 1
    assert results[0].display_name == "github"
    assert results[0].fetch_locator == {
        "owner": "owner", "repo": "repo", "ref": "main", "path": "icons/github.svg"
    }
    assert results[0].metadata["structured"] is True


def test_search_metadata_absolute_url(initialized, monkeypatch):
    monkeypatch.setattr(github_provider, "get_tree", lambda o, r, ref: [
        {"type": "blob", "path": "icons/catalog.json", "sha": "aaa", "size": 10},
    ])
    monkeypatch.setattr(github_provider, "get_file_json", lambda o, r, ref, path: {
        "icons": [{"name": "github", "url": "https://cdn.example.com/github.svg"}]
    })
    item = _github_item(initialized)
    from icon_library.search import from_advanced

    results = get_provider("github").search(from_advanced(name="github"), item)
    assert len(results) == 1
    assert results[0].fetch_locator == {"url": "https://cdn.example.com/github.svg"}


def test_search_metadata_term_filtered(initialized, monkeypatch):
    monkeypatch.setattr(github_provider, "get_tree", lambda o, r, ref: [
        {"type": "blob", "path": "icons/catalog.json", "sha": "aaa", "size": 10},
    ])
    monkeypatch.setattr(github_provider, "get_file_json", lambda o, r, ref, path: {
        "icons": [{"name": "github", "file": "icons/github.svg"}]
    })
    item = _github_item(initialized)
    from icon_library.search import from_advanced

    assert get_provider("github").search(from_advanced(name="gitlab"), item) == []
    assert len(get_provider("github").search(from_advanced(name="github"), item)) == 1


def test_metadata_read_failure_ignored(initialized, monkeypatch):
    monkeypatch.setattr(github_provider, "get_tree", lambda o, r, ref: [
        {"type": "blob", "path": "icons/catalog.json", "sha": "aaa", "size": 10},
        {"type": "blob", "path": "icons/github.svg", "sha": "bbb", "size": 5},
    ])

    def _boom(o, r, ref, path):
        raise RuntimeError("boom")

    monkeypatch.setattr(github_provider, "get_file_json", _boom)
    item = _github_item(initialized)
    from icon_library.search import from_advanced

    results = get_provider("github").search(from_advanced(name="github"), item)
    assert [r.display_name for r in results] == ["github.svg"]


def test_metadata_path_without_extension_skipped(initialized, monkeypatch):
    monkeypatch.setattr(github_provider, "get_tree", lambda o, r, ref: [
        {"type": "blob", "path": "icons/catalog.json", "sha": "aaa", "size": 10},
    ])
    monkeypatch.setattr(github_provider, "get_file_json", lambda o, r, ref, path: {
        "icons": [{"name": "github", "format": "svg", "path": "icons/github"}]
    })
    item = _github_item(initialized)
    from icon_library.search import from_advanced

    assert get_provider("github").search(from_advanced(name="github"), item) == []
