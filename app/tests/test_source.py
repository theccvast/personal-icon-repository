"""A-002：验证 Source Identity 与 Provider Configuration 的表约束。"""

import sqlite3

import pytest

from icon_library import db, schema


def _insert(
    conn,
    *,
    source_id="S_aaaaaaaa",
    name="test",
    source_type="git",
    provider_type="github",
    enabled=1,
    builtin=0,
    config="{}",
    identity_key=None,
    identity_locator="{}",
):
    conn.execute(
        "INSERT INTO source "
        "(source_id, name, source_type, provider_type, enabled, builtin, config, "
        "identity_key, identity_locator) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
        (
            source_id,
            name,
            source_type,
            provider_type,
            enabled,
            builtin,
            config,
            identity_key if identity_key is not None else f"test:{source_id}",
            identity_locator,
        ),
    )


@pytest.fixture
def source_conn(app_paths):
    schema.initialize(app_paths)
    conn = db.connect(app_paths)
    try:
        yield conn
    finally:
        conn.close()


def test_valid_git_source(source_conn):
    _insert(source_conn)
    source_conn.commit()
    row = source_conn.execute("SELECT * FROM source").fetchone()
    assert row["source_type"] == "git"
    assert row["provider_type"] == "github"
    assert row["enabled"] == 1
    assert row["builtin"] == 0
    assert row["config"] == "{}"
    assert row["identity_key"] == "test:S_aaaaaaaa"
    assert row["identity_locator"] == "{}"


@pytest.mark.parametrize(
    ("source_id", "source_type", "provider_type"),
    [
        ("S_bbbbbbbb", "api", "iconify"),
        ("S_cccccccc", "resolver", "url_icon_resolver"),
    ],
)
def test_valid_remote_source_types(source_conn, source_id, source_type, provider_type):
    _insert(
        source_conn,
        source_id=source_id,
        source_type=source_type,
        provider_type=provider_type,
    )
    source_conn.commit()
    row = source_conn.execute(
        "SELECT source_type, provider_type FROM source WHERE source_id = ?",
        (source_id,),
    ).fetchone()
    assert tuple(row) == (source_type, provider_type)


def test_valid_upload_source_without_provider_configuration(source_conn):
    _insert(
        source_conn,
        source_id="S_00000000",
        name="Upload",
        source_type="upload",
        provider_type=None,
        enabled=None,
        builtin=1,
        config=None,
        identity_key="upload",
        identity_locator='{"kind":"upload"}',
    )
    source_conn.commit()
    row = source_conn.execute(
        "SELECT * FROM source WHERE source_id = 'S_00000000'"
    ).fetchone()
    assert row["source_type"] == "upload"
    assert row["provider_type"] is None
    assert row["enabled"] is None
    assert row["config"] is None
    assert row["builtin"] == 1


def test_valid_remote_source_after_provider_configuration_removed(source_conn):
    _insert(
        source_conn,
        source_id="S_bbbbbbbb",
        provider_type="github",
        enabled=None,
        config=None,
        identity_key="github:https://github.com/example/repo",
        identity_locator='{"repository_url":"https://github.com/example/repo","ref":"main"}',
    )
    source_conn.commit()
    row = source_conn.execute(
        "SELECT provider_type, enabled, config, identity_key, identity_locator "
        "FROM source WHERE source_id = 'S_bbbbbbbb'"
    ).fetchone()
    assert row["provider_type"] == "github"
    assert row["enabled"] is None
    assert row["config"] is None
    assert row["identity_key"] == "github:https://github.com/example/repo"
    assert row["identity_locator"].startswith("{")
    

def test_duplicate_source_id_rejected(source_conn):
    _insert(source_conn)
    source_conn.commit()
    with pytest.raises(sqlite3.IntegrityError):
        _insert(source_conn, name="other", identity_key="another-identity")


def test_duplicate_identity_key_rejected(source_conn):
    _insert(source_conn, identity_key="same-identity")
    source_conn.commit()
    with pytest.raises(sqlite3.IntegrityError):
        _insert(source_conn, source_id="S_bbbbbbbb", identity_key="same-identity")


