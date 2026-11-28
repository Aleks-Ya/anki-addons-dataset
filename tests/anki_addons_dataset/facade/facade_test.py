from datetime import date, datetime
from typing import Optional
from unittest.mock import Mock, call, patch

import pytest

from anki_addons_dataset.argument.script_arguments import Operation
from anki_addons_dataset.collector.collector_facade import CollectorFacade
from anki_addons_dataset.collector.raw_metadata_collector import RawMetadataCollector
from anki_addons_dataset.common.data_types import ReportDate, SnapshotDate, DATASET_VERSION, PageLoadTimeout, \
    ElementWaitTimeout
from anki_addons_dataset.common.working_dir import WorkingDir
from anki_addons_dataset.config.app_config import AppConfig
from anki_addons_dataset.facade.facade import Facade
from anki_addons_dataset.huggingface.hugging_face_client import HuggingFaceClient


def test_process(facade: Facade):
    assert facade is not None


def test_scan_operation_scans_snapshots(facade: Facade, report_date: ReportDate):
    snapshot_date: SnapshotDate = SnapshotDate(date.fromisoformat("2025-01-01"))

    with patch.object(CollectorFacade, "scan_snapshots") as scan_snapshots:
        facade.process(Operation.SCAN, snapshot_date, report_date)

    scan_snapshots.assert_called_once_with(snapshot_date)


def test_ai_operation_summarizes_snapshots(facade: Facade, report_date: ReportDate):
    snapshot_date: Optional[SnapshotDate] = None

    with patch.object(CollectorFacade, "summarize_snapshots") as summarize_snapshots:
        facade.process(Operation.AI, snapshot_date, report_date)

    summarize_snapshots.assert_called_once_with(None)


def test_ai_operation_passes_the_snapshot_date_on(facade: Facade, report_date: ReportDate):
    snapshot_date: SnapshotDate = SnapshotDate(date.fromisoformat("2025-01-01"))

    with patch.object(CollectorFacade, "summarize_snapshots") as summarize_snapshots:
        facade.process(Operation.AI, snapshot_date, report_date)

    summarize_snapshots.assert_called_once_with(snapshot_date)


def test_parse_operation_parses_snapshots(facade: Facade, report_date: ReportDate):
    snapshot_date: Optional[SnapshotDate] = None

    with patch.object(CollectorFacade, "parse_snapshots") as parse_snapshots:
        facade.process(Operation.PARSE, snapshot_date, report_date)

    parse_snapshots.assert_called_once_with(None)


def test_parse_operation_passes_the_snapshot_date_on(facade: Facade, report_date: ReportDate):
    snapshot_date: SnapshotDate = SnapshotDate(date.fromisoformat("2025-01-01"))

    with patch.object(CollectorFacade, "parse_snapshots") as parse_snapshots:
        facade.process(Operation.PARSE, snapshot_date, report_date)

    parse_snapshots.assert_called_once_with(snapshot_date)


def test_report_operation_reports_snapshots(facade: Facade, report_date: ReportDate):
    snapshot_date: Optional[SnapshotDate] = None

    with patch.object(CollectorFacade, "report_snapshots") as report_snapshots:
        facade.process(Operation.REPORT, snapshot_date, report_date)

    report_snapshots.assert_called_once_with(None, report_date)


def test_report_operation_passes_the_snapshot_date_on(facade: Facade, report_date: ReportDate):
    snapshot_date: SnapshotDate = SnapshotDate(date.fromisoformat("2025-01-01"))

    with patch.object(CollectorFacade, "report_snapshots") as report_snapshots:
        facade.process(Operation.REPORT, snapshot_date, report_date)

    report_snapshots.assert_called_once_with(snapshot_date, report_date)


def test_download_operation_downloads_the_snapshot(facade: Facade, report_date: ReportDate):
    snapshot_date: SnapshotDate = SnapshotDate(date.fromisoformat("2025-01-01"))

    with patch.object(CollectorFacade, "download_snapshot") as download_snapshot:
        facade.process(Operation.DOWNLOAD, snapshot_date, report_date)

    download_snapshot.assert_called_once_with(snapshot_date, False)


def test_incremental_download_operation_passes_the_flag(
        working_dir: WorkingDir, hugging_face_client: HuggingFaceClient, app_config: AppConfig,
        page_load_timeout: PageLoadTimeout, element_wait_timeout: ElementWaitTimeout, report_date: ReportDate):
    facade: Facade = Facade(working_dir, hugging_face_client, app_config, page_load_timeout, element_wait_timeout,
                            incremental=True)
    snapshot_date: SnapshotDate = SnapshotDate(date.fromisoformat("2025-01-01"))

    with patch.object(CollectorFacade, "download_snapshot") as download_snapshot:
        facade.process(Operation.DOWNLOAD, snapshot_date, report_date)

    download_snapshot.assert_called_once_with(snapshot_date, True)


