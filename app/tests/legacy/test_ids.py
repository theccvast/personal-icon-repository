import re

from icon_library import ids


def test_generate_library_id_format():
    assert re.fullmatch(r"L_[0-9a-f]{8}", ids.generate_library_id())


def test_generate_icon_id_format():
    assert re.fullmatch(r"I_[0-9a-f]{8}", ids.generate_icon_id())


def test_generate_retries_on_conflict(monkeypatch):
    values = iter(["aaaaaaaa", "bbbbbbbb"])
    monkeypatch.setattr(ids.secrets, "token_hex", lambda n: next(values))
    assert ids.generate_icon_id(existing={"I_aaaaaaaa"}) == "I_bbbbbbbb"


def test_generate_uses_distinct_prefixes(monkeypatch):
    monkeypatch.setattr(ids.secrets, "token_hex", lambda n: "12345678")
    assert ids.generate_library_id() == "L_12345678"
    assert ids.generate_icon_id() == "I_12345678"


def test_is_valid_library_id():
    assert ids.is_valid_library_id("L_82bd10ef")
    assert not ids.is_valid_library_id("I_82bd10ef")
    assert not ids.is_valid_library_id("L_82BD10EF")
    assert not ids.is_valid_library_id("L_82bd10e")
    assert not ids.is_valid_library_id("L_82bd10efg")
    assert not ids.is_valid_library_id(123)


def test_is_valid_icon_id():
    assert ids.is_valid_icon_id("I_82bd10ef")
    assert not ids.is_valid_icon_id("L_82bd10ef")
    assert not ids.is_valid_icon_id("I_82bd10ef.svg")


def test_normalize_external_id():
    assert ids.normalize_external_id("I_82bd10ef") == "I_82bd10ef"
    assert ids.normalize_external_id("i_82BD10EF") == "I_82bd10ef"
    assert ids.normalize_external_id("l_a13f9c42") == "L_a13f9c42"
    assert ids.normalize_external_id("I_82bd10ef.svg") is None
    assert ids.normalize_external_id("82bd10ef") is None
    assert ids.normalize_external_id("I_82bd10efg") is None
    assert ids.normalize_external_id(None) is None
