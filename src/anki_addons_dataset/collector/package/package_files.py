from pathlib import Path
from typing import Optional

from anki_addons_dataset.collector.package.package_cache_index import PackageKey
from anki_addons_dataset.common.data_types import AddonId, AnkiPointVersion


class PackageFiles:

    @staticmethod
    def newest(package_dir: Path, addon_id: AddonId) -> list[tuple[PackageKey, Path]]:
        newest: dict[AnkiPointVersion, tuple[PackageKey, Path]] = {}
        for file in sorted((package_dir / str(addon_id)).glob("*.ankiaddon")):
            key: Optional[PackageKey] = PackageKey.from_file(file)
            if key is None:
                continue
            current: Optional[tuple[PackageKey, Path]] = newest.get(key.min_point_version)
            if current is None or key.updated >= current[0].updated:
                newest[key.min_point_version] = (key, file)
        return [newest[min_point_version] for min_point_version in sorted(newest)]
