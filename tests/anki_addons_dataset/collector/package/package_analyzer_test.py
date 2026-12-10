from pathlib import Path
from zipfile import ZipFile

import pytest

from anki_addons_dataset.collector.package.package_analysis import PackageAnalysis
from anki_addons_dataset.collector.package.package_analyzer import PackageAnalyzer
from anki_addons_dataset.collector.package.package_client import PackageError
from anki_addons_dataset.common.data_types import LanguageName, PackageLicenseSource, SpdxLicense

__PYTHON: bytes = (b'import os\nimport sys\n\n\ndef main():\n    for path in sys.argv[1:]:\n'
                   b'        print(os.path.getsize(path))\n\n\nif __name__ == "__main__":\n    main()\n')
__JAVASCRIPT: bytes = (b'function add(a, b) {\n    return a + b;\n}\n\n'
                       b'document.addEventListener("DOMContentLoaded", () => {\n    console.log(add(1, 2));\n});\n')
__CSS: bytes = (b'body {\n    margin: 0;\n    font-family: sans-serif;\n}\n\n'
                b'.card {\n    color: #333;\n    padding: 4px 8px;\n}\n')
__XML: bytes = (b'<?xml version="1.0" encoding="UTF-8"?>\n<notes>\n  <note id="1">\n    <front>Hello</front>\n'
                b'    <back>World</back>\n  </note>\n  <note id="2">\n    <front>Cat</front>\n    <back>Dog</back>\n'
                b'  </note>\n</notes>\n')
__CSPROJ: bytes = (b'<Project Sdk="Microsoft.NET.Sdk">\n\n  <PropertyGroup>\n    <OutputType>Exe</OutputType>\n'
                   b'    <TargetFramework>net8.0</TargetFramework>\n    <Nullable>enable</Nullable>\n'
                   b'  </PropertyGroup>\n\n  <ItemGroup>\n'
                   b'    <PackageReference Include="Newtonsoft.Json" Version="13.0.3" />\n'
                   b'  </ItemGroup>\n\n</Project>\n')
__MIT: bytes = (b'MIT License\n\nCopyright (c) 2026 Author\n\n'
               b'Permission is hereby granted, free of charge, to any person obtaining a copy\n')
__AGPL_HEADER: bytes = b'# License: GNU AGPL, version 3 or later; http://www.gnu.org/licenses/agpl.html\nimport aqt\n'
__GPL_HEADER: bytes = b'# SPDX-License-Identifier: GPL-3.0-or-later\nimport aqt\n'
__MARKDOWN: bytes = (b'# My addon\n\nThis addon adds a button to the reviewer.\n\n## Usage\n\n'
                     b'Press the button and enjoy your reviews.\n')


@pytest.fixture
def analyzer() -> PackageAnalyzer:
    return PackageAnalyzer()


def __package(tmp_path: Path, entries: dict[str, bytes]) -> Path:
    package_file: Path = tmp_path / "package.ankiaddon"
    package_file.parent.mkdir(parents=True, exist_ok=True)
    with ZipFile(package_file, "w") as archive:
        for name, content in entries.items():
            archive.writestr(name, content)
    return package_file


def test_analyze_counts_files_and_python_lines(analyzer: PackageAnalyzer, tmp_path: Path):
    package_file: Path = __package(tmp_path, {
        "__init__.py": b"import aqt\nprint(1)",
        "sub/module.py": b"a = 1\r\nb = 2\r\nc = 3\r\n",
        "web/style.css": b"body {}",
    })

    analysis: PackageAnalysis = analyzer.analyze(package_file)

    assert analysis == PackageAnalysis(None, None, 3, 47, 2, 5, ["__init__.py", "sub/module.py", "web/style.css"],
                                       {LanguageName("Python"): 19}, None, None, None)


def test_analyze_reads_manifest_and_config_at_the_root(analyzer: PackageAnalyzer, tmp_path: Path):
    package_file: Path = __package(tmp_path, {
        "manifest.json": b'\xef\xbb\xbf{"name": "Addon"}',
        "config.json": '{"café": 1}'.encode(),
        "sub/manifest.json": b"{}",
    })

    analysis: PackageAnalysis = analyzer.analyze(package_file)

    assert analysis.manifest_json == '{"name": "Addon"}'
    assert analysis.config_json == '{"café": 1}'


