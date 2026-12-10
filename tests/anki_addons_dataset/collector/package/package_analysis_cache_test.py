from pathlib import Path

from anki_addons_dataset.collector.package.package_analysis import PackageAnalysis
from anki_addons_dataset.collector.package.package_analysis_cache import PackageAnalysisCache
from anki_addons_dataset.common.data_types import LanguageName, PackageLicenseSource, SpdxLicense

__FULL: PackageAnalysis = PackageAnalysis('{"name": "Addon"}', '{"key": 1}', 3, 120, 2, 40,
                                          ["LICENSE", "__init__.py", "web/style.css"],
                                          {LanguageName("Python"): 100, LanguageName("CSS"): 20},
                                          SpdxLicense("MIT"), PackageLicenseSource.FILE, "LICENSE")
__EMPTY: PackageAnalysis = PackageAnalysis(None, None, 0, 0, 0, 0, [], {}, None, None, None)


def test_load_returns_the_analyses_put_before(tmp_path: Path):
    cache: PackageAnalysisCache = PackageAnalysisCache(tmp_path, "abc")
    cache.put("full.ankiaddon", __FULL)
    cache.put("empty.ankiaddon", __EMPTY)

    analyses: dict[str, PackageAnalysis] = PackageAnalysisCache(tmp_path, "abc").load()

    assert analyses == {"full.ankiaddon": __FULL, "empty.ankiaddon": __EMPTY}
    assert list(analyses["full.ankiaddon"].language_bytes) == [LanguageName("Python"), LanguageName("CSS")]
    assert analyses["full.ankiaddon"].license_source is PackageLicenseSource.FILE


def test_load_without_a_cache_file(tmp_path: Path):
    assert PackageAnalysisCache(tmp_path / "missing", "abc").load() == {}


def test_load_deletes_the_cache_of_another_fingerprint(tmp_path: Path):
    PackageAnalysisCache(tmp_path, "old").put("full.ankiaddon", __FULL)

    analyses: dict[str, PackageAnalysis] = PackageAnalysisCache(tmp_path, "new").load()

    assert analyses == {}
    assert list(tmp_path.iterdir()) == []


def test_load_skips_an_unreadable_line(tmp_path: Path):
    cache: PackageAnalysisCache = PackageAnalysisCache(tmp_path, "abc")
    cache.put("full.ankiaddon", __FULL)
    with (tmp_path / "package-analysis-abc.jsonl").open("a", encoding="utf-8") as cache_file:
        cache_file.write('{"file_name": "truncated.ankiaddon", "analys\n')
    cache.put("empty.ankiaddon", __EMPTY)

    assert PackageAnalysisCache(tmp_path, "abc").load() == {"full.ankiaddon": __FULL, "empty.ankiaddon": __EMPTY}
