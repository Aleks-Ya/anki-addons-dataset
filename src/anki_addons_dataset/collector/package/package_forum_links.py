import logging
import re
import zlib
from dataclasses import dataclass, field
from logging import Logger
from pathlib import Path
from zipfile import BadZipFile, LargeZipFile, ZipFile, ZipInfo

from anki_addons_dataset.collector.package.package_cache_index import PackageKey
from anki_addons_dataset.collector.package.package_files import PackageFiles
from anki_addons_dataset.common.data_types import AddonId, TopicId
from anki_addons_dataset.common.working_dir import SnapshotDir

log: Logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class PackageTopicLink:
    topic_id: TopicId
    count: int
    contexts: list[str] = field(default_factory=list)


class PackageForumLinks:
    __topic_link: re.Pattern[bytes] = re.compile(rb"forums\.ankiweb\.net/t/(?:[^/\s\"'<>)\\]+/)?(\d+)")
    __text_extensions: frozenset[str] = frozenset(
        {".py", ".md", ".txt", ".json", ".json5", ".js", ".html", ".htm", ".rst", ".cfg", ".ini", ".toml", ".yaml",
         ".yml"})
    __max_read_bytes: int = 5_000_000
    __context_margin: int = 100
    __max_contexts: int = 3

    def __init__(self, snapshot_dir: SnapshotDir) -> None:
        self.__package_dir: Path = snapshot_dir.get_package_dir()

    def topic_links(self, addon_id: AddonId) -> list[PackageTopicLink]:
        files: list[tuple[PackageKey, Path]] = PackageFiles.newest(self.__package_dir, addon_id)
        if not files:
            return []
        package_file: Path = files[-1][1]
        try:
            with ZipFile(package_file) as archive:
                counts, contexts = self.__read_links(archive)
        except (BadZipFile, LargeZipFile, zlib.error, EOFError, OSError, NotImplementedError) as e:
            log.debug(f"Cannot read the forum links of package {package_file}: {e}")
            return []
        links: list[PackageTopicLink] = [PackageTopicLink(topic_id, count, contexts[topic_id])
                                         for topic_id, count in counts.items()]
        return sorted(links, key=lambda link: (-link.count, link.topic_id))

    def __read_links(self, archive: ZipFile) -> tuple[dict[TopicId, int], dict[TopicId, list[str]]]:
        counts: dict[TopicId, int] = {}
        contexts: dict[TopicId, list[str]] = {}
        for entry in sorted(archive.infolist(), key=lambda info: info.filename):
            if not self.__is_text(entry):
                continue
            content: bytes = archive.read(entry)
            for match in self.__topic_link.finditer(content):
                topic_id: TopicId = TopicId(int(match.group(1)))
                counts[topic_id] = counts.get(topic_id, 0) + 1
                topic_contexts: list[str] = contexts.setdefault(topic_id, [])
                if len(topic_contexts) < self.__max_contexts:
                    topic_contexts.append(self.__context(entry.filename, content, match.start(), match.end()))
        return counts, contexts

    def __is_text(self, entry: ZipInfo) -> bool:
        name: str = entry.filename
        base_name: str = name.rsplit("/", 1)[-1]
        if entry.is_dir() or name.startswith("__MACOSX/") or base_name.startswith("._"):
            return False
        return 0 < entry.file_size <= self.__max_read_bytes and Path(base_name).suffix.lower() in self.__text_extensions

    def __context(self, file_name: str, content: bytes, start: int, end: int) -> str:
        line_end: int = content.find(b"\n", end)
        context_start: int = max(content.rfind(b"\n", 0, start) + 1, start - self.__context_margin)
        context_end: int = min(line_end if line_end >= 0 else len(content), end + self.__context_margin)
        line: str = content[context_start:context_end].decode("utf-8", errors="replace").strip()
        return f"{file_name}: {line}"
