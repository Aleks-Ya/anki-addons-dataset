import logging
from datetime import date, datetime
from pathlib import Path
from unittest.mock import Mock

import pytest

from anki_addons_dataset.collector.scan.clamav_scanner import ClamavScanner, ClamavVersion
from anki_addons_dataset.collector.scan.package_scanner import PackageScanner
from anki_addons_dataset.collector.scan.scan_cache_index import ScanCacheIndex
from anki_addons_dataset.common.data_types import PackageScan, SnapshotDate
from anki_addons_dataset.common.working_dir import SnapshotDir, WorkingDir

__VERSION: ClamavVersion = ClamavVersion("1.5.4", 28181, datetime(2026, 11, 12, 13, 27, 14))
__SCANNED_AT: datetime = datetime(2026, 11, 12, 14, 0, 0)
__NAME_A: str = f"45-2026-01-15-{'a' * 64}.ankiaddon"
__NAME_B: str = f"45-2026-01-15-{'b' * 64}.ankiaddon"


def __snapshot_dir(working_dir: WorkingDir, snapshot_date: str) -> SnapshotDir:
    return working_dir.get_snapshot_dir(SnapshotDate(date.fromisoformat(snapshot_date)))


def __add_package(snapshot_dir: SnapshotDir, addon_id: int, file_name: str) -> Path:
    package_file: Path = snapshot_dir.get_package_dir() / str(addon_id) / file_name
    package_file.parent.mkdir(parents=True, exist_ok=True)
    package_file.write_bytes(b"zip")
    return package_file


def __clamav_scanner(infected: frozenset[str] = frozenset()) -> Mock:
    clamav_scanner: Mock = Mock(spec=ClamavScanner)
    clamav_scanner.version.return_value = __VERSION
    clamav_scanner.scan.side_effect = lambda files: {
        file: ["Eicar-Test-Signature"] if file.name in infected else [] for file in files}
    return clamav_scanner


def __scanned_names(clamav_scanner: Mock) -> list[str]:
    return sorted(file.name for scan_call in clamav_scanner.scan.call_args_list for file in scan_call.args[0])


def __mark_incremental(snapshot_dir: SnapshotDir) -> None:
    snapshot_dir.get_raw_dir().mkdir(parents=True, exist_ok=True)
    snapshot_dir.get_incremental_file().write_text('{"base": "2026-10-01", "changed": []}')


def __package_names(count: int) -> list[str]:
    return [f"45-2026-01-15-{index:064x}.ankiaddon" for index in range(count)]


def __name_in_slot(database_version: int, same_slot: bool) -> str:
    return next(name for name in __package_names(100)
                if (PackageScanner.rescan_slot(database_version, name)
                    == PackageScanner.rescan_slot(__VERSION.database_version, name)) == same_slot)


def test_scan_writes_every_package_to_the_snapshot_cache(working_dir: WorkingDir):
    snapshot_dir: SnapshotDir = __snapshot_dir(working_dir, "2026-11-01")
    __add_package(snapshot_dir, 100, __NAME_A)
    __add_package(snapshot_dir, 200, __NAME_B)
    clamav_scanner: Mock = __clamav_scanner(frozenset({__NAME_B}))

    PackageScanner(clamav_scanner, ScanCacheIndex()).scan([snapshot_dir])

    assert ScanCacheIndex.read(snapshot_dir.get_scan_cache_file()) == {
        __NAME_A: PackageScan("1.5.4", 28181, []),
        __NAME_B: PackageScan("1.5.4", 28181, ["Eicar-Test-Signature"])}


def test_scan_logs_a_signature_match(working_dir: WorkingDir, caplog: pytest.LogCaptureFixture):
    snapshot_dir: SnapshotDir = __snapshot_dir(working_dir, "2026-11-01")
    package_file: Path = __add_package(snapshot_dir, 100, __NAME_A)

    PackageScanner(__clamav_scanner(frozenset({package_file.name})), ScanCacheIndex()).scan([snapshot_dir])

    assert f"ClamAV signature match in {package_file}: Eicar-Test-Signature" in caplog.text
    assert "Scanned 1 packages, 1 with a signature match" in caplog.text


def test_scan_skips_packages_scanned_with_the_current_database(working_dir: WorkingDir):
    snapshot_dir: SnapshotDir = __snapshot_dir(working_dir, "2026-11-01")
    __add_package(snapshot_dir, 100, __NAME_A)
    __add_package(snapshot_dir, 200, __NAME_B)
    ScanCacheIndex.append(snapshot_dir.get_scan_cache_file(),
                          {__NAME_A: PackageScan("1.5.4", 28181, [])}, __SCANNED_AT)
    clamav_scanner: Mock = __clamav_scanner()

    PackageScanner(clamav_scanner, ScanCacheIndex()).scan([snapshot_dir])

    assert __scanned_names(clamav_scanner) == [__NAME_B]


