"""C-005/C-006：验证统一 Content Validator。"""

import pytest
from PIL import Image

from icon_library.validation import ContentValidationError, validate_content


def _make_image(path, fmt: str) -> None:
    size = (16, 16) if fmt == "ICO" else (10, 20)
    image = Image.new("RGBA", size, (255, 0, 0, 255))
    image.save(path, format=fmt)


def test_validate_png(tmp_path):
    path = tmp_path / "logo.png"
    _make_image(path, "PNG")
    result = validate_content(path, "logo.png")
    assert result.actual_format == "png"
    assert (result.width, result.height) == (10, 20)
    assert len(result.content_hash) == 64


def test_validate_jpeg_extension_mismatch_allowed(tmp_path):
    path = tmp_path / "logo.png"
    image = Image.new("RGB", (30, 40), (0, 128, 255))
    image.save(path, format="JPEG")
    result = validate_content(path, "logo.png")
    assert result.actual_format == "jpg"
    assert (result.width, result.height) == (30, 40)


@pytest.mark.parametrize("fmt", ["WEBP", "GIF", "ICO", "AVIF"])
def test_validate_raster_formats(tmp_path, fmt):
    name = "icon." + fmt.lower()
    path = tmp_path / name
    _make_image(path, fmt)
    result = validate_content(path, name)
    assert result.actual_format == fmt.lower()
    assert result.width is not None and result.height is not None


def test_validate_html_rejected(tmp_path):
    path = tmp_path / "x.png"
    path.write_text("<html><body>hi</body></html>", encoding="utf-8")
    with pytest.raises(ContentValidationError):
        validate_content(path, "x.png")


def test_validate_octet_stream_png_passes(tmp_path):
    path = tmp_path / "logo.png"
    _make_image(path, "PNG")
    result = validate_content(path, "logo.png", content_type="application/octet-stream")
    assert result.actual_format == "png"


def test_validate_mime_only_auxiliary_for_html(tmp_path):
    path = tmp_path / "x.png"
    path.write_text("<html><body>hi</body></html>", encoding="utf-8")
    with pytest.raises(ContentValidationError) as error:
        validate_content(path, "x.png", content_type="image/png")
    assert "image/png" in str(error.value)


def test_validate_json_rejected(tmp_path):
    path = tmp_path / "x.png"
    path.write_text('{"a": 1}', encoding="utf-8")
    with pytest.raises(ContentValidationError):
        validate_content(path, "x.png")


def test_validate_text_rejected(tmp_path):
    path = tmp_path / "x.png"
    path.write_text("plain text content", encoding="utf-8")
    with pytest.raises(ContentValidationError):
        validate_content(path, "x.png")


def test_validate_corrupt_rejected(tmp_path):
    path = tmp_path / "x.png"
    path.write_bytes(b"\x89PNG\r\n\x1a\n" + b"\x00" * 32)
    with pytest.raises(ContentValidationError):
        validate_content(path, "x.png")


def test_validate_unsupported_extension_rejected(tmp_path):
    path = tmp_path / "x.bmp"
    _make_image(path, "BMP")
    with pytest.raises(ContentValidationError):
        validate_content(path, "x.bmp")


def test_validate_svg_no_dimensions(tmp_path):
    path = tmp_path / "icon.svg"
    path.write_text(
        '<svg xmlns="http://www.w3.org/2000/svg" width="10" height="10"/>',
        encoding="utf-8",
    )
    result = validate_content(path, "icon.svg")
    assert result.actual_format == "svg"
    assert result.width is None and result.height is None


def test_validate_missing_file_rejected(tmp_path):
    with pytest.raises(ContentValidationError):
        validate_content(tmp_path / "nope.png", "nope.png")


