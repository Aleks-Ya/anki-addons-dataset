import logging
import os
import shutil
import textwrap
from datetime import date, datetime
from pathlib import Path
from zipfile import ZipFile

import pytest
from seedir import seedir

from anki_addons_dataset.bundle.dataset_bundle import DatasetBundle
from anki_addons_dataset.collector.package.package_list import PackageList
from anki_addons_dataset.collector.scan.scan_cache_index import ScanCacheIndex
from anki_addons_dataset.common.data_types import SnapshotDate, ScriptVersion, PackageScan
from anki_addons_dataset.common.working_dir import WorkingDir, SnapshotDir
from anki_addons_dataset.collector.raw_metadata_collector import RawMetadataCollector


__PACKAGE_NAME: str = f"45-2024-12-01-{'0123456789abcdef' * 4}.ankiaddon"
__NEW_PACKAGE_NAME: str = f"45-2025-01-15-{'fedcba9876543210' * 4}.ankiaddon"


def test_parse_snapshot_date(working_dir: WorkingDir, script_version: ScriptVersion):
    snapshot_date_1: SnapshotDate = SnapshotDate(date.fromisoformat("2025-01-01"))
    snapshot_dir_1: SnapshotDir = working_dir.get_snapshot_dir(snapshot_date_1).create()
    snapshot_dir_1.get_metadata_json().touch()
    raw_metadata_collector_1: RawMetadataCollector = RawMetadataCollector(snapshot_dir_1)
    raw_metadata_collector_1.set_script_version(script_version)

    snapshot_date_2: SnapshotDate = SnapshotDate(date.fromisoformat("2025-01-02"))
    snapshot_dir_2: SnapshotDir = working_dir.get_snapshot_dir(snapshot_date_2).create()
    snapshot_dir_2.get_metadata_json().touch()
    raw_metadata_collector_2: RawMetadataCollector = RawMetadataCollector(snapshot_dir_2)
    raw_metadata_collector_2.set_script_version(script_version)

    assert not working_dir.get_bundle_dir().exists()
    dataset_bundle: DatasetBundle = DatasetBundle(working_dir)
    dataset_bundle.create_bundle()
    tree: str = seedir(working_dir.get_bundle_dir(), printout=False, sort=True)
    assert tree == textwrap.dedent("""\
                                bundle/
                                ├─.fingerprints/
                                │ ├─2025-01-01
                                │ └─2025-01-02
                                ├─.gitattributes
                                ├─README.md
                                ├─history/
                                │ ├─2025-01-01/
                                │ │ ├─metadata.json
                                │ │ ├─raw.zip
                                │ │ └─stage.zip
                                │ └─2025-01-02/
                                │   ├─metadata.json
                                │   ├─raw.zip
                                │   └─stage.zip
                                └─latest/
                                  └─metadata.json""")


def __snapshot_with_package(working_dir: WorkingDir, day: str, package_name: str) -> SnapshotDir:
    snapshot_dir: SnapshotDir = working_dir.get_snapshot_dir(SnapshotDate(date.fromisoformat(day))).create()
    snapshot_dir.get_metadata_json().touch()
    package_file: Path = snapshot_dir.get_package_dir() / "100" / package_name
    package_file.parent.mkdir(parents=True)
    package_file.write_text("package")
    PackageList.write(snapshot_dir)
    return snapshot_dir


def test_raw_zip_holds_package_list_but_no_packages(working_dir: WorkingDir):
    __snapshot_with_package(working_dir, "2025-01-01", __PACKAGE_NAME)

    DatasetBundle(working_dir).create_bundle()

    raw_zip: Path = working_dir.get_bundle_dir() / "history" / "2025-01-01" / "raw.zip"
    with ZipFile(raw_zip) as archive:
        names: list[str] = archive.namelist()
    assert "package-list.json" in names
    assert not any("5-package" in name or name.endswith(".ankiaddon") for name in names)


def test_raw_zip_holds_the_scan_cache(working_dir: WorkingDir):
    package_name: str = __PACKAGE_NAME
    snapshot_dir: SnapshotDir = __snapshot_with_package(working_dir, "2025-01-01", package_name)
    ScanCacheIndex.append(snapshot_dir.get_scan_cache_file(), {package_name: PackageScan("1.5.4", 28181, [])},
                          datetime(2025, 1, 2))

    DatasetBundle(working_dir).create_bundle()

    with ZipFile(working_dir.get_bundle_dir() / "history" / "2025-01-01" / "raw.zip") as archive:
        assert "6-scan/scan-cache.jsonl" in archive.namelist()


