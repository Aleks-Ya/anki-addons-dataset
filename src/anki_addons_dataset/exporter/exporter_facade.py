from pathlib import Path
from typing import Optional

from anki_addons_dataset.common.data_types import AddonInfos, AiTagDefinition, AnkiRelease, AuthorRow, PackageRow, \
    ReviewRow
from anki_addons_dataset.common.working_dir import SnapshotDir
from anki_addons_dataset.exporter.parquet.parquet_exporter import ParquetExporter


class ExporterFacade:
    def __init__(self, snapshot_dir: SnapshotDir):
        final_dir: Path = snapshot_dir.get_final_dir()
        self.parquet_exporter: ParquetExporter = ParquetExporter(final_dir)

    def export_all(self, addon_infos: AddonInfos, tags: list[AiTagDefinition],
                   anki_versions: Optional[list[AnkiRelease]], reviews: list[ReviewRow], packages: list[PackageRow],
                   authors: list[AuthorRow]) -> None:
        self.parquet_exporter.export_addon_infos(addon_infos)
        self.parquet_exporter.export_tags(tags)
        if anki_versions is not None:
            self.parquet_exporter.export_anki_versions(anki_versions)
        self.parquet_exporter.export_reviews(reviews)
        self.parquet_exporter.export_packages(packages)
        self.parquet_exporter.export_authors(authors)