def test_scan_rescans_packages_scanned_with_an_older_database(working_dir: WorkingDir):
    snapshot_dir: SnapshotDir = __snapshot_dir(working_dir, "2026-11-01")
    __add_package(snapshot_dir, 100, __NAME_A)
    ScanCacheIndex.append(snapshot_dir.get_scan_cache_file(),
                          {__NAME_A: PackageScan("1.5.4", 28180, [])}, __SCANNED_AT)
    clamav_scanner: Mock = __clamav_scanner(frozenset({__NAME_A}))

    PackageScanner(clamav_scanner, ScanCacheIndex()).scan([snapshot_dir])

    assert ScanCacheIndex.read(snapshot_dir.get_scan_cache_file()) == {
        __NAME_A: PackageScan("1.5.4", 28181, ["Eicar-Test-Signature"])}


def test_scan_logs_only_scans_with_the_current_database_as_already_scanned(
        working_dir: WorkingDir, caplog: pytest.LogCaptureFixture):
    snapshot_dir: SnapshotDir = __snapshot_dir(working_dir, "2026-11-01")
    __add_package(snapshot_dir, 100, __NAME_A)
    __add_package(snapshot_dir, 200, __NAME_B)
    ScanCacheIndex.append(snapshot_dir.get_scan_cache_file(),
                          {__NAME_A: PackageScan("1.5.4", 28180, []),
                           __NAME_B: PackageScan("1.5.4", 28181, [])}, __SCANNED_AT)

    with caplog.at_level(logging.INFO):
        PackageScanner(__clamav_scanner(), ScanCacheIndex()).scan([snapshot_dir])

    assert ("Packages with a current scan: 1 (older database within the 7-version window: 0, "
            "copied from other snapshots: 0), to scan: 1" in caplog.text)


def test_scan_copies_a_result_from_another_snapshot(working_dir: WorkingDir):
    old_snapshot_dir: SnapshotDir = __snapshot_dir(working_dir, "2026-10-01")
    new_snapshot_dir: SnapshotDir = __snapshot_dir(working_dir, "2026-11-01")
    __add_package(new_snapshot_dir, 100, __NAME_A)
    ScanCacheIndex.append(old_snapshot_dir.get_scan_cache_file(),
                          {__NAME_A: PackageScan("1.5.4", 28181, [])}, __SCANNED_AT)
    shared_index: ScanCacheIndex = ScanCacheIndex.load([old_snapshot_dir.get_scan_cache_file()])
    clamav_scanner: Mock = __clamav_scanner()

    PackageScanner(clamav_scanner, shared_index).scan([new_snapshot_dir])

    clamav_scanner.scan.assert_not_called()
    assert ScanCacheIndex.read(new_snapshot_dir.get_scan_cache_file()) == {
        __NAME_A: PackageScan("1.5.4", 28181, [])}


def test_scan_scans_a_package_shared_by_snapshots_once(working_dir: WorkingDir):
    old_snapshot_dir: SnapshotDir = __snapshot_dir(working_dir, "2026-10-01")
    new_snapshot_dir: SnapshotDir = __snapshot_dir(working_dir, "2026-11-01")
    __add_package(old_snapshot_dir, 100, __NAME_A)
    __add_package(new_snapshot_dir, 100, __NAME_A)
    __add_package(new_snapshot_dir, 200, __NAME_A)
    clamav_scanner: Mock = __clamav_scanner()

    PackageScanner(clamav_scanner, ScanCacheIndex()).scan([old_snapshot_dir, new_snapshot_dir])

    assert __scanned_names(clamav_scanner) == [__NAME_A]
    assert ScanCacheIndex.read(new_snapshot_dir.get_scan_cache_file()) == {
        __NAME_A: PackageScan("1.5.4", 28181, [])}


def test_scan_of_a_snapshot_without_packages(working_dir: WorkingDir):
    snapshot_dir: SnapshotDir = __snapshot_dir(working_dir, "2026-11-01")
    clamav_scanner: Mock = __clamav_scanner()

    PackageScanner(clamav_scanner, ScanCacheIndex()).scan([snapshot_dir])

    clamav_scanner.scan.assert_not_called()
    assert not snapshot_dir.get_scan_cache_file().exists()


def test_scan_of_a_full_snapshot_rescans_a_result_in_the_window(working_dir: WorkingDir):
    snapshot_dir: SnapshotDir = __snapshot_dir(working_dir, "2026-11-01")
    name: str = __name_in_slot(28180, True)
    __add_package(snapshot_dir, 100, name)
    ScanCacheIndex.append(snapshot_dir.get_scan_cache_file(), {name: PackageScan("1.5.4", 28180, [])}, __SCANNED_AT)
    clamav_scanner: Mock = __clamav_scanner()

    PackageScanner(clamav_scanner, ScanCacheIndex()).scan([snapshot_dir])

    assert __scanned_names(clamav_scanner) == [name]