def test_raw_zip_keeps_other_raw_files(working_dir: WorkingDir):
    snapshot_dir: SnapshotDir = working_dir.get_snapshot_dir(SnapshotDate(date(2025, 1, 1))).create()
    snapshot_dir.get_metadata_json().touch()
    page: Path = snapshot_dir.get_raw_dir() / "1-anki-web" / "addon" / "100.html"
    page.parent.mkdir(parents=True)
    page.write_text("<html/>")

    DatasetBundle(working_dir).create_bundle()

    with ZipFile(working_dir.get_bundle_dir() / "history" / "2025-01-01" / "raw.zip") as archive:
        assert archive.read("1-anki-web/addon/100.html") == b"<html/>"


def test_bundle_holds_each_package_version_once(working_dir: WorkingDir):
    shared_name: str = __PACKAGE_NAME
    new_name: str = __NEW_PACKAGE_NAME
    __snapshot_with_package(working_dir, "2025-01-01", shared_name)
    second: SnapshotDir = __snapshot_with_package(working_dir, "2025-02-01", shared_name)
    (second.get_package_dir() / "100" / new_name).write_text("package")

    DatasetBundle(working_dir).create_bundle()

    packages_dir: Path = working_dir.get_bundle_dir() / "packages" / "100"
    assert sorted(file.name for file in packages_dir.iterdir()) == [shared_name, new_name]


def test_incremental_snapshot_is_published_only_as_latest(working_dir: WorkingDir):
    full: SnapshotDir = __snapshot_with_package(working_dir, "2025-01-01", __PACKAGE_NAME)
    full.get_metadata_json().write_text('{"snapshot": "full"}')
    incremental: SnapshotDir = __snapshot_with_package(working_dir, "2025-01-02", __NEW_PACKAGE_NAME)
    incremental.get_metadata_json().write_text('{"snapshot": "incremental"}')
    incremental.get_incremental_file().write_text('{"base": "2025-01-01", "changed": [100]}')

    DatasetBundle(working_dir).create_bundle()

    bundle_dir: Path = working_dir.get_bundle_dir()
    assert [path.name for path in (bundle_dir / "history").iterdir()] == ["2025-01-01"]
    assert (bundle_dir / "latest" / "metadata.json").read_text() == '{"snapshot": "incremental"}'
    assert sorted(file.name for file in (bundle_dir / "packages" / "100").iterdir()) == [
        __PACKAGE_NAME, __NEW_PACKAGE_NAME]


def __bundled_raw_zip(working_dir: WorkingDir, day: str) -> Path:
    return working_dir.get_bundle_dir() / "history" / day / "raw.zip"


def __identity(file: Path) -> tuple[int, int]:
    stat: os.stat_result = file.stat()
    return stat.st_ino, stat.st_mtime_ns


def __final_file(snapshot_dir: SnapshotDir) -> Path:
    final_file: Path = snapshot_dir.get_final_dir() / "parquet" / "data.parquet"
    final_file.parent.mkdir(parents=True, exist_ok=True)
    final_file.write_text("data")
    return final_file


def test_second_bundle_keeps_an_unchanged_snapshot(working_dir: WorkingDir, caplog: pytest.LogCaptureFixture):
    snapshot_dir: SnapshotDir = __snapshot_with_package(working_dir, "2025-01-01", __PACKAGE_NAME)
    __final_file(snapshot_dir)
    DatasetBundle(working_dir).create_bundle()
    raw_zip_stat: tuple[int, int] = __identity(__bundled_raw_zip(working_dir, "2025-01-01"))

    with caplog.at_level(logging.INFO):
        DatasetBundle(working_dir).create_bundle()

    assert __identity(__bundled_raw_zip(working_dir, "2025-01-01")) == raw_zip_stat
    assert "Keeping the bundle of unchanged snapshot 2025-01-01" in caplog.messages
    bundle_dir: Path = working_dir.get_bundle_dir()
    assert (bundle_dir / "history" / "2025-01-01" / "parquet" / "data.parquet").read_text() == "data"
    assert (bundle_dir / "latest" / "parquet" / "data.parquet").read_text() == "data"
    assert [file.name for file in (bundle_dir / "packages" / "100").iterdir()] == [__PACKAGE_NAME]


