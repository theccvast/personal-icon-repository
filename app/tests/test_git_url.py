"""URL 规范化与派生（PRD 8.1.1）。"""

import pytest

from icon_library.libraries.git_url import GitUrlError, normalize_git_url, repo_name


@pytest.mark.parametrize(
    "raw, expected",
    [
        ("https://github.com/xushier/HD-Icons.git", "https://github.com/xushier/HD-Icons"),
        ("https://github.com/xushier/HD-Icons", "https://github.com/xushier/HD-Icons"),
        ("https://github.com/xushier/HD-Icons/", "https://github.com/xushier/HD-Icons"),
        ("https://github.com/xushier/HD-Icons.git/", "https://github.com/xushier/HD-Icons"),
        ("https://GITHUB.com/xushier/HD-Icons.git", "https://github.com/xushier/HD-Icons"),
        ("  https://github.com/xushier/HD-Icons.git  ", "https://github.com/xushier/HD-Icons"),
        ("https://github.com/a/b", "https://github.com/a/b"),
    ],
)
def test_normalize_equivalents(raw, expected):
    assert normalize_git_url(raw) == expected


@pytest.mark.parametrize(
    "raw",
    [
        "",
        "not a url",
        "git@github.com:xushier/HD-Icons.git",
        "ssh://git@github.com/xushier/HD-Icons.git",
        "git://github.com/xushier/HD-Icons.git",
        "http://github.com/xushier/HD-Icons.git",
        "https://github.com/",
        "https://github.com/xushier/HD-Icons?token=1",
        "https://github.com/xushier/HD-Icons#frag",
        "https:///xushier/HD-Icons",
    ],
)
def test_normalize_rejects(raw):
    with pytest.raises(GitUrlError):
        normalize_git_url(raw)


def test_repo_name():
    assert repo_name("https://github.com/xushier/HD-Icons") == "HD-Icons"
    assert repo_name("https://github.com/xushier/HD-Icons/") == "HD-Icons"
