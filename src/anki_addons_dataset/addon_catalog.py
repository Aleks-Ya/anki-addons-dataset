import logging
import sys
import time
from contextlib import nullcontext
from datetime import date, datetime
from logging import Logger
from pathlib import Path
from typing import Optional

from huggingface_hub import HfApi

from anki_addons_dataset.argument.script_arguments import ScriptArguments, Operation
from anki_addons_dataset.common.data_types import SnapshotDate, ReportDate, PageLoadTimeout, ElementWaitTimeout
from anki_addons_dataset.common.duration import format_duration
from anki_addons_dataset.common.log import Log
from anki_addons_dataset.common.run_lock import RunLock
from anki_addons_dataset.common.working_dir import WorkingDir
from anki_addons_dataset.config.app_config import AppConfig, ConfigLoader
from anki_addons_dataset.facade.auto_selector import AutoChoice, AutoSelector
from anki_addons_dataset.facade.facade import Facade
from anki_addons_dataset.huggingface.hugging_face_client import HuggingFaceClient

log: Logger = logging.getLogger("anki_addons_dataset.addon_catalog")


def _upload_free(operations: list[Operation], arguments: ScriptArguments, config: AppConfig) -> list[Operation]:
    if not config.sample.is_active() or Operation.UPLOAD not in operations:
        return operations
    if arguments.has_explicit_operation(Operation.UPLOAD):
        raise ValueError("A sampled run must not be uploaded: it would publish a partial dataset. "
                         "Drop 'upload', or drop the addon sample.")
    log.warning("Skipping the 'upload' step: a sampled run must not publish a partial dataset")
    return [operation for operation in operations if operation != Operation.UPLOAD]


def _step_snapshot_date(arguments: ScriptArguments, operation: Operation,
                        snapshot_date: Optional[SnapshotDate]) -> Optional[SnapshotDate]:
    if snapshot_date and not arguments.is_daily() and not arguments.has_explicit_operation(operation):
        log.info(f"Ignoring -d {snapshot_date} for the '{operation.value}' step: processing every snapshot")
        return None
    return snapshot_date


def _run() -> None:
    arguments: ScriptArguments = ScriptArguments()

    config_file: Path = arguments.get_config_file()
    config: AppConfig = ConfigLoader.load(config_file) \
        .with_working_dir(arguments.get_working_dir()) \
        .with_sample(arguments.get_sample_addons()) \
        .with_ignore_peak_hours(arguments.is_ignore_peak_hours())
    Log.apply(config.resolved_logging(), arguments.get_log_level())
    log.info(f"Config file: {config_file}" if config_file.is_file()
             else f"Config file: {config_file} (not found, using defaults)")

    hf_api: HfApi = HfApi()
    hugging_face_client: HuggingFaceClient = HuggingFaceClient(hf_api, config.huggingface)
    working_dir: WorkingDir = WorkingDir(config.working_dir)
    needs_lock: bool = arguments.is_auto() or any(op != Operation.INFO for op in arguments.get_operations())
    with RunLock(working_dir.get_lock_file()) if needs_lock else nullcontext():
        timings: list[tuple[str, float]] = _process(arguments, config, working_dir, hugging_face_client)
    if timings:
        _log_timings(timings)


def _process(arguments: ScriptArguments, config: AppConfig, working_dir: WorkingDir,
             hugging_face_client: HuggingFaceClient) -> list[tuple[str, float]]:
    if arguments.is_auto():
        today: SnapshotDate = arguments.get_snapshot_date() or SnapshotDate(date.today())
        choice: Optional[AutoChoice] = AutoSelector(working_dir, hugging_face_client).select(today)
        if choice is None:
            return []
        arguments.resolve_auto(choice.meta, choice.snapshot_date)

    operations: list[Operation] = _upload_free(arguments.get_operations(), arguments, config)
    log.info(f"Operations: {[operation.value for operation in operations]}")
    snapshot_date: Optional[SnapshotDate] = arguments.get_snapshot_date()
    report_date: ReportDate = ReportDate(datetime.now().replace(microsecond=0))
    page_load_timeout: PageLoadTimeout = arguments.get_page_load_timeout()
    element_wait_timeout: ElementWaitTimeout = arguments.get_element_wait_timeout()

    facade: Facade = Facade(working_dir, hugging_face_client, config, page_load_timeout, element_wait_timeout,
                            arguments.is_incremental())
    timings: list[tuple[str, float]] = []
    for operation in operations:
        log.info(f"Step '{operation.value}' started")
        start: float = time.perf_counter()
        step_snapshot_date: Optional[SnapshotDate] = _step_snapshot_date(arguments, operation, snapshot_date) \
            if operation in (Operation.SCAN, Operation.AI, Operation.PARSE, Operation.REPORT) else snapshot_date
        facade.process(operation, step_snapshot_date, report_date)
        elapsed: float = time.perf_counter() - start
        timings.append((operation.value, elapsed))
        log.info(f"Step '{operation.value}' completed in {format_duration(elapsed)}")
    return timings


def _log_timings(timings: list[tuple[str, float]]) -> None:
    total: float = sum(elapsed for _, elapsed in timings)
    log.info("===== Execution time =====")
    for name, elapsed in timings:
        log.info(f"{name:<10} {format_duration(elapsed)}")
    log.info(f"{'Total':<10} {format_duration(total)}")
    log.info("==========================")


def main() -> None:
    Log.configure_logging()
    try:
        _run()
    except Exception as e:
        log.error(f"Operation failed: {e}", exc_info=True)
        sys.exit(1)


if __name__ == "__main__":
    main()
