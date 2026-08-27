import threading
import time

import pytest
from PIL import Image

from icon_library import thumbnails
from icon_library.config import build_paths

from .support import gif_bytes, ico_bytes, png_bytes, svg_bytes, write_upload_file


def make_paths(tmp_path):
    return build_paths(config_dir=tmp_path / "config", icons_dir=tmp_path / "icons")


def test_thumbnail_path_derivation(tmp_path):
    paths = make_paths(tmp_path)
    assert thumbnails.thumbnail_path(paths, "I_82bd10ef") == (
        paths.thumbnails_dir / "I_82bd10ef.webp"
    )


def test_generate_png_thumbnail_scaled_and_webp(tmp_path):
    paths = make_paths(tmp_path)
    source = write_upload_file(
        paths, "wide.png", png_bytes(size=(400, 200), color=(32, 96, 160, 128))
    )
    assert thumbnails.generate_thumbnail(paths, "I_82bd10ef", source)
    target = thumbnails.thumbnail_path(paths, "I_82bd10ef")
    assert target.is_file()
    with Image.open(target) as image:
        assert image.format == "WEBP"
        assert image.size == (256, 128)
        assert image.mode == "RGBA"


def test_generate_gif_uses_first_frame(tmp_path):
    paths = make_paths(tmp_path)
    source = write_upload_file(paths, "anim.gif", gif_bytes())
    assert thumbnails.generate_thumbnail(paths, "I_gif00001", source)
    with Image.open(thumbnails.thumbnail_path(paths, "I_gif00001")) as image:
        assert image.size == (64, 32)


def test_generate_ico_uses_largest_size(tmp_path):
    paths = make_paths(tmp_path)
    source = write_upload_file(paths, "app.ico", ico_bytes())
    assert thumbnails.generate_thumbnail(paths, "I_ico00001", source)
    with Image.open(thumbnails.thumbnail_path(paths, "I_ico00001")) as image:
        assert image.size == (48, 48)


@pytest.mark.skipif(
    not thumbnails.cairosvg_available(), reason="宿主缺少 libcairo，SVG 栅格化在 Docker 验证"
)
def test_generate_svg_thumbnail(tmp_path):
    paths = make_paths(tmp_path)
    source = write_upload_file(paths, "icon.svg", svg_bytes(width=512, height=256))
    assert thumbnails.generate_thumbnail(paths, "I_svg00001", source)
    with Image.open(thumbnails.thumbnail_path(paths, "I_svg00001")) as image:
        assert image.size == (256, 128)


def test_generate_failure_returns_false(tmp_path):
    paths = make_paths(tmp_path)
    assert not thumbnails.generate_thumbnail(paths, "I_missing", tmp_path / "nope.png")


def test_remove_thumbnail(tmp_path):
    paths = make_paths(tmp_path)
    source = write_upload_file(paths, "a.png", png_bytes())
    assert thumbnails.generate_thumbnail(paths, "I_82bd10ef", source)
    thumbnails.remove_thumbnail(paths, "I_82bd10ef")
    assert not thumbnails.thumbnail_path(paths, "I_82bd10ef").exists()


def test_placeholder_svg_defined():
    assert thumbnails.PLACEHOLDER_SVG.startswith(b"<svg")


def test_request_rebuild_generates_thumbnail(tmp_path):
    paths = make_paths(tmp_path)
    source = write_upload_file(paths, "a.png", png_bytes(size=(64, 64)))
    thumbnails.request_rebuild(paths, "I_rebuild1", str(source))
    target = thumbnails.thumbnail_path(paths, "I_rebuild1")
    for _ in range(50):
        if target.is_file():
            break
        time.sleep(0.05)
    assert target.is_file()


def test_worker_retries_up_to_max_attempts(tmp_path, monkeypatch):
    paths = make_paths(tmp_path)
    attempts = []
    done = threading.Event()

    def fake_generate(_paths, icon_id, _source):
        attempts.append(icon_id)
        if len(attempts) >= thumbnails.MAX_ATTEMPTS:
            done.set()
        return False

    monkeypatch.setattr(thumbnails, "generate_thumbnail", fake_generate)
    monkeypatch.setattr(thumbnails.time, "sleep", lambda _seconds: None)
    thumbnails.request_rebuild(paths, "I_retry01", str(tmp_path / "missing.png"))
    assert done.wait(2)
    assert len(attempts) == thumbnails.MAX_ATTEMPTS
