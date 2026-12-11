"""A-004：验证 ID 生成、保留 Upload Source ID 与外部 ID 规范化。"""

from icon_library import ids
from icon_library.ids import (
    UPLOAD_SOURCE_ID,
    generate_icon_id,
    generate_library_id,
    generate_source_id,
    is_valid_icon_id,
    is_valid_library_id,
    is_valid_source_id,
    normalize_external_id,
)


def test_generate_library_id_shape():
    value = generate_library_id()
    assert value.startswith("L_")
    assert len(value) == 10
    assert is_valid_library_id(value)


def test_generate_icon_id_shape():
    value = generate_icon_id()
    assert value.startswith("I_")
    assert len(value) == 10
    assert is_valid_icon_id(value)


def test_generate_library_id_avoids_existing():
    value = generate_library_id(["L_00000000"])
    assert value != "L_00000000"


def test_is_valid_library_id():
    assert is_valid_library_id("L_1234abcd")
    assert not is_valid_library_id("l_1234abcd")
    assert not is_valid_library_id("L_1234abc")
    assert not is_valid_library_id("L_1234abcd1")
    assert not is_valid_library_id("L_1234xyz1")
    assert not is_valid_library_id(12345)


def test_is_valid_icon_id():
    assert is_valid_icon_id("I_1234abcd")
    assert not is_valid_icon_id("i_1234abcd")
    assert not is_valid_icon_id("L_1234abcd")
    assert not is_valid_icon_id(None)


def test_upload_source_id_is_valid_and_reserved():
    assert UPLOAD_SOURCE_ID == "S_00000000"
    assert is_valid_source_id(UPLOAD_SOURCE_ID)


def test_generate_source_id_shape_and_excludes_reserved_id():
    value = generate_source_id()
    assert value.startswith("S_")
    assert len(value) == 10
    assert is_valid_source_id(value)
    assert value != UPLOAD_SOURCE_ID


def test_generate_source_id_skips_reserved_id_for_empty_existing_set(monkeypatch):
    generated = iter(["00000000", "1234abcd"])
    monkeypatch.setattr(ids.secrets, "token_hex", lambda _bytes: next(generated))

    assert generate_source_id() == "S_1234abcd"


def test_generate_source_id_skips_reserved_and_existing_ids(monkeypatch):
    generated = iter(["00000000", "11111111", "22222222"])
    monkeypatch.setattr(ids.secrets, "token_hex", lambda _bytes: next(generated))

    assert generate_source_id({"S_11111111"}) == "S_22222222"


def test_normalize_external_id():
    assert normalize_external_id("L_1234ABCD") == "L_1234abcd"
    assert normalize_external_id("i_1234ABCD") == "I_1234abcd"
    assert normalize_external_id("s_1234ABCD") == "S_1234abcd"
    assert normalize_external_id(UPLOAD_SOURCE_ID.lower()) == UPLOAD_SOURCE_ID
    assert normalize_external_id("x_1234abcd") is None
    assert normalize_external_id("L_1234abc") is None
    assert normalize_external_id(123) is None
