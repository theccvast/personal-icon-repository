from icon_library.names import ALLOWED_FORMATS, derived_format, is_allowed_format


def test_allowed_formats():
    assert ALLOWED_FORMATS == {
        "svg", "png", "jpg", "webp", "gif", "ico", "avif",
    }


def test_derived_format():
    assert derived_format("docker.svg") == "svg"
    assert derived_format("Docker.SVG") == "svg"
    assert derived_format("photo.JPEG") == "jpg"
    assert derived_format("photo.jpeg") == "jpg"
    assert derived_format("photo.jpg") == "jpg"
    assert derived_format("icon.ico") == "ico"
    assert derived_format("a.b.c.webp") == "webp"
    assert derived_format("docker") is None
    assert derived_format(".hidden") is None
    assert derived_format("docker.") is None
    assert derived_format(None) is None


def test_is_allowed_format():
    for name in (
        "a.svg", "a.png", "a.jpg", "a.jpeg",
        "a.webp", "a.gif", "a.ico", "a.avif",
    ):
        assert is_allowed_format(name)
    assert not is_allowed_format("a.bmp")
    assert not is_allowed_format("a.tiff")
    assert not is_allowed_format("a")
