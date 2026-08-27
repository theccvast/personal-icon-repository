"""A-003 Characterization Test：ids.py 纯 ID 工具。"""

from icon_library.ids import (
    generate_icon_id,
    generate_library_id,
    is_valid_icon_id,
    is_valid_library_id,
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


def test_normalize_external_id():
    assert normalize_external_id("L_1234ABCD") == "L_1234abcd"
    assert normalize_external_id("i_1234ABCD") == "I_1234abcd"
    assert normalize_external_id("x_1234abcd") is None
    assert normalize_external_id("L_1234abc") is None
    assert normalize_external_id(123) is None