def test_duplicate_source_names_are_allowed(source_conn):
    _insert(source_conn, name="same name")
    _insert(
        source_conn,
        source_id="S_bbbbbbbb",
        name="same name",
        identity_key="another-identity",
    )
    source_conn.commit()
    assert source_conn.execute("SELECT count(*) FROM source").fetchone()[0] == 2


def test_invalid_source_id_rejected(source_conn):
    with pytest.raises(sqlite3.IntegrityError):
        _insert(source_conn, source_id="invalid")


def test_invalid_source_type_rejected(source_conn):
    with pytest.raises(sqlite3.IntegrityError):
        _insert(source_conn, source_type="file")


def test_empty_name_rejected(source_conn):
    with pytest.raises(sqlite3.IntegrityError):
        _insert(source_conn, name="")


@pytest.mark.parametrize("provider_type", [None, ""])
def test_remote_source_requires_nonempty_provider_type(source_conn, provider_type):
    with pytest.raises(sqlite3.IntegrityError):
        _insert(source_conn, provider_type=provider_type)


@pytest.mark.parametrize("enabled", [2, -1])
def test_enabled_non_01_rejected(source_conn, enabled):
    with pytest.raises(sqlite3.IntegrityError):
        _insert(source_conn, enabled=enabled)


def test_builtin_non_01_rejected(source_conn):
    with pytest.raises(sqlite3.IntegrityError):
        _insert(source_conn, builtin=2)


def test_config_default_empty_object(source_conn):
    source_conn.execute(
        "INSERT INTO source "
        "(source_id, name, source_type, provider_type, builtin, identity_key, identity_locator) "
        "VALUES (?, ?, ?, ?, ?, ?, ?)",
        ("S_cccccccc", "default", "git", "github", 0, "default-git", "{}"),
    )
    source_conn.commit()
    row = source_conn.execute(
        "SELECT config, enabled FROM source WHERE source_id = 'S_cccccccc'"
    ).fetchone()
    assert row["config"] == "{}"
    assert row["enabled"] == 1


def test_config_is_opaque_text_at_schema_level(source_conn):
    _insert(source_conn, config='{"repo": "https://example.com/a.git"}')
    _insert(
        source_conn,
        source_id="S_dddddddd",
        config="not-json-at-all",
    )
    source_conn.commit()
    values = {row["config"] for row in source_conn.execute("SELECT config FROM source")}
    assert values == {'{"repo": "https://example.com/a.git"}', "not-json-at-all"}


@pytest.mark.parametrize(
    ("source_type", "provider_type", "enabled", "builtin", "config"),
    [
        ("upload", None, 1, 1, "{}"),
        ("upload", "github", None, 1, None),
        ("upload", None, None, 0, None),
        ("git", None, 1, 0, "{}"),
        ("git", "", 1, 0, "{}"),
        ("git", "github", None, 0, "{}"),
        ("git", "github", 1, 0, None),
        ("git", "github", 2, 0, "{}"),
    ],
)
def test_illegal_source_configuration_combinations_rejected(
    source_conn, source_type, provider_type, enabled, builtin, config
):
    with pytest.raises(sqlite3.IntegrityError):
        _insert(
            source_conn,
            source_type=source_type,
            provider_type=provider_type,
            enabled=enabled,
            builtin=builtin,
            config=config,
        )


@pytest.mark.parametrize("identity_key", ["", "   "])
def test_identity_key_must_not_be_empty(source_conn, identity_key):
    with pytest.raises(sqlite3.IntegrityError):
        _insert(source_conn, identity_key=identity_key)


@pytest.mark.parametrize(
    "identity_locator",
    ["not-json", "[]", '"string"', "null", "1", "true"],
)
def test_identity_locator_must_be_a_valid_json_object(source_conn, identity_locator):
    with pytest.raises(sqlite3.IntegrityError):
        _insert(source_conn, identity_locator=identity_locator)


def test_identity_key_and_locator_are_required(source_conn):
    with pytest.raises(sqlite3.IntegrityError):
        source_conn.execute(
            "INSERT INTO source (source_id, name, source_type, provider_type) "
            "VALUES ('S_eeeeeeee', 'missing identity', 'git', 'github')"
        )
