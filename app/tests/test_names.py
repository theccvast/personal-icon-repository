"""A-003 Characterization Test：names.py 名称与格式规则。"""

from icon_library.names import ALLOWED_FORMATS, derived_format, is_allowed_format


def test_derived_format_basic():
    assert derived_format("icon.svg") == "svg"
    assert derived_format("ICON.PNG") == "png"
    assert derived_format("icon.webp") == "webp"
    assert derived_format("icon.avif") == "avif"
    assert derived_format("icon.ico") == "ico"


def test_derived_format_alias():
    assert derived_format("x.jpeg") == "jpg"


def test_derived_format_edge():
    assert derived_format("noext") is None
    assert derived_format("trailing.") is None
    assert derived_format(123) is None


def test_is_allowed_format():
    assert is_allowed_format("icon.svg")
    assert is_allowed_format("icon.png")
    assert is_allowed_format("icon.jpeg")
    assert is_allowed_format("icon.gif")
    assert is_allowed_format("icon.webp")
    assert is_allowed_format("icon.avif")
    assert not is_allowed_format("icon.bmp")
    assert not is_allowed_format("icon")
    assert not is_allowed_format(123)


def test_allowed_formats_constant():
    assert ALLOWED_FORMATS == frozenset({"svg", "png", "jpg", "webp", "gif", "ico", "avif"})
