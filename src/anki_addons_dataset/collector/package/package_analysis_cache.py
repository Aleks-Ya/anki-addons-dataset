import dataclasses
import json
import logging
import threading
from logging import Logger
from pathlib import Path
from typing import Any

from anki_addons_dataset.collector.package.package_analysis import PackageAnalysis
from anki_addons_dataset.common.data_types import PackageLicenseSource

log: Logger = logging.getLogger(__name__)


class PackageAnalysisCache:
    __file_prefix: str = "package-analysis-"
    __file_name_field: str = "file_name"
    __analysis_field: str = "analysis"

    def __init__(self, cache_dir: Path, fingerprint: str) -> None:
        self.__cache_dir: Path = cache_dir
        self.__cache_file: Path = cache_dir / f"{PackageAnalysisCache.__file_prefix}{fingerprint}.jsonl"
        self.__lock: threading.Lock = threading.Lock()

    def load(self) -> dict[str, PackageAnalysis]:
        for stale_file in self.__cache_dir.glob(f"{PackageAnalysisCache.__file_prefix}*.jsonl"):
            if stale_file != self.__cache_file:
                log.info(f"Deleting package analysis cache made by other analysis code: {stale_file}")
                stale_file.unlink()
        if not self.__cache_file.exists():
            return {}
        analyses: dict[str, PackageAnalysis] = {}
        for line_number, line in enumerate(self.__cache_file.read_text(encoding="utf-8").splitlines(), start=1):
            if not line.strip():
                continue
            try:
                record: dict[str, Any] = json.loads(line)
                analyses[record[PackageAnalysisCache.__file_name_field]] = PackageAnalysisCache.__analysis(
                    record[PackageAnalysisCache.__analysis_field])
            except Exception as e:
                log.warning(f"Skipping unreadable package analysis cache line {line_number} "
                            f"in {self.__cache_file}: {e}")
        return analyses

    def put(self, file_name: str, analysis: PackageAnalysis) -> None:
        line: str = json.dumps({PackageAnalysisCache.__file_name_field: file_name,
                                PackageAnalysisCache.__analysis_field: dataclasses.asdict(analysis)},
                               ensure_ascii=False)
        with self.__lock:
            self.__cache_dir.mkdir(parents=True, exist_ok=True)
            with self.__cache_file.open("a", encoding="utf-8") as cache:
                cache.write(f"{line}\n")

    @staticmethod
    def __analysis(fields: dict[str, Any]) -> PackageAnalysis:
        license_source: Any = fields["license_source"]
        return PackageAnalysis(**{**fields, "license_source": PackageLicenseSource(license_source)
                                  if license_source is not None else None})
