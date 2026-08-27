"""A-003 Characterization Test：thumbnails.py 纯缩略图行为。"""

from PIL import Image

from icon_library import thumbnails


def test_thumbnail_path(app_paths):
    assert thumbnails.thumbnail_path(app_paths, "I_1234abcd") == (
        app_paths.thumbnails_dir / "I_1234abcd.webp"
    )


def test_constants():
    assert thumbnails.THUMBNAIL_MAX_EDGE == 256
    assert thumbnails.SVG_RENDER_CAP == 1024
    assert thumbnails.PLACEHOLDER_SVG.startswith(b"<svg")


def test_generate_thumbnail_png(app_paths, tmp_path):
    src = tmp_path / "src.png"
    Image.new("RGBA", (300, 200), (255, 0, 0, 128)).save(src, "PNG")
    target = app_paths.thumbnails_dir / "I_abc.webp"
    assert thumbnails.generate_thumbnail(app_paths, "I_abc", src, target=target) is True
    assert target.is_file()
    with Image.open(target) as image:
        assert image.format == "WEBP"
        assert image.size[0] <= 256
        assert image.size[1] <= 256
        assert image.mode == "RGBA"


def test_generate_thumbnail_missing_source(app_paths, tmp_path):
    missing = tmp_path / "missing.png"
    assert thumbnails.generate_thumbnail(app_paths, "I_x", missing) is False


def test_remove_thumbnail(app_paths):
    target = app_paths.thumbnails_dir / "I_rm.webp"
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_bytes(b"webp")
    thumbnails.remove_thumbnail(app_paths, "I_rm")
    assert not target.exists()


def test_svg_dimensions_width_height(tmp_path):
    svg = tmp_path / "a.svg"
    svg.write_text('<svg xmlns="http://www.w3.org/2000/svg" width="100" height="50"></svg>')
    assert thumbnails._svg_dimensions(svg) == (100.0, 50.0)


def test_svg_dimensions_viewbox(tmp_path):
    svg = tmp_path / "b.svg"
    svg.write_text('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 640 480"></svg>')
    assert thumbnails._svg_dimensions(svg) == (640.0, 480.0)


def test_svg_dimensions_unknown(tmp_path):
    bad = tmp_path / "c.svg"
    bad.write_text("not svg")
    assert thumbnails._svg_dimensions(bad) is None
