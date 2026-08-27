import pytest

from icon_library.paths import normalize_relative_path


def test_normalizes_valid_paths():
    assert normalize_relative_path("brands/docker.svg") == "brands/docker.svg"
    assert normalize_relative_path("docker.svg") == "docker.svg"
    assert normalize_relative_path("a/b/c.png") == "a/b/c.png"


@pytest.mark.parametrize(
    "value",
    [
        "\\brands\\docker.svg",
        "brands\\docker.svg",
        "brands//docker.svg",
        "./brands/docker.svg",
        "brands/./docker.svg",
        "../outside.svg",
        "brands/../x.svg",
        "/abs/docker.svg",
        "brands/",
        "a//b",
        "a/b/",
        "",
    ],
)
def test_rejects_invalid_paths(value):
    with pytest.raises(ValueError):
        normalize_relative_path(value)


def test_rejects_non_string():
    with pytest.raises(ValueError):
        normalize_relative_path(None)
