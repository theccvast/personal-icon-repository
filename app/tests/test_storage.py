"""C-003：验证 Icon Bucket 计算函数。"""

import pytest

from icon_library.icons.storage import BUCKET_COUNT, bucket_for, formal_path
from icon_library.ids import generate_icon_id


def test_bucket_takes_first_hex_char():
    assert bucket_for("I_1a2b3c4d") == "1"
    assert bucket_for("I_fedcba90") == "f"
    assert bucket_for("I_01234567") == "0"
    assert bucket_for("I_a82f19c3") == "a"


def test_bucket_deterministic():
    assert bucket_for("I_1a2b3c4d") == bucket_for("I_1a2b3c4d")


def test_bucket_value_in_range():
    for icon_id in ["I_01234567", "I_89abcdef", "I_fedcba90"]:
        assert bucket_for(icon_id) in "0123456789abcdef"


def test_bucket_count_is_16():
    assert BUCKET_COUNT == 16


def test_bucket_distribution_not_single():
    buckets = {bucket_for(generate_icon_id()) for _ in range(1000)}
    assert len(buckets) > 1


@pytest.mark.parametrize("bad", ["", "no_prefix", "I_xyz", "I_*0000000", None])
def test_bucket_rejects_invalid(bad):
    with pytest.raises(ValueError):
        bucket_for(bad)


def test_formal_path_builds_object_path(app_paths):
    record = {"icon_id": "I_1a2b3c4d", "filename": "a.png"}
    assert formal_path(app_paths, record) == app_paths.objects_dir / "1" / "a.png"


def test_formal_path_deterministic(app_paths):
    record = {"icon_id": "I_fedcba90", "filename": "logo.svg"}
    assert formal_path(app_paths, record) == formal_path(app_paths, record)


def test_formal_path_requires_icon_id_and_filename(app_paths):
    with pytest.raises(KeyError):
        formal_path(app_paths, {"filename": "a.png"})
    with pytest.raises(KeyError):
        formal_path(app_paths, {"icon_id": "I_1a2b3c4d"})
