import json
from datetime import date
from pathlib import Path
from typing import Any, Iterable

from anki_addons_dataset.collector.package.package_cache_index import PackageKey
from anki_addons_dataset.common.data_types import AddonId, AnkiPointVersion
from anki_addons_dataset.common.working_dir import SnapshotDir


class PackageUnavailableList:

    @staticmethod
    def write(snapshot_dir: SnapshotDir, keys: Iterable[PackageKey]) -> None:
        entries: list[dict[str, Any]] = [
            {"addon_id": key.addon_id, "min_point_version": key.min_point_version, "updated": key.updated.isoformat()}
            for key in sorted(keys, key=lambda k: (k.addon_id, k.min_point_version, k.updated))]
        snapshot_dir.get_package_unavailable_file().write_text(json.dumps(entries, indent=2))

    @staticmethod
    def read(snapshot_dir: SnapshotDir) -> frozenset[PackageKey]:
        list_file: Path = snapshot_dir.get_package_unavailable_file()
        if not list_file.exists():
            return frozenset()
        return frozenset(PackageKey(AddonId(entry["addon_id"]), AnkiPointVersion(entry["min_point_version"]),
                                    date.fromisoformat(entry["updated"]))
                         for entry in json.loads(list_file.read_text()))