def test_analyze_keeps_metadata_that_is_not_valid_text(analyzer: PackageAnalyzer, tmp_path: Path):
    package_file: Path = __package(tmp_path, {"config.json": b'{"a": "\xff"}'})

    assert analyzer.analyze(package_file).config_json == '{"a": "�"}'


def test_analyze_excludes_macos_junk(analyzer: PackageAnalyzer, tmp_path: Path):
    package_file: Path = __package(tmp_path, {
        "__init__.py": b"a = 1\n",
        "__MACOSX/.___init__.py": b"\x00\x05junk\n",
        "__MACOSX/manifest.json": b"{}",
        "sub/._module.py": b"\x00\x05junk\n",
    })

    analysis: PackageAnalysis = analyzer.analyze(package_file)

    assert analysis == PackageAnalysis(None, None, 1, 6, 1, 1, ["__init__.py"], {}, None, None, None)


def test_analyze_skips_directory_entries(analyzer: PackageAnalyzer, tmp_path: Path):
    package_file: Path = __package(tmp_path, {"sub/": b"", "sub/module.py": b"a = 1\n"})

    assert analyzer.analyze(package_file).files == ["sub/module.py"]


def test_analyze_ignores_metadata_over_the_limit(analyzer: PackageAnalyzer, tmp_path: Path):
    package_file: Path = __package(tmp_path, {"config.json": b"x" * 64_001, "manifest.json": b"x" * 64_000})

    analysis: PackageAnalysis = analyzer.analyze(package_file)

    assert analysis.config_json is None
    assert analysis.manifest_json == "x" * 64_000


def test_analyze_counts_a_python_file_over_the_limit_without_reading_it(analyzer: PackageAnalyzer, tmp_path: Path):
    package_file: Path = __package(tmp_path, {"big.py": b"\n" * 5_000_001, "small.py": b"a = 1\n"})

    analysis: PackageAnalysis = analyzer.analyze(package_file)

    assert analysis.python_file_count == 2
    assert analysis.python_lines == 1
    assert analysis.uncompressed_bytes == 5_000_007


def test_analyze_raises_on_a_corrupt_package(analyzer: PackageAnalyzer, tmp_path: Path):
    package_file: Path = tmp_path / "package.ankiaddon"
    package_file.write_bytes(b"not a zip")

    with pytest.raises(PackageError, match="BadZipFile"):
        analyzer.analyze(package_file)


def test_analyze_detects_languages_by_content(analyzer: PackageAnalyzer, tmp_path: Path):
    package_file: Path = __package(tmp_path, {
        "__init__.py": __PYTHON,
        "web/script.txt": __JAVASCRIPT,
        "web/style.css": __CSS,
        "web/more.css": __CSS,
    })

    analysis: PackageAnalysis = analyzer.analyze(package_file)

    assert analysis.language_bytes == {LanguageName("CSS"): 206, LanguageName("Python"): 142,
                                       LanguageName("JavaScript"): 128}


def test_analyze_sums_the_labels_that_share_a_language_name(analyzer: PackageAnalyzer, tmp_path: Path):
    package_file: Path = __package(tmp_path, {"notes.xml": __XML, "App.csproj": __CSPROJ})

    assert analyzer.analyze(package_file).language_bytes == {LanguageName("XML"): 493}


def test_analyze_does_not_count_files_outside_the_code_group(analyzer: PackageAnalyzer, tmp_path: Path):
    package_file: Path = __package(tmp_path, {
        "README.md": __MARKDOWN,
        "icon.png": b"\x89PNG\r\n\x1a\n" + bytes(range(256)) * 4,
        "empty.py": b"",
        "tiny.py": b"a = 1\n",
    })

    assert analyzer.analyze(package_file).language_bytes == {}


def test_analyze_does_not_detect_languages_of_macos_junk(analyzer: PackageAnalyzer, tmp_path: Path):
    package_file: Path = __package(tmp_path, {"__MACOSX/.___init__.py": __PYTHON, "sub/._module.py": __PYTHON})

    assert analyzer.analyze(package_file).language_bytes == {}


def test_analyze_does_not_detect_the_language_of_a_file_over_the_limit(analyzer: PackageAnalyzer, tmp_path: Path):
    package_file: Path = __package(tmp_path, {"big.py": __PYTHON * 40_000, "small.py": __PYTHON})

    assert analyzer.analyze(package_file).language_bytes == {LanguageName("Python"): 142}


