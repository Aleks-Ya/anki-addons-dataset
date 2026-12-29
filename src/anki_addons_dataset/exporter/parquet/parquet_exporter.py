import dataclasses
from pathlib import Path
from typing import Any, Optional
import logging
from logging import Logger

import pyarrow
import pyarrow.parquet
from pandas import DataFrame

from anki_addons_dataset.common.data_types import AddonInfos, DatasetSnapshotMetadata, RawMetadata, \
    AiTagDefinition, AnkiRelease, AuthorRow, PackageRow, PackageScan, ReviewRow
from anki_addons_dataset.exporter.exporter import Exporter
from anki_addons_dataset.exporter.json_addon_info import JsonAddonInfo, Details
from anki_addons_dataset.exporter.parquet.arrow_schema import ArrowSchema

log: Logger = logging.getLogger(__name__)


class ParquetExporter(Exporter):
    def __init__(self, final_dir: Path):
        super().__init__(final_dir / "parquet")

    def export_addon_infos(self, addon_infos: AddonInfos, dataset_snapshot_metadata: DatasetSnapshotMetadata,
                           raw_metadata: RawMetadata) -> None:
        json_list: list[Details] = JsonAddonInfo.addon_infos_to_json(addon_infos)
        output_file: Path = self._final_dir / "data.parquet"
        table: pyarrow.Table = pyarrow.Table.from_pylist([dataclasses.asdict(details) for details in json_list],
                                                         schema=ArrowSchema.of(Details))
        pyarrow.parquet.write_table(table, output_file, compression="zstd")
        log.info(f"Write Parquet to file: {output_file}")

    def export_tags(self, tags: list[AiTagDefinition], dataset_snapshot_metadata: DatasetSnapshotMetadata,
                    raw_metadata: RawMetadata) -> None:
        output_file: Path = self._final_dir / "tags.parquet"
        table: pyarrow.Table = pyarrow.Table.from_pylist([dataclasses.asdict(tag) for tag in tags],
                                                         schema=ArrowSchema.of(AiTagDefinition))
        pyarrow.parquet.write_table(table, output_file, compression="zstd")
        log.info(f"Write Parquet to file: {output_file}")

    def export_anki_versions(self, anki_versions: list[AnkiRelease], dataset_snapshot_metadata: DatasetSnapshotMetadata,
                             raw_metadata: RawMetadata) -> None:
        output_file: Path = self._final_dir / "anki_versions.parquet"
        schema: pyarrow.Schema = pyarrow.schema([("version", pyarrow.string()), ("point_version", pyarrow.int64()),
                                                 ("release_date", pyarrow.date32())])
        DataFrame([dataclasses.asdict(anki_version) for anki_version in anki_versions], columns=schema.names) \
            .to_parquet(output_file, compression="zstd", schema=schema)
        log.info(f"Write Parquet to file: {output_file}")

    def export_reviews(self, reviews: list[ReviewRow]) -> None:
        output_file: Path = self._final_dir / "reviews.parquet"
        schema: pyarrow.Schema = pyarrow.schema([
            ("addon_id", pyarrow.int64()), ("date", pyarrow.date32()), ("vote", pyarrow.string()),
            ("text", pyarrow.string()), ("author_reply", pyarrow.string())])
        DataFrame([{"addon_id": review.addon_id, **dataclasses.asdict(review.review)} for review in reviews],
                  columns=schema.names) \
            .to_parquet(output_file, compression="zstd", schema=schema)
        log.info(f"Write Parquet to file: {output_file}")

    def export_packages(self, packages: list[PackageRow]) -> None:
        output_file: Path = self._final_dir / "packages.parquet"
        schema: pyarrow.Schema = pyarrow.schema([
            ("addon_id", pyarrow.int64()), ("file_name", pyarrow.string()), ("min_point_version", pyarrow.int64()),
            ("updated", pyarrow.date32()), ("size_bytes", pyarrow.int64()), ("manifest_json", pyarrow.string()),
            ("config_json", pyarrow.string()), ("file_count", pyarrow.int64()),
            ("uncompressed_bytes", pyarrow.int64()), ("python_file_count", pyarrow.int64()),
            ("python_lines", pyarrow.int64()), ("files", pyarrow.list_(pyarrow.string())),
            ("language_bytes",
             pyarrow.list_(pyarrow.struct([("name", pyarrow.string()), ("bytes", pyarrow.int64())]))),
            ("clamav_signatures", pyarrow.list_(pyarrow.string())), ("clamav_database_version", pyarrow.int64()),
            ("license", pyarrow.string()), ("license_source", pyarrow.string()), ("license_file", pyarrow.string())])
        DataFrame([self.__package_record(package) for package in packages], columns=schema.names) \
            .to_parquet(output_file, compression="zstd", schema=schema)
        log.info(f"Write Parquet to file: {output_file}")

    def export_authors(self, authors: list[AuthorRow]) -> None:
        output_file: Path = self._final_dir / "authors.parquet"
        schema: pyarrow.Schema = pyarrow.schema([
            ("author_id", pyarrow.int64()), ("addon_count", pyarrow.int64()),
            ("addon_ids", pyarrow.list_(pyarrow.int64())), ("forked_addon_count", pyarrow.int64()),
            ("shared_item_count", pyarrow.int64()), ("likes", pyarrow.int64()), ("dislikes", pyarrow.int64()),
            ("first_update", pyarrow.date32()), ("last_update", pyarrow.date32()),
            ("anki_contributions", pyarrow.int64()), ("github_account", pyarrow.string())])
        table: pyarrow.Table = pyarrow.Table.from_pylist([dataclasses.asdict(author) for author in authors],
                                                         schema=schema)
        pyarrow.parquet.write_table(table, output_file, compression="zstd")
        log.info(f"Write Parquet to file: {output_file}")

    @staticmethod
    def __package_record(package: PackageRow) -> dict[str, Any]:
        record: dict[str, Any] = {"addon_id": package.addon_id, **dataclasses.asdict(package.package)}
        record["language_bytes"] = [{"name": name, "bytes": count}
                                    for name, count in package.package.language_bytes.items()]
        scan: Optional[PackageScan] = package.package.scan
        record["clamav_signatures"] = scan.signatures if scan is not None else None
        record["clamav_database_version"] = scan.database_version if scan is not None else None
        record["license_source"] = str(package.package.license_source) if package.package.license_source else None
        return record
