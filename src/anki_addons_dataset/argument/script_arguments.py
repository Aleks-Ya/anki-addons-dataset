from argparse import ArgumentParser, Namespace, ArgumentTypeError
from datetime import date, datetime
from enum import Enum
from pathlib import Path
from typing import Optional

from anki_addons_dataset.common.data_types import SnapshotDate, PageLoadTimeout, ElementWaitTimeout
from anki_addons_dataset.common.log import Log
from anki_addons_dataset.config.app_config import default_config_file


class Operation(Enum):
    INFO = "info"
    INIT = "init"
    DOWNLOAD = "download"
    SCAN = "scan"
    AI = "ai"
    PARSE = "parse"
    REPORT = "report"
    BUNDLE = "bundle"
    UPLOAD = "upload"


class ScriptArguments:
    def __init__(self):
        parser: ArgumentParser = ArgumentParser()
        parser.add_argument('operations', nargs='+')
        parser.add_argument('-d', '--snapshot-date', type=self.__valid_date)
        parser.add_argument('-c', '--config', type=Path, default=None)
        parser.add_argument('-w', '--working-dir', type=Path, default=None)
        parser.add_argument('-l', '--log-level', type=self.__valid_log_level, default=None)
        parser.add_argument('--page-load-timeout', type=self.__valid_timeout, default=120)
        parser.add_argument('--element-wait-timeout', type=self.__valid_timeout, default=120)
        parser.add_argument('--sample-addons', type=self.__valid_sample_size, default=None)
        parser.add_argument('--incremental', action='store_true')
        parser.add_argument('--ignore-peak-hours', action='store_true')
        self.namespace: Namespace = parser.parse_intermixed_args()
        if self.is_monthly() and (self.is_daily() or self.namespace.incremental):
            parser.error("'monthly' makes a full snapshot: it cannot be combined with 'daily' or '--incremental'")
        if self.is_auto() and (len(self.namespace.operations) > 1 or self.namespace.incremental):
            parser.error("'auto' chooses the steps itself: it cannot be combined with other steps or '--incremental'")
        if self.is_reprocess() and (len(self.namespace.operations) > 1 or self.namespace.incremental
                                    or self.namespace.snapshot_date):
            parser.error("'reprocess' processes every snapshot without a download: "
                         "it cannot be combined with other steps, '-d' or '--incremental'")

    def get_snapshot_date(self) -> Optional[SnapshotDate]:
        snapshot_date: Optional[SnapshotDate] = self.namespace.snapshot_date
        if snapshot_date is None and (self.is_daily() or self.is_monthly()):
            return SnapshotDate(date.today())
        return snapshot_date

    def get_operations(self) -> list[Operation]:
        if self.is_auto():
            raise ValueError("'auto' must be resolved to 'daily' or 'monthly' first")
        operations: list[Operation] = []
        for operation in self.namespace.operations:
            if operation.lower() == "all":
                operations.extend(Operation)
            elif operation.lower() in ("daily", "monthly"):
                operations.extend(member for member in Operation if member != Operation.INIT)
            elif operation.lower() == "reprocess":
                operations.extend(member for member in Operation if member not in (Operation.INIT, Operation.DOWNLOAD))
            else:
                operations.append(Operation[operation.upper()])
        return operations

    def is_daily(self) -> bool:
        return any(name.lower() == "daily" for name in self.namespace.operations)

    def is_monthly(self) -> bool:
        return any(name.lower() == "monthly" for name in self.namespace.operations)

    def is_reprocess(self) -> bool:
        return any(name.lower() == "reprocess" for name in self.namespace.operations)

    def is_auto(self) -> bool:
        return any(name.lower() == "auto" for name in self.namespace.operations)

    def resolve_auto(self, meta: str, snapshot_date: SnapshotDate) -> None:
        self.namespace.operations = [meta]
        self.namespace.snapshot_date = snapshot_date

    def has_explicit_operation(self, operation: Operation) -> bool:
        return any(name.lower() == operation.value for name in self.namespace.operations)

    def get_config_file(self) -> Path:
        config_file: Optional[Path] = self.namespace.config
        return config_file.expanduser() if config_file else default_config_file()

    def get_working_dir(self) -> Optional[Path]:
        working_dir: Optional[Path] = self.namespace.working_dir
        return working_dir.expanduser() if working_dir else None

    def get_log_level(self) -> Optional[int]:
        return self.namespace.log_level

    def get_sample_addons(self) -> Optional[int]:
        return self.namespace.sample_addons

    def is_incremental(self) -> bool:
        return self.namespace.incremental or self.is_daily()

    def is_ignore_peak_hours(self) -> bool:
        return self.namespace.ignore_peak_hours

    def get_page_load_timeout(self) -> PageLoadTimeout:
        return PageLoadTimeout(self.namespace.page_load_timeout)

    def get_element_wait_timeout(self) -> ElementWaitTimeout:
        return ElementWaitTimeout(self.namespace.element_wait_timeout)

    @staticmethod
    def __valid_date(s: str) -> date:
        try:
            return datetime.strptime(s, "%Y-%m-%d").date()
        except ValueError:
            msg: str = f"Not a valid date: '{s}'. Expected format: YYYY-MM-DD."
            raise ArgumentTypeError(msg) from None

    @staticmethod
    def __valid_log_level(s: str) -> int:
        try:
            return Log.parse_level(s)
        except ValueError as e:
            raise ArgumentTypeError(str(e)) from None

    @staticmethod
    def __valid_timeout(s: str) -> int:
        return ScriptArguments.__valid_positive_int(
            s, f"Not a valid timeout: '{s}'. Expected a positive integer number of seconds.")

    @staticmethod
    def __valid_sample_size(s: str) -> int:
        return ScriptArguments.__valid_positive_int(
            s, f"Not a valid sample size: '{s}'. Expected a positive integer.")

    @staticmethod
    def __valid_positive_int(s: str, msg: str) -> int:
        try:
            value: int = int(s)
        except ValueError:
            raise ArgumentTypeError(msg) from None
        if value <= 0:
            raise ArgumentTypeError(msg)
        return value
