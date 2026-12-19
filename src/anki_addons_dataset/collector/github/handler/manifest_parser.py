import json
from typing import Any, Optional

from anki_addons_dataset.common.data_types import AddonManifest, AnkiPointVersion, URL


class MalformedManifestError(Exception):
    pass


class ManifestParser:
    """Parses an Anki addon `manifest.json` body into an AddonManifest (None when empty or not an object).

    Raises MalformedManifestError for invalid JSON or a non-string `package`/`name`/`homepage`."""

    @staticmethod
    def parse(content: Optional[str]) -> Optional[AddonManifest]:
        if not content:
            return None
        try:
            data: dict[str, Any] = json.loads(content)
        except ValueError as e:  # json.JSONDecodeError subclasses ValueError
            raise MalformedManifestError("invalid JSON") from e
        if not isinstance(data, dict):
            return None
        # Per the Anki spec, `package` (the add-on folder name) and `name` are required strings.
        # A manifest with a non-string value in a string field (e.g. an object) is malformed and
        # cannot be represented/exported, so ignore the whole manifest rather than coercing fields.
        package: Any = data.get("package")
        if not isinstance(package, str):
            raise MalformedManifestError("'package' is not a string")
        name: Any = data.get("name")
        homepage: Any = data.get("homepage")
        if not ManifestParser.__str_or_absent(name) or not ManifestParser.__str_or_absent(homepage):
            raise MalformedManifestError("a string field has a non-string value")
        conflicts: Any = data.get("conflicts", [])
        return AddonManifest(
            package=package,
            name=name,
            conflicts=[str(conflict) for conflict in conflicts] if isinstance(conflicts, list) else [],
            min_point_version=ManifestParser.__as_point_version(data.get("min_point_version")),
            max_point_version=ManifestParser.__as_point_version(data.get("max_point_version")),
            homepage=URL(homepage) if homepage is not None else None,
            mod=ManifestParser.__as_int(data.get("mod")),
        )

    @staticmethod
    def __as_int(value: Any) -> Optional[int]:
        return value if isinstance(value, int) else None

    @staticmethod
    def __as_point_version(value: Any) -> Optional[AnkiPointVersion]:
        return AnkiPointVersion(value) if isinstance(value, int) else None

    @staticmethod
    def __str_or_absent(value: Any) -> bool:
        return value is None or isinstance(value, str)
