import json
import logging
import shutil
from logging import Logger
from pathlib import Path
from typing import Optional

from anki_addons_dataset.collector.anki_versions_collector import AnkiVersionsCollector
from anki_addons_dataset.collector.incremental.changed_addon_detector import ChangedAddonDetector, ChangedAddons
from anki_addons_dataset.common.data_types import AddonHeader, AddonId, GithubRepo, TopicId
from anki_addons_dataset.common.working_dir import SnapshotDir

log: Logger = logging.getLogger(__name__)

TopicActivity = tuple[Optional[str], Optional[int]]


class IncrementalSeeder:
    def __init__(self, previous_snapshot_dir: SnapshotDir, snapshot_dir: SnapshotDir) -> None:
        self.__previous_snapshot_dir: SnapshotDir = previous_snapshot_dir
        self.__snapshot_dir: SnapshotDir = snapshot_dir

    def mark(self) -> None:
        self.__write_incremental_file(None)

    def seed(self, headers: list[AddonHeader]) -> ChangedAddons:
        changed: ChangedAddons = ChangedAddonDetector.detect(self.__previous_snapshot_dir, headers)
        changed_ids: set[AddonId] = changed.changed_ids()
        previous_page_dir: Path = self.__previous_snapshot_dir.get_addon_page_dir()
        addon_pages: list[Path] = [previous_page_dir / f"{header.id}.html"
                                   for header in headers if header.id not in changed_ids]
        addon_page_count: int = self.__copy(addon_pages, self.__snapshot_dir.get_addon_page_dir())
        author_pages: list[Path] = sorted(self.__previous_snapshot_dir.get_author_page_dir().glob("*.html"))
        author_page_count: int = self.__copy(author_pages, self.__snapshot_dir.get_author_page_dir())
        self.__write_incremental_file(changed_ids)
        log.info(f"Incremental download from {self.__previous_snapshot_dir.snapshot_dir_to_snapshot_date()}: "
                 f"{len(changed_ids)} of {len(headers)} addons changed "
                 f"(new {len(changed.new)}, modified {len(changed.modified)}), "
                 f"copied {addon_page_count} addon pages and {author_page_count} author pages")
        return changed

    def seed_github(self, unchanged_repos: set[GithubRepo], changed_repos: set[GithubRepo]) -> None:
        previous_github_dir: Path = self.__previous_snapshot_dir.get_github_dir()
        github_dir: Path = self.__snapshot_dir.get_github_dir()
        copied_count: int = 0
        for repo in sorted(unchanged_repos - changed_repos - {AnkiVersionsCollector.anki_repo},
                           key=lambda github_repo: github_repo.get_id()):
            previous_repo_dir: Path = previous_github_dir / repo.user / repo.repo_name
            if previous_repo_dir.is_dir() and self.__copy(sorted(previous_repo_dir.iterdir()),
                                                          github_dir / repo.user / repo.repo_name) > 0:
                copied_count += 1
        log.info(f"Copied {copied_count} GitHub repos from "
                 f"{self.__previous_snapshot_dir.snapshot_dir_to_snapshot_date()}; "
                 f"{len(changed_repos)} repos linked by changed addons are fetched")

    def seed_forum(self, unchanged_topics: set[TopicId], changed_topics: set[TopicId]) -> None:
        category_activity: dict[TopicId, TopicActivity] = self.__category_activity()
        previous_topic_dir: Path = self.__previous_snapshot_dir.get_forum_topic_dir()
        topic_files: list[Path] = []
        new_count: int = 0
        bumped_count: int = 0
        for topic_id in sorted((unchanged_topics | category_activity.keys()) - changed_topics):
            topic_file: Path = previous_topic_dir / f"{topic_id}.json"
            if not topic_file.is_file():
                if topic_id in category_activity:
                    new_count += 1
                continue
            if topic_id in category_activity and self.__topic_activity(topic_file) != category_activity[topic_id]:
                bumped_count += 1
            else:
                topic_files.append(topic_file)
        copied_count: int = self.__copy(topic_files, self.__snapshot_dir.get_forum_topic_dir())
        log.info(f"Copied {copied_count} forum topics from "
                 f"{self.__previous_snapshot_dir.snapshot_dir_to_snapshot_date()}; "
                 f"{new_count} new topics, {bumped_count} topics with new posts and {len(changed_topics)} topics "
                 f"linked by changed addons are fetched")

    def __category_activity(self) -> dict[TopicId, TopicActivity]:
        category_file: Path = self.__snapshot_dir.get_forum_category_file()
        if not category_file.is_file():
            return {}
        return {TopicId(topic['id']): (topic.get('last_posted_at'), topic.get('posts_count'))
                for topic in json.loads(category_file.read_text())}

    @staticmethod
    def __topic_activity(topic_file: Path) -> TopicActivity:
        topic_json: str = topic_file.read_text()
        if topic_json == "None":
            return None, None
        topic: dict = json.loads(topic_json)
        return topic.get('last_posted_at'), topic.get('posts_count')

    @staticmethod
    def __copy(files: list[Path], dest_dir: Path) -> int:
        dest_dir.mkdir(parents=True, exist_ok=True)
        copied_count: int = 0
        for file in files:
            dest_file: Path = dest_dir / file.name
            if not dest_file.exists():
                shutil.copy2(file, dest_file)
                copied_count += 1
        return copied_count

    def __write_incremental_file(self, changed_ids: Optional[set[AddonId]]) -> None:
        content: dict[str, object] = {"base": self.__previous_snapshot_dir.snapshot_dir_to_snapshot_date().isoformat()}
        if changed_ids is not None:
            content["changed"] = sorted(changed_ids)
        self.__snapshot_dir.get_incremental_file().write_text(json.dumps(content, indent=2))
