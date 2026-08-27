"""容器内密码重置测试（决策记录第 8 节）。"""

from icon_library import auth, schema
from icon_library.config import build_paths
from icon_library.settings import read_settings
from icon_library.transactions import transaction

from reset_password import DEFAULT_PASSWORD, reset_password


def test_reset_sets_default_password(tmp_path):
    paths = build_paths(
        config_dir=tmp_path / "config", icons_dir=tmp_path / "icons"
    )
    schema.initialize(paths)
    with transaction(paths) as conn:
        conn.execute(
            "UPDATE settings SET auth_password_hash = ? WHERE id = 1",
            (auth.hash_password("old-pass-123"),),
        )

    reset_password(paths)

    stored = read_settings(paths)["auth_password_hash"]
    assert auth.verify_password(DEFAULT_PASSWORD, stored)
    assert not auth.verify_password("old-pass-123", stored)