def test_validate_svg_allows_internal_refs(tmp_path):
    path = tmp_path / "icon.svg"
    path.write_text(
        '<svg xmlns="http://www.w3.org/2000/svg"'
        ' xmlns:xlink="http://www.w3.org/1999/xlink" width="10" height="10">'
        '<defs><linearGradient id="g"/></defs>'
        '<use xlink:href="#a"/>'
        '<rect fill="url(#g)"/></svg>',
        encoding="utf-8",
    )
    result = validate_content(path, "icon.svg")
    assert result.actual_format == "svg"
    assert result.width is None and result.height is None


def test_validate_svg_script_rejected(tmp_path):
    path = tmp_path / "x.svg"
    path.write_text(
        '<svg xmlns="http://www.w3.org/2000/svg"><script>alert(1)</script></svg>',
        encoding="utf-8",
    )
    with pytest.raises(ContentValidationError):
        validate_content(path, "x.svg")


def test_validate_svg_foreign_object_rejected(tmp_path):
    path = tmp_path / "x.svg"
    path.write_text(
        '<svg xmlns="http://www.w3.org/2000/svg"><foreignObject/></svg>',
        encoding="utf-8",
    )
    with pytest.raises(ContentValidationError):
        validate_content(path, "x.svg")


def test_validate_svg_event_attribute_rejected(tmp_path):
    path = tmp_path / "x.svg"
    path.write_text(
        '<svg xmlns="http://www.w3.org/2000/svg" onload="alert(1)"/>',
        encoding="utf-8",
    )
    with pytest.raises(ContentValidationError):
        validate_content(path, "x.svg")


def test_validate_svg_external_href_rejected(tmp_path):
    path = tmp_path / "x.svg"
    path.write_text(
        '<svg xmlns="http://www.w3.org/2000/svg"'
        ' xmlns:xlink="http://www.w3.org/1999/xlink">'
        '<use xlink:href="http://evil.example/x.svg"/></svg>',
        encoding="utf-8",
    )
    with pytest.raises(ContentValidationError):
        validate_content(path, "x.svg")


def test_validate_svg_file_url_rejected(tmp_path):
    path = tmp_path / "x.svg"
    path.write_text(
        '<svg xmlns="http://www.w3.org/2000/svg">'
        '<image href="file:///etc/passwd"/></svg>',
        encoding="utf-8",
    )
    with pytest.raises(ContentValidationError):
        validate_content(path, "x.svg")


def test_validate_svg_javascript_scheme_rejected(tmp_path):
    path = tmp_path / "x.svg"
    path.write_text(
        '<svg xmlns="http://www.w3.org/2000/svg">'
        '<a href="javascript:alert(1)"/></svg>',
        encoding="utf-8",
    )
    with pytest.raises(ContentValidationError):
        validate_content(path, "x.svg")


def test_validate_svg_doctype_rejected(tmp_path):
    path = tmp_path / "x.svg"
    path.write_text(
        '<!DOCTYPE svg><svg xmlns="http://www.w3.org/2000/svg"/>',
        encoding="utf-8",
    )
    with pytest.raises(ContentValidationError):
        validate_content(path, "x.svg")


def test_validate_svg_entity_rejected(tmp_path):
    path = tmp_path / "x.svg"
    path.write_text(
        '<!DOCTYPE svg [<!ENTITY a "x">]>'
        '<svg xmlns="http://www.w3.org/2000/svg">&a;</svg>',
        encoding="utf-8",
    )
    with pytest.raises(ContentValidationError):
        validate_content(path, "x.svg")


def test_validate_svg_root_not_svg_rejected(tmp_path):
    path = tmp_path / "x.svg"
    path.write_text(
        '<html xmlns="http://www.w3.org/1999/xhtml"/>',
        encoding="utf-8",
    )
    with pytest.raises(ContentValidationError):
        validate_content(path, "x.svg")


def test_validate_svg_not_xml_rejected(tmp_path):
    path = tmp_path / "x.svg"
    path.write_text("not xml at all", encoding="utf-8")
    with pytest.raises(ContentValidationError):
        validate_content(path, "x.svg")
