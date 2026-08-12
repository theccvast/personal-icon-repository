import hashlib

import pytest

from icon_library.content import (
    CONTENT_TYPES,
    content_type,
    sha256_file,
    validate_content,
)


def test_png_magic_accepts_and_rejects():
    assert validate_content("png", b"\x89PNG\r\n\x1a\n" + b"\x00" * 16)
    assert not validate_content("png", b"not a png at all")


def test_jpeg_magic():
    assert validate_content("jpg", b"\xff\xd8\xff\xe0" + b"\x00" * 16)
    assert not validate_content("jpg", b"\xff\xd8\x00")


def test_webp_magic():
    head = b"RIFF" + (16).to_bytes(4, "little") + b"WEBPVP8 " + b"\x00" * 8
    assert validate_content("webp", head)
    assert not validate_content("webp", b"RIFF" + (16).to_bytes(4, "little") + b"XXXX")


def test_gif_magic_both_versions():
    assert validate_content("gif", b"GIF87a" + b"\x00" * 16)
    assert validate_content("gif", b"GIF89a" + b"\x00" * 16)
    assert not validate_content("gif", b"GIF99a")


def test_ico_magic():
    assert validate_content("ico", b"\x00\x00\x01\x00" + b"\x00" * 16)
    assert not validate_content("ico", b"\x00\x00\x02\x00" + b"\x00" * 16)


def test_avif_magic():
    head = b"\x00\x00\x00\x18ftypavif" + b"\x00" * 20
    assert validate_content("avif", head)
    assert not validate_content("avif", b"\x00\x00\x00\x18ftypmp4" + b"\x00" * 20)


def test_svg_text_check():
    assert validate_content("svg", b'<svg xmlns="http://www.w3.org/2000/svg"></svg>')
    assert validate_content("svg", b'\xef\xbb\xbf<svg width="10"></svg>')
    assert not validate_content("svg", b"<html></html>")
    assert not validate_content("svg", b"plain text")
    assert not validate_content("svg", b"")


def test_unknown_format_rejected():
    assert not validate_content("bmp", b"\x00" * 16)
    assert not validate_content(None, b"\x00" * 16)


def test_sha256_file_matches_hashlib(tmp_path):
    content = b"hello icon"
    target = tmp_path / "a.png"
    target.write_bytes(content)
    assert sha256_file(target) == hashlib.sha256(content).hexdigest()


def test_content_type_mapping():
    assert content_type("svg") == "image/svg+xml"
    assert content_type("jpg") == "image/jpeg"
    assert content_type("ico") == "image/x-icon"
    assert content_type("unknown") == "application/octet-stream"
    assert set(CONTENT_TYPES) == {"svg", "png", "jpg", "webp", "gif", "ico", "avif"}
