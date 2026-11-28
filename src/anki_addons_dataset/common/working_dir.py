import logging
import shutil
from datetime import date
from functools import total_ordering
from logging import Logger
from pathlib import Path
from typing import Optional

from anki_addons_dataset.common.data_types import SnapshotDate

log: Logger = logging.getLogger(__name__)


@total_ordering
class SnapshotDir:
    def __init__(self, snapshot_dir: Path):
        self.__snapshot_dir: Path = snapshot_dir

    def get_path(self) -> Path:
        return self.__snapshot_dir

    def create(self) -> 'SnapshotDir':
        raw_dir: Path = self.get_raw_dir()
        raw_dir.mkdir(parents=True, exist_ok=True)  # 1-raw is the durable cache: ensured, never wiped
        log.info(f"Create raw dir: {raw_dir}")
        self.__recreate_dir(self.get_stage_dir())
        self.create_final_dir()
        return self

    def create_final_dir(self) -> 'SnapshotDir':
        self.__recreate_dir(self.get_final_dir())
        return self

    def get_raw_dir(self) -> Path:
        return self.__snapshot_dir / "1-raw"

    def get_stage_dir(self) -> Path:
        return self.__snapshot_dir / "2-stage"

    def get_final_dir(self) -> Path:
        return self.__snapshot_dir / "3-final"

    def get_addons_page_file(self) -> Path:
        return self.get_raw_dir() / "1-anki-web" / "addons_page.html"

    def get_addon_page_dir(self) -> Path:
        return self.get_raw_dir() / "1-anki-web" / "addon"

    def get_author_page_dir(self) -> Path:
        return self.get_raw_dir() / "1-anki-web" / "by-author"

    def get_github_dir(self) -> Path:
        return self.get_raw_dir() / "2-github"

    def get_forum_topic_dir(self) -> Path:
        return self.get_raw_dir() / "3-forum" / "topic"

    def get_incremental_file(self) -> Path:
        return self.get_raw_dir() / "incremental.json"

    def is_incremental(self) -> bool:
        return self.get_incremental_file().exists()

    def get_ai_cache_file(self) -> Path:
        return self.get_raw_dir() / "4-ai" / "ai-cache.jsonl"

    def get_sample_file(self) -> Path:
        return self.get_raw_dir() / "sample.json"

    def get_package_dir(self) -> Path:
        return self.get_raw_dir() / "5-package"

    def get_scan_cache_file(self) -> Path:
        return self.get_raw_dir() / "6-scan" / "scan-cache.jsonl"

    def get_package_list_file(self) -> Path:
        return self.get_raw_dir() / "package-list.json"

    def get_addon_infos_dump(self) -> Path:
        return self.__snapshot_dir / "addon-infos.json"

    def snapshot_dir_to_snapshot_date(self) -> SnapshotDate:
        return SnapshotDate(date.fromisoformat(self.__snapshot_dir.name))

    def get_metadata_json(self) -> Path:
        return self.__snapshot_dir / "metadata.json"

    @staticmethod
    def __recreate_dir(directory: Path) -> None:
        log.info(f"Deleting dir: {directory}")
        shutil.rmtree(directory, ignore_errors=True)
        directory.mkdir(parents=True, exist_ok=True)
        log.info(f"Created dir: {directory}")

    def __lt__(self, other: 'SnapshotDir') -> bool:
        return self.snapshot_dir_to_snapshot_date() < other.snapshot_dir_to_snapshot_date()

    def __eq__(self, other: object) -> bool:
        if not isinstance(other, SnapshotDir):
            return NotImplemented
        return self.__snapshot_dir == other.__snapshot_dir

    def __hash__(self) -> int:
        return hash(self.__snapshot_dir)

    def __str__(self) -> str:
        return str(self.__snapshot_dir)

    def __repr__(self) -> str:
        return self.__str__()


class WorkingDir:
    def __init__(self, working_dir_path: Path, max_snapshots: Optional[int] = None):
        self.__working_dir_path: Path = working_dir_path
        self.__history_dir: Path = self.__working_dir_path / "history"
        self.__bundle_dir: Path = self.__working_dir_path / "bundle"
        self.__backups_dir: Path = self.__working_dir_path / "backups"
        self.__max_snapshots: Optional[int] = max_snapshots

    def get_path(self) -> Path:
        return self.__working_dir_path

    def get_history_dir(self) -> Path:
        return self.__history_dir

    def get_lock_file(self) -> Path:
        return self.__working_dir_path / "run.lock"

    def get_bundle_dir(self) -> Path:
        return self.__bundle_dir

    def get_backups_dir(self) -> Path:
        return self.__backups_dir

    def get_snapshot_dir(self, snapshot_date: SnapshotDate) -> SnapshotDir:
        return SnapshotDir(self.__history_dir / snapshot_date.isoformat())

    def list_snapshot_dirs(self) -> list[SnapshotDir]:
        snapshot_dirs: list[SnapshotDir] = []
        if self.__history_dir.exists():
            for sub_dir in self.__history_dir.iterdir():
                if sub_dir.is_dir():
                    snapshot_dirs.append(SnapshotDir(sub_dir))
                else:
                    log.info(f"Skipping {sub_dir}")
        snapshot_dirs.sort()
        return snapshot_dirs

    def list_sampled_snapshot_dirs(self) -> list[SnapshotDir]:
        snapshot_dirs: list[SnapshotDir] = self.list_snapshot_dirs()
        if self.__max_snapshots is None:
            return snapshot_dirs
        sampled: list[SnapshotDir] = snapshot_dirs[-self.__max_snapshots:]
        log.info(f"Snapshot sample: processing {len(sampled)} of {len(snapshot_dirs)} snapshots")
        return sampled

    def get_latest_snapshot_dir(self) -> Optional[SnapshotDir]:
        snapshot_dirs: list[SnapshotDir] = self.list_snapshot_dirs()
        if len(snapshot_dirs) == 0:
            return None
        return snapshot_dirs[len(snapshot_dirs) - 1]

    def prune_incremental_snapshots(self, before: SnapshotDate, keep: Optional[SnapshotDate]) -> None:
        for snapshot_dir in self.list_snapshot_dirs():
            snapshot_date: SnapshotDate = snapshot_dir.snapshot_dir_to_snapshot_date()
            if snapshot_date < before and snapshot_date != keep and snapshot_dir.is_incremental():
                shutil.rmtree(snapshot_dir.get_path())
                log.info(f"Deleted incremental snapshot {snapshot_date}: superseded by {before}")

    def get_previous_snapshot_dir(self, snapshot_date: SnapshotDate) -> Optional[SnapshotDir]:
        previous: Optional[SnapshotDir] = None
        for snapshot_dir in self.list_snapshot_dirs():  # sorted ascending by date
            if snapshot_dir.snapshot_dir_to_snapshot_date() < snapshot_date:
                previous = snapshot_dir
            else:
                break
        return previous
