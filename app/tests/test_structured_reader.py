"""L-007：Structured Reader（Known Mapping / Generic Field Dictionary / 确认规则）。"""

from icon_library import structured_reader
from icon_library.structured_reader import (
    METADATA_FILENAMES,
    read_document,
    read_record,
    register_known_mapping,
)


def test_metadata_filename_whitelist():
    assert structured_reader.is_metadata_filename("icons/catalog.json") is True
    assert structured_reader.is_metadata_filename("metadata.json") is True
    assert structured_reader.is_metadata_filename("icons/data.txt") is False
    assert structured_reader.is_metadata_filename("icons/random.json") is False


def test_known_mapping_registry_empty_and_registrable():
    assert structured_reader.KNOWN_SOURCE_MAPPINGS == {}
    register_known_mapping("github", "icons/catalog.json", lambda record: [record])
    assert ("github", "icons/catalog.json") in structured_reader.KNOWN_SOURCE_MAPPINGS
    structured_reader.KNOWN_SOURCE_MAPPINGS.clear()


def test_record_with_format_field():
    icon = read_record({"name": "github", "format": "svg", "category": "brand"})
    assert icon is not None
    assert icon.display_name == "github"
    assert icon.format == "svg"
    assert icon.categories == ["brand"]


def test_record_with_path_field():
    icon = read_record({"name": "gitlab", "file": "icons/gitlab.svg"})
    assert icon is not None
    assert icon.display_name == "gitlab"
    assert icon.path == "icons/gitlab.svg"
    assert icon.format == "svg"


def test_record_with_url_field():
    icon = read_record({"name": "x", "url": "https://example.com/a.png"})
    assert icon is not None
    assert icon.url == "https://example.com/a.png"
    assert icon.format == "png"


def test_record_without_icon_evidence_skipped():
    assert read_record({"name": "github"}) is None
    assert read_record({"name": "github", "description": "logo"}) is None
    assert read_record({"author": "x", "name": "github"}) is None


def test_no_global_scan_of_arbitrary_keys():
    # 无关键里出现 name/url，但没有扩展名证据 → 不当作图标
    record = {"author": {"name": "x"}, "homepage": "https://example.com/github", "name": "github"}
    assert read_record(record) is None


def test_aliases_tags_keywords_parsed():
    icon = read_record(
        {
            "name": "github",
            "format": "svg",
            "aliases": ["gh", "octocat"],
            "tags": ["brand", "dev"],
            "keywords": "git",
        }
    )
    assert icon.aliases == ["gh", "octocat"]
    assert icon.tags == ["brand", "dev", "git"]


def test_variant_fields():
    icon = read_record({"name": "logo", "format": "svg", "light": "logo-light.svg", "dark": "logo-dark.svg"})
    assert icon.variant == "logo-light.svg"


def test_list_document():
    icons = read_document(
        [
            {"name": "github", "format": "svg"},
            {"name": "notes"},
            "not-a-dict",
            {"name": "gitlab", "format": "svg"},
        ]
    )
    assert [icon.display_name for icon in icons] == ["github", "gitlab"]


def test_dict_document_single_record():
    icons = read_document({"name": "github", "format": "svg"})
    assert len(icons) == 1
    assert icons[0].display_name == "github"


def test_dict_document_collection_key():
    icons = read_document(
        {"icons": [{"name": "a", "format": "svg"}, {"name": "b", "format": "svg"}], "total": 2}
    )
    assert [icon.display_name for icon in icons] == ["a", "b"]


def test_dict_document_unknown_keys_not_scanned():
    assert read_document({"foo": [{"name": "x", "format": "svg"}]}) == []


def test_non_json_type_returns_empty():
    assert read_document("plain text") == []
    assert read_document(42) == []


def test_format_normalization():
    icon = read_record({"name": "x", "extension": ".SVG"})
    assert icon is not None
    assert icon.format == "svg"