def test_scan_of_an_incremental_snapshot_keeps_a_result_in_the_window(
        working_dir: WorkingDir, caplog: pytest.LogCaptureFixture):
    snapshot_dir: SnapshotDir = __snapshot_dir(working_dir, "2026-11-01")
    __mark_incremental(snapshot_dir)
    name: str = __name_in_slot(28180, True)
    __add_package(snapshot_dir, 100, name)
    ScanCacheIndex.append(snapshot_dir.get_scan_cache_file(), {name: PackageScan("1.5.4", 28180, [])}, __SCANNED_AT)
    clamav_scanner: Mock = __clamav_scanner()

    with caplog.at_level(logging.INFO):
        PackageScanner(clamav_scanner, ScanCacheIndex()).scan([snapshot_dir])

    clamav_scanner.scan.assert_not_called()
    assert ScanCacheIndex.read(snapshot_dir.get_scan_cache_file()) == {name: PackageScan("1.5.4", 28180, [])}
    assert ("Packages with a current scan: 1 (older database within the 7-version window: 1, "
            "copied from other snapshots: 0), to scan: 0" in caplog.text)


def test_scan_of_an_incremental_snapshot_rescans_a_result_past_its_slot(working_dir: WorkingDir):
    snapshot_dir: SnapshotDir = __snapshot_dir(working_dir, "2026-11-01")
    __mark_incremental(snapshot_dir)
    name: str = __name_in_slot(28180, False)
    __add_package(snapshot_dir, 100, name)
    ScanCacheIndex.append(snapshot_dir.get_scan_cache_file(), {name: PackageScan("1.5.4", 28180, [])}, __SCANNED_AT)
    clamav_scanner: Mock = __clamav_scanner()

    PackageScanner(clamav_scanner, ScanCacheIndex()).scan([snapshot_dir])

    assert __scanned_names(clamav_scanner) == [name]
    assert ScanCacheIndex.read(snapshot_dir.get_scan_cache_file()) == {name: PackageScan("1.5.4", 28181, [])}


def test_scan_of_an_incremental_snapshot_rescans_a_result_seven_versions_old(working_dir: WorkingDir):
    snapshot_dir: SnapshotDir = __snapshot_dir(working_dir, "2026-11-01")
    __mark_incremental(snapshot_dir)
    names: list[str] = __package_names(20)
    for index, name in enumerate(names):
        __add_package(snapshot_dir, index, name)
    ScanCacheIndex.append(snapshot_dir.get_scan_cache_file(),
                          {name: PackageScan("1.5.4", 28174, []) for name in names}, __SCANNED_AT)
    clamav_scanner: Mock = __clamav_scanner()

    PackageScanner(clamav_scanner, ScanCacheIndex()).scan([snapshot_dir])

    assert __scanned_names(clamav_scanner) == sorted(names)


def test_scan_of_an_incremental_snapshot_copies_a_result_in_the_window(working_dir: WorkingDir):
    old_snapshot_dir: SnapshotDir = __snapshot_dir(working_dir, "2026-10-01")
    new_snapshot_dir: SnapshotDir = __snapshot_dir(working_dir, "2026-11-01")
    __mark_incremental(new_snapshot_dir)
    name: str = __name_in_slot(28180, True)
    __add_package(new_snapshot_dir, 100, name)
    ScanCacheIndex.append(old_snapshot_dir.get_scan_cache_file(),
                          {name: PackageScan("1.5.4", 28180, [])}, __SCANNED_AT)
    shared_index: ScanCacheIndex = ScanCacheIndex.load([old_snapshot_dir.get_scan_cache_file()])
    clamav_scanner: Mock = __clamav_scanner()

    PackageScanner(clamav_scanner, shared_index).scan([new_snapshot_dir])

    clamav_scanner.scan.assert_not_called()
    assert ScanCacheIndex.read(new_snapshot_dir.get_scan_cache_file()) == {name: PackageScan("1.5.4", 28180, [])}


def test_scan_of_an_incremental_snapshot_spreads_rescans_over_the_window(working_dir: WorkingDir):
    snapshot_dir: SnapshotDir = __snapshot_dir(working_dir, "2026-11-01")
    __mark_incremental(snapshot_dir)
    names: list[str] = __package_names(700)
    for index, name in enumerate(names):
        __add_package(snapshot_dir, index, name)
    ScanCacheIndex.append(snapshot_dir.get_scan_cache_file(),
                          {name: PackageScan("1.5.4", 28180, []) for name in names}, __SCANNED_AT)
    clamav_scanner: Mock = __clamav_scanner()

    PackageScanner(clamav_scanner, ScanCacheIndex()).scan([snapshot_dir])

    scanned: list[str] = __scanned_names(clamav_scanner)
    assert scanned == sorted(name for name in names
                             if PackageScanner.rescan_slot(28180, name) != PackageScanner.rescan_slot(28181, name))
    assert 60 <= len(scanned) <= 140
