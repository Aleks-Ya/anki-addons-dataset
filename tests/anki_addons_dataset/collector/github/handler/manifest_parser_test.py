import pytest

from anki_addons_dataset.collector.github.handler.manifest_parser import MalformedManifestError, ManifestParser
from anki_addons_dataset.common.data_types import AddonManifest


def test_parse_full_manifest():
    content: str = """{"package":"note_size","name":"Note Size","conflicts":["123","456"],
        "min_point_version":45,"max_point_version":50,"homepage":"https://example.com","mod":1678900000}"""
    assert ManifestParser.parse(content) == AddonManifest(
        package="note_size", name="Note Size", conflicts=["123", "456"], min_point_version=45,
        max_point_version=50, homepage="https://example.com", mod=1678900000)


def test_parse_minimal_manifest():
    assert ManifestParser.parse("""{"package":"x"}""") == AddonManifest(package="x")


def test_parse_none_and_empty():
    assert ManifestParser.parse(None) is None
    assert ManifestParser.parse("") is None


def test_parse_malformed_json_raises():
    with pytest.raises(MalformedManifestError, match="invalid JSON"):
        ManifestParser.parse("{not json")


def test_parse_non_object_returns_none():
    assert ManifestParser.parse("[1, 2, 3]") is None


def test_parse_ignores_non_int_versions():
    manifest: AddonManifest = ManifestParser.parse(
        """{"package":"x","name":"X","min_point_version":"45","mod":"x"}""")
    assert manifest.min_point_version is None
    assert manifest.mod is None


def test_parse_object_package_raises():
    content: str = """{"package":{"name":"Pronounce Symbol Generator","version":"1.0.0",
        "description":"Easily add phonetic symbols to your notes!","author":"omuomuMG"}}"""
    with pytest.raises(MalformedManifestError, match="'package' is not a string"):
        ManifestParser.parse(content)


def test_parse_missing_package_raises():
    with pytest.raises(MalformedManifestError, match="'package' is not a string"):
        ManifestParser.parse("""{"name":"X"}""")


@pytest.mark.parametrize("content", ["""{"package":"x","name":{"a":1}}""", """{"package":"x","homepage":{"a":1}}"""])
def test_parse_non_string_name_or_homepage_raises(content: str):
    with pytest.raises(MalformedManifestError, match="a string field has a non-string value"):
        ManifestParser.parse(content)
