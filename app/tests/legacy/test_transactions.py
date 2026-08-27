import pytest

from icon_library.config import build_paths
from icon_library.transactions import transaction


def test_transaction_commits(tmp_path):
    paths = build_paths(config_dir=tmp_path / "config", icons_dir=tmp_path / "icons")
    with transaction(paths) as conn:
        assert conn.execute("PRAGMA foreign_keys").fetchone()[0] == 1


def test_transaction_rolls_back_and_reraises(tmp_path):
    paths = build_paths(config_dir=tmp_path / "config", icons_dir=tmp_path / "icons")
    with pytest.raises(RuntimeError, match="boom"):
        with transaction(paths) as conn:
            assert conn.execute("SELECT 1").fetchone()[0] == 1
            raise RuntimeError("boom")
