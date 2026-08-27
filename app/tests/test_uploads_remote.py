"""A-003 Characterization Test：uploads/remote.py 名称建议基础行为。"""

import pytest

from icon_library import errors
from icon_library.uploads import remote


def test_suggested_icon_filename_from_path():
    name = remote.suggested_icon_filename(
        "https://example.com/icons/favicon.png", "filename"
    )
    assert name == "favicon.png"


def test_suggested_icon_filename_site_ip():
    name = remote.suggested_icon_filename("https://1.2.3.4/icon.svg", "site")
    assert name == "1-2-3-4.svg"


def test_suggested_icon_filename_rejects_invalid_source():
    with pytest.raises(errors.ApiError) as exc:
        remote.suggested_icon_filename("https://example.com/a.png", "bad")
    assert exc.value.status_code == 400
    assert exc.value.code == "invalid_source"