def test_changed_final_file_rebuilds_only_its_snapshot(working_dir: WorkingDir):
    first: SnapshotDir = __snapshot_with_package(working_dir, "2025-01-01", __PACKAGE_NAME)
    second: SnapshotDir = __snapshot_with_package(working_dir, "2025-02-01", __PACKAGE_NAME)
    __final_file(first)
    final_file: Path = __final_file(second)
    DatasetBundle(working_dir).create_bundle()
    first_stat: tuple[int, int] = __identity(__bundled_raw_zip(working_dir, "2025-01-01"))
    second_stat: tuple[int, int] = __identity(__bundled_raw_zip(working_dir, "2025-02-01"))

    final_file.write_text("regenerated data")
    DatasetBundle(working_dir).create_bundle()

    assert __identity(__bundled_raw_zip(working_dir, "2025-01-01")) == first_stat
    assert __identity(__bundled_raw_zip(working_dir, "2025-02-01")) != second_stat
    bundled_final: Path = working_dir.get_bundle_dir() / "history" / "2025-02-01" / "parquet" / "data.parquet"
    assert bundled_final.read_text() == "regenerated data"


def test_deleted_raw_file_rebuilds_the_snapshot(working_dir: WorkingDir):
    snapshot_dir: SnapshotDir = __snapshot_with_package(working_dir, "2025-01-01", __PACKAGE_NAME)
    page: Path = snapshot_dir.get_raw_dir() / "1-anki-web" / "addon" / "100.html"
    page.parent.mkdir(parents=True)
    page.write_text("<html/>")
    DatasetBundle(working_dir).create_bundle()

    page.unlink()
    DatasetBundle(working_dir).create_bundle()

    with ZipFile(__bundled_raw_zip(working_dir, "2025-01-01")) as archive:
        assert "1-anki-web/addon/100.html" not in archive.namelist()


def test_package_change_does_not_rebuild_the_snapshot(working_dir: WorkingDir):
    snapshot_dir: SnapshotDir = __snapshot_with_package(working_dir, "2025-01-01", __PACKAGE_NAME)
    DatasetBundle(working_dir).create_bundle()
    raw_zip_stat: tuple[int, int] = __identity(__bundled_raw_zip(working_dir, "2025-01-01"))

    (snapshot_dir.get_package_dir() / "100" / __NEW_PACKAGE_NAME).write_text("package")
    DatasetBundle(working_dir).create_bundle()

    assert __identity(__bundled_raw_zip(working_dir, "2025-01-01")) == raw_zip_stat
    assert sorted(file.name for file in (working_dir.get_bundle_dir() / "packages" / "100").iterdir()) == [
        __PACKAGE_NAME, __NEW_PACKAGE_NAME]


def test_snapshot_no_longer_bundled_loses_its_bundle(working_dir: WorkingDir):
    __snapshot_with_package(working_dir, "2025-01-01", __PACKAGE_NAME)
    second: SnapshotDir = __snapshot_with_package(working_dir, "2025-02-01", __NEW_PACKAGE_NAME)
    third: SnapshotDir = __snapshot_with_package(working_dir, "2025-03-01", __NEW_PACKAGE_NAME)
    DatasetBundle(working_dir).create_bundle()

    shutil.rmtree(second.get_metadata_json().parent)
    third.get_incremental_file().write_text('{"base": "2025-01-01", "changed": [100]}')
    DatasetBundle(working_dir).create_bundle()

    bundle_dir: Path = working_dir.get_bundle_dir()
    assert [path.name for path in (bundle_dir / "history").iterdir()] == ["2025-01-01"]
    assert [path.name for path in (bundle_dir / ".fingerprints").iterdir()] == ["2025-01-01"]


def test_interrupted_build_is_redone(working_dir: WorkingDir):
    __snapshot_with_package(working_dir, "2025-01-01", __PACKAGE_NAME)
    DatasetBundle(working_dir).create_bundle()
    (working_dir.get_bundle_dir() / ".fingerprints" / "2025-01-01").unlink()
    __bundled_raw_zip(working_dir, "2025-01-01").write_text("truncated")

    DatasetBundle(working_dir).create_bundle()

    with ZipFile(__bundled_raw_zip(working_dir, "2025-01-01")) as archive:
        assert "package-list.json" in archive.namelist()
