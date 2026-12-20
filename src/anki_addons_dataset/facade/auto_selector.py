import logging
from dataclasses import dataclass
from logging import Logger
from typing import Optional

from anki_addons_dataset.common.data_types import SnapshotDate
from anki_addons_dataset.common.working_dir import WorkingDir, SnapshotDir
from anki_addons_dataset.huggingface.hugging_face_client import HuggingFaceClient

log: Logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class AutoChoice:
    meta: str
    snapshot_date: SnapshotDate
    reason: str


class AutoSelector:
    DAILY: str = "daily"
    MONTHLY: str = "monthly"

    def __init__(self, working_dir: WorkingDir, hugging_face_client: HuggingFaceClient):
        self.__working_dir: WorkingDir = working_dir
        self.__hugging_face_client: HuggingFaceClient = hugging_face_client

    def select(self, today: SnapshotDate) -> Optional[AutoChoice]:
        choice: Optional[AutoChoice] = self.__choose(today)
        if choice is None:
            log.info(f"auto → nothing to do: the full snapshot {today.isoformat()} is released")
        else:
            log.info(f"auto → {choice.meta} {choice.snapshot_date.isoformat()}: {choice.reason}")
        return choice

    def __choose(self, today: SnapshotDate) -> Optional[AutoChoice]:
        snapshot_dirs: list[SnapshotDir] = self.__working_dir.list_snapshot_dirs()
        full_dirs: list[SnapshotDir] = [snapshot_dir for snapshot_dir in snapshot_dirs
                                        if not snapshot_dir.is_incremental()]
        newest_full: Optional[SnapshotDir] = full_dirs[-1] if full_dirs else None
        month: str = today.strftime("%Y-%m")
        if newest_full is None:
            return AutoChoice(self.MONTHLY, today, f"no full snapshot yet, a release for {month} is due")
        full_date: SnapshotDate = newest_full.snapshot_dir_to_snapshot_date()
        if not self.__hugging_face_client.has_release(full_date):
            if newest_full != snapshot_dirs[-1]:
                newer: SnapshotDate = snapshot_dirs[-1].snapshot_dir_to_snapshot_date()
                raise ValueError(
                    f"The full snapshot {full_date} has no release tag, but the newer snapshot {newer} would "
                    f"become the upload's latest and the release would get no tag. Release {full_date} by hand "
                    f"after moving the newer snapshots away, or delete {newest_full.get_path()}.")
            return AutoChoice(self.MONTHLY, full_date,
                              f"the full snapshot {full_date} has no release tag, resuming its release")
        if full_date == today:
            return None
        if (full_date.year, full_date.month) < (today.year, today.month):
            return AutoChoice(self.MONTHLY, today, f"no full snapshot for {month}")
        return AutoChoice(self.DAILY, today, f"{month} is released with the full snapshot {full_date}")