def test_analyze_reuses_the_analysis_of_a_package_with_the_same_name(analyzer: PackageAnalyzer, tmp_path: Path):
    first_file: Path = __package(tmp_path / "first", {"__init__.py": __PYTHON})
    second_file: Path = __package(tmp_path / "second", {"__init__.py": __PYTHON})
    second_file.write_bytes(b"not a zip")

    first_analysis: PackageAnalysis = analyzer.analyze(first_file)

    assert analyzer.analyze(second_file) == first_analysis


def test_analyze_raises_on_an_encrypted_package(analyzer: PackageAnalyzer, tmp_path: Path):
    package_file: Path = __package(tmp_path, {"__init__.py": b"a = 1\n"})
    content: bytearray = bytearray(package_file.read_bytes())
    for signature, flag_offset in ((b"PK\x03\x04", 6), (b"PK\x01\x02", 8)):
        content[content.index(signature) + flag_offset] |= 0x1
    package_file.write_bytes(bytes(content))

    with pytest.raises(PackageError, match="encrypted"):
        analyzer.analyze(package_file)


def test_analyze_reads_the_license_file_at_the_root(analyzer: PackageAnalyzer, tmp_path: Path):
    package_file: Path = __package(tmp_path, {"LICENSE.txt": __MIT, "__init__.py": __AGPL_HEADER})

    analysis: PackageAnalysis = analyzer.analyze(package_file)

    assert (analysis.license, analysis.license_source, analysis.license_file) == \
           (SpdxLicense("MIT"), PackageLicenseSource.FILE, "LICENSE.txt")


def test_analyze_ignores_license_files_outside_the_root_and_of_third_parties(analyzer: PackageAnalyzer,
                                                                             tmp_path: Path):
    package_file: Path = __package(tmp_path, {"LICENSE-THIRD-PARTY.md": __MIT, "vendor/lib/LICENSE": __MIT})

    analysis: PackageAnalysis = analyzer.analyze(package_file)

    assert (analysis.license, analysis.license_source, analysis.license_file) == (None, None, None)


def test_analyze_takes_the_license_of_most_root_python_headers(analyzer: PackageAnalyzer, tmp_path: Path):
    package_file: Path = __package(tmp_path, {
        "__init__.py": __AGPL_HEADER,
        "config.py": __AGPL_HEADER,
        "six.py": __GPL_HEADER,
        "vendor/one.py": __GPL_HEADER,
        "vendor/two.py": __GPL_HEADER,
    })

    analysis: PackageAnalysis = analyzer.analyze(package_file)

    assert (analysis.license, analysis.license_source, analysis.license_file) == \
           (SpdxLicense("AGPL-3.0"), PackageLicenseSource.HEADER, None)


def test_analyze_gives_no_license_when_the_headers_tie(analyzer: PackageAnalyzer, tmp_path: Path):
    package_file: Path = __package(tmp_path, {"__init__.py": __AGPL_HEADER, "six.py": __GPL_HEADER})

    assert analyzer.analyze(package_file).license is None


def test_analyze_keeps_an_unrecognized_license_file_and_falls_back_to_the_headers(analyzer: PackageAnalyzer,
                                                                                tmp_path: Path):
    package_file: Path = __package(tmp_path, {"LICENSE": b"All rights reserved.\n", "__init__.py": __GPL_HEADER})

    analysis: PackageAnalysis = analyzer.analyze(package_file)

    assert (analysis.license, analysis.license_source, analysis.license_file) == \
           (SpdxLicense("GPL-3.0"), PackageLicenseSource.HEADER, "LICENSE")


def test_analyze_reuses_the_analyses_of_an_earlier_run(tmp_path: Path):
    cache_dir: Path = tmp_path / "cache"
    package_file: Path = __package(tmp_path / "packages", {"__init__.py": __PYTHON, "LICENSE": __MIT})
    first_run: PackageAnalyzer = PackageAnalyzer(cache_dir)
    analysis: PackageAnalysis = first_run.analyze(package_file)
    package_file.unlink()

    second_run: PackageAnalyzer = PackageAnalyzer(cache_dir)

    assert second_run.analyze(package_file) == analysis
    assert (first_run.analyzed_count(), second_run.analyzed_count()) == (1, 0)
