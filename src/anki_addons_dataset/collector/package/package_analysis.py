from dataclasses import dataclass
from typing import Optional

from anki_addons_dataset.common.data_types import LanguageName, PackageLicenseSource, SpdxLicense


@dataclass(frozen=True)
class PackageAnalysis:
    manifest_json: Optional[str]
    config_json: Optional[str]
    file_count: int
    uncompressed_bytes: int
    python_file_count: int
    python_lines: int
    files: list[str]
    language_bytes: dict[LanguageName, int]
    license: Optional[SpdxLicense]
    license_source: Optional[PackageLicenseSource]
    license_file: Optional[str]