def test_info_operation_prints_the_info(facade: Facade, report_date: ReportDate):
    snapshot_date: SnapshotDate = SnapshotDate(date.fromisoformat("2025-01-01"))

    with patch("anki_addons_dataset.facade.facade.AppInfo") as app_info:
        facade.process(Operation.INFO, snapshot_date, report_date)

    app_info.return_value.print_info.assert_called_once_with(snapshot_date, report_date)


def test_init_operation_initializes_the_working_dir(facade: Facade, report_date: ReportDate):
    with patch("anki_addons_dataset.facade.facade.WorkingDirInitializer") as initializer:
        facade.process(Operation.INIT, None, report_date)

    initializer.return_value.initialize_working_dir.assert_called_once_with()


def test_bundle_operation_creates_the_bundle(facade: Facade, working_dir: WorkingDir, report_date: ReportDate):
    with patch("anki_addons_dataset.facade.facade.DatasetBundle") as dataset_bundle:
        facade.process(Operation.BUNDLE, None, report_date)

    dataset_bundle.assert_called_once_with(working_dir)
    dataset_bundle.return_value.create_bundle.assert_called_once_with()


def test_upload_operation_uploads_then_prunes_then_publishes_the_release(
        facade: Facade, working_dir: WorkingDir, hugging_face_client: Mock, report_date: ReportDate):
    working_dir.get_snapshot_dir(SnapshotDate(date(2026, 10, 1))).create()
    working_dir.get_snapshot_dir(SnapshotDate(date(2026, 11, 1))).create()

    facade.process(Operation.UPLOAD, None, report_date)

    bundle_dir = working_dir.get_bundle_dir()
    assert hugging_face_client.method_calls == [
        call.upload_dataset(bundle_dir), call.prune_orphans(bundle_dir),
        call.publish_release(DATASET_VERSION, SnapshotDate(date(2026, 11, 1)))]


def test_upload_operation_of_an_incremental_snapshot_moves_the_branch_without_a_tag(
        facade: Facade, working_dir: WorkingDir, hugging_face_client: Mock, report_date: ReportDate):
    working_dir.get_snapshot_dir(SnapshotDate(date(2026, 11, 1))).create()
    for day in (2, 3):
        __finished_incremental_snapshot(working_dir, day)

    facade.process(Operation.UPLOAD, None, report_date)

    bundle_dir = working_dir.get_bundle_dir()
    assert hugging_face_client.method_calls == [
        call.upload_dataset(bundle_dir), call.prune_orphans(bundle_dir), call.move_major_branch(DATASET_VERSION)]
    assert __history(working_dir) == ["2026-11-01", "2026-11-03"]


def test_failed_upload_deletes_no_snapshot(facade: Facade, working_dir: WorkingDir, hugging_face_client: Mock,
                                           report_date: ReportDate):
    working_dir.get_snapshot_dir(SnapshotDate(date(2026, 11, 1))).create()
    for day in (2, 3):
        __finished_incremental_snapshot(working_dir, day)
    hugging_face_client.upload_dataset.side_effect = RuntimeError("boom")

    with pytest.raises(RuntimeError, match="boom"):
        facade.process(Operation.UPLOAD, None, report_date)

    assert __history(working_dir) == ["2026-11-01", "2026-11-02", "2026-11-03"]


def __finished_incremental_snapshot(working_dir: WorkingDir, day: int) -> None:
    incremental = working_dir.get_snapshot_dir(SnapshotDate(date(2026, 11, day))).create()
    incremental.get_incremental_file().write_text('{"base": "2026-11-01", "changed": []}')
    RawMetadataCollector(incremental).set_finish_datetime(datetime(2026, 11, day, 12))


def __history(working_dir: WorkingDir) -> list[str]:
    return [snapshot_dir.get_path().name for snapshot_dir in working_dir.list_snapshot_dirs()]


def test_upload_operation_fails_without_snapshots(facade: Facade, hugging_face_client: Mock,
                                                  report_date: ReportDate):
    with pytest.raises(ValueError, match="No snapshots found"):
        facade.process(Operation.UPLOAD, None, report_date)

    assert hugging_face_client.method_calls == []
