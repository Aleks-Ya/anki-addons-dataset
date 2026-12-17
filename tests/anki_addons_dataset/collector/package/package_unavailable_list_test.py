import json
from datetime import date

from anki_addons_dataset.collector.package.package_cache_index import PackageKey
from anki_addons_dataset.collector.package.package_unavailable_list import PackageUnavailableList
from anki_addons_dataset.common.data_types import AddonId, AnkiPointVersion
from anki_addons_dataset.common.working_dir import SnapshotDir


def test_write_then_read_returns_the_keys(snapshot_dir: SnapshotDir):
    keys: set[PackageKey] = {PackageKey(AddonId(200), AnkiPointVersion(0), date(2018, 12, 27)),
                             PackageKey(AddonId(100), AnkiPointVersion(24), date(2020, 5, 21))}

    PackageUnavailableList.write(snapshot_dir, keys)

    assert PackageUnavailableList.read(snapshot_dir) == keys
    assert json.loads(snapshot_dir.get_package_unavailable_file().read_text()) == [
        {"addon_id": 100, "min_point_version": 24, "updated": "2020-05-21"},
        {"addon_id": 200, "min_point_version": 0, "updated": "2018-12-27"}]


def test_read_without_a_file_is_empty(snapshot_dir: SnapshotDir):
    assert PackageUnavailableList.read(snapshot_dir) == frozenset()
