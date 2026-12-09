from dataclasses import dataclass
from datetime import date, timedelta
from pathlib import Path
from typing import Optional

from anki_addons_dataset.collector.ankiweb.addons_page_parser import AddonsPageParser
from anki_addons_dataset.common.data_types import AddonHeader, AddonId, HtmlStr, SnapshotDate
from anki_addons_dataset.common.working_dir import SnapshotDir


@dataclass(frozen=True)
class ChangedAddons:
    new: list[AddonId]
    modified: list[AddonId]
    removed: list[AddonId]

    def changed_ids(self) -> set[AddonId]:
        return set(self.new) | set(self.modified)


class ChangedAddonDetector:
    __recent_update_margin: timedelta = timedelta(days=1)

    @staticmethod
    def detect(previous_snapshot_dir: SnapshotDir, current: list[AddonHeader]) -> ChangedAddons:
        previous_page: Path = previous_snapshot_dir.get_addons_page_file()
        previous: list[AddonHeader] = AddonsPageParser.parse_addons_page(HtmlStr(previous_page.read_text()))
        previous_page_ids: set[AddonId] = {AddonId(int(file.stem))
                                           for file in previous_snapshot_dir.get_addon_page_dir().glob("*.html")}
        base_date: SnapshotDate = previous_snapshot_dir.snapshot_dir_to_snapshot_date()
        return ChangedAddonDetector.compare(previous, current, previous_page_ids, base_date)

    @staticmethod
    def compare(previous: list[AddonHeader], current: list[AddonHeader],
                previous_page_ids: set[AddonId], base_date: SnapshotDate) -> ChangedAddons:
        previous_by_id: dict[AddonId, AddonHeader] = {header.id: header for header in previous}
        current_ids: set[AddonId] = {header.id for header in current}
        recent_update_start: date = base_date - ChangedAddonDetector.__recent_update_margin
        new: list[AddonId] = []
        modified: list[AddonId] = []
        for header in current:
            previous_header: Optional[AddonHeader] = previous_by_id.get(header.id)
            if previous_header is None:
                new.append(header.id)
            elif (header.id not in previous_page_ids
                  or header.update_date >= recent_update_start
                  or ChangedAddonDetector.__differs(previous_header, header)):
                modified.append(header.id)
        removed: list[AddonId] = [addon_id for addon_id in previous_by_id if addon_id not in current_ids]
        return ChangedAddons(sorted(new), sorted(modified), sorted(removed))

    @staticmethod
    def __differs(previous: AddonHeader, current: AddonHeader) -> bool:
        return (previous.title != current.title
                or previous.rating != current.rating
                or previous.update_date != current.update_date
                or previous.anki_version != current.anki_version)
