import copy
from datetime import date
from pathlib import Path

import pytest

from anki_addons_dataset.collector.ankiweb.addons_page_parser import AddonsPageParser
from anki_addons_dataset.collector.incremental.changed_addon_detector import ChangedAddonDetector, ChangedAddons
from anki_addons_dataset.common.data_types import AddonHeader, AddonId, AddonRating, AddonTitle, AnkiVersion, \
    HtmlStr, SnapshotDate, UpdateDate
from anki_addons_dataset.common.working_dir import SnapshotDir, WorkingDir

__ADDONS_PAGE: Path = Path(__file__).parent.parent / "ankiweb" / "addons_page.html"
__BASE: SnapshotDate = SnapshotDate(date(2026, 1, 1))


def __other(addon_header: AddonHeader, addon_id: int) -> AddonHeader:
    return copy.replace(addon_header, id=AddonId(addon_id))


def test_unchanged_addon(addon_header: AddonHeader):
    changed: ChangedAddons = ChangedAddonDetector.compare([addon_header], [addon_header], {addon_header.id}, __BASE)
    assert changed == ChangedAddons([], [], [])
    assert changed.changed_ids() == set()


def test_new_addon(addon_header: AddonHeader):
    new_header: AddonHeader = __other(addon_header, 2)
    changed: ChangedAddons = ChangedAddonDetector.compare(
        [addon_header], [addon_header, new_header], {addon_header.id}, __BASE)
    assert changed == ChangedAddons([AddonId(2)], [], [])


def test_removed_addon(addon_header: AddonHeader):
    removed_header: AddonHeader = __other(addon_header, 2)
    changed: ChangedAddons = ChangedAddonDetector.compare(
        [addon_header, removed_header], [addon_header], {addon_header.id, removed_header.id}, __BASE)
    assert changed == ChangedAddons([], [], [AddonId(2)])
    assert changed.changed_ids() == set()


@pytest.mark.parametrize("field, value", [
    ("title", AddonTitle("Renamed")),
    ("rating", AddonRating(5)),
    ("update_date", UpdateDate(date(2025, 6, 1))),
    ("anki_version", AnkiVersion("25.09.3~")),
])
def test_modified_addon(addon_header: AddonHeader, field: str, value: object):
    current: AddonHeader = copy.replace(addon_header, **{field: value})
    changed: ChangedAddons = ChangedAddonDetector.compare([addon_header], [current], {addon_header.id}, __BASE)
    assert changed == ChangedAddons([], [addon_header.id], [])


@pytest.mark.parametrize("update_date, is_modified", [
    (date(2026, 1, 2), True),
    (date(2026, 1, 1), True),
    (date(2025, 12, 31), True),
    (date(2025, 12, 30), False),
])
def test_addon_updated_near_the_base_date_is_modified(addon_header: AddonHeader, update_date: date,
                                                      is_modified: bool):
    header: AddonHeader = copy.replace(addon_header, update_date=UpdateDate(update_date))
    changed: ChangedAddons = ChangedAddonDetector.compare([header], [header], {header.id}, __BASE)
    assert changed == ChangedAddons([], [header.id] if is_modified else [], [])


def test_addon_without_previous_page_is_modified(addon_header: AddonHeader):
    changed: ChangedAddons = ChangedAddonDetector.compare([addon_header], [addon_header], set(), __BASE)
    assert changed == ChangedAddons([], [addon_header.id], [])


def test_ids_are_sorted_and_changed_ids_join_new_and_modified(addon_header: AddonHeader):
    previous: list[AddonHeader] = [__other(addon_header, 30), __other(addon_header, 10), __other(addon_header, 20)]
    current: list[AddonHeader] = [__other(addon_header, 5), __other(addon_header, 1),
                                  copy.replace(__other(addon_header, 20), rating=AddonRating(9)),
                                  copy.replace(__other(addon_header, 10), rating=AddonRating(9))]
    changed: ChangedAddons = ChangedAddonDetector.compare(previous, current, {AddonId(10), AddonId(20)}, __BASE)
    assert changed == ChangedAddons([AddonId(1), AddonId(5)], [AddonId(10), AddonId(20)], [AddonId(30)])
    assert changed.changed_ids() == {AddonId(1), AddonId(5), AddonId(10), AddonId(20)}


def test_detect_reads_the_previous_snapshot(working_dir: WorkingDir):
    previous_dir: SnapshotDir = working_dir.get_snapshot_dir(SnapshotDate(date(2026, 1, 1))).create()
    previous_dir.get_addons_page_file().parent.mkdir(parents=True)
    previous_dir.get_addons_page_file().write_text(__ADDONS_PAGE.read_text())
    previous_dir.get_addon_page_dir().mkdir()
    (previous_dir.get_addon_page_dir() / "1188705668.html").write_text("<html></html>")
    (previous_dir.get_addon_page_dir() / "1908235722.html").write_text("<html></html>")
    note_size, ankimon = AddonsPageParser.parse_addons_page(HtmlStr(__ADDONS_PAGE.read_text()))
    current: list[AddonHeader] = [copy.replace(note_size, rating=AddonRating(13)), __other(note_size, 7)]

    changed: ChangedAddons = ChangedAddonDetector.detect(previous_dir, current)

    assert changed == ChangedAddons([AddonId(7)], [note_size.id], [ankimon.id])
