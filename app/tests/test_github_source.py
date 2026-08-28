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


def test_validate_config_normalizes_url():
    provider = get_provider("github")
    config = provider.validate_config({
        "repository_url": "https://GITHUB.com/owner/repo.git/",
        "search_dirs": ["icons"],
    })
    assert config["repository_url"] == "https://github.com/owner/repo"
    assert config["search_dirs"] == ["icons"]
    assert config["branch"] is None


def test_validate_config_rejects_ssh_url():
    provider = get_provider("github")
    with pytest.raises(ValueError):
        provider.validate_config({"repository_url": "git@github.com:owner/repo.git"})


def test_validate_config_rejects_bad_dirs():
    provider = get_provider("github")
    for bad in ["icons/sub", "..", "icons*", ""]:
        with pytest.raises(ValueError):
            provider.validate_config({"repository_url": "https://github.com/a/b", "search_dirs": [bad]})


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
    assert {r.display_name for r in results} == {"github.svg", "gitlab.svg"}


def test_preflight(monkeypatch):
    monkeypatch.setattr(github_provider, "get_repository", lambda o, r: {"default_branch": "main"})
    monkeypatch.setattr(github_provider, "list_root_directories", lambda o, r: ["icons", "logos"])
    result = github_provider.preflight("https://github.com/owner/repo")
    assert result["repository_url"] == "https://github.com/owner/repo"
    assert result["default_branch"] == "main"
    assert result["top_level_dirs"] == ["icons", "logos"]


def test_preflight_rejects_bad_url():
    with pytest.raises(errors.ApiError) as exc:
        github_provider.preflight("git@github.com:owner/repo.git")
    assert exc.value.code == "library_url_invalid"
