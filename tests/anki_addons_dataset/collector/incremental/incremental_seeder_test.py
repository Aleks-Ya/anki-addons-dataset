import copy
import json
import logging
from datetime import date
from pathlib import Path
from typing import Optional

import pytest

from anki_addons_dataset.collector.ankiweb.addons_page_parser import AddonsPageParser
from anki_addons_dataset.collector.incremental.changed_addon_detector import ChangedAddons
from anki_addons_dataset.collector.incremental.incremental_seeder import IncrementalSeeder
from anki_addons_dataset.common.data_types import AddonHeader, AddonId, AddonRating, HtmlStr, SnapshotDate, \
    GithubRepo, GithubRepoName, GithubUserName, TopicId
from anki_addons_dataset.common.working_dir import SnapshotDir, WorkingDir

__ADDONS_PAGE: Path = Path(__file__).parent.parent / "ankiweb" / "addons_page.html"
__ANKIMON: AddonId = AddonId(1908235722)
__NOTE_SIZE: AddonId = AddonId(1188705668)


@pytest.fixture
def previous_dir(working_dir: WorkingDir) -> SnapshotDir:
    previous: SnapshotDir = working_dir.get_snapshot_dir(SnapshotDate(date(2026, 1, 1))).create()
    previous.get_addons_page_file().parent.mkdir(parents=True)
    previous.get_addons_page_file().write_text(__ADDONS_PAGE.read_text())
    previous.get_addon_page_dir().mkdir()
    (previous.get_addon_page_dir() / f"{__ANKIMON}.html").write_text("previous ankimon")
    (previous.get_addon_page_dir() / f"{__NOTE_SIZE}.html").write_text("previous note size")
    return previous


@pytest.fixture
def current_dir(working_dir: WorkingDir) -> SnapshotDir:
    return working_dir.get_snapshot_dir(SnapshotDate(date(2026, 1, 2))).create()


@pytest.fixture
def headers() -> list[AddonHeader]:
    note_size, ankimon = AddonsPageParser.parse_addons_page(HtmlStr(__ADDONS_PAGE.read_text()))
    return [ankimon, copy.replace(note_size, rating=AddonRating(13)), copy.replace(note_size, id=AddonId(7))]


def test_seed_copies_the_pages_of_unchanged_addons(previous_dir: SnapshotDir, current_dir: SnapshotDir,
                                                   headers: list[AddonHeader]):
    previous_dir.get_author_page_dir().mkdir()
    (previous_dir.get_author_page_dir() / f"{__ANKIMON}.html").write_text("previous author page")

    changed: ChangedAddons = IncrementalSeeder(previous_dir, current_dir).seed(headers)

    assert changed == ChangedAddons([AddonId(7)], [__NOTE_SIZE], [])
    assert sorted(file.name for file in current_dir.get_addon_page_dir().iterdir()) == [f"{__ANKIMON}.html"]
    assert (current_dir.get_addon_page_dir() / f"{__ANKIMON}.html").read_text() == "previous ankimon"
    assert (current_dir.get_author_page_dir() / f"{__ANKIMON}.html").read_text() == "previous author page"
    assert json.loads(current_dir.get_incremental_file().read_text()) == {
        "base": "2026-01-01", "changed": [7, __NOTE_SIZE]}


def test_mark_writes_only_the_base(previous_dir: SnapshotDir, current_dir: SnapshotDir):
    IncrementalSeeder(previous_dir, current_dir).mark()

    assert json.loads(current_dir.get_incremental_file().read_text()) == {"base": "2026-01-01"}


def test_seed_keeps_the_pages_already_in_the_snapshot(previous_dir: SnapshotDir, current_dir: SnapshotDir,
                                                      headers: list[AddonHeader]):
    current_dir.get_addon_page_dir().mkdir(parents=True)
    (current_dir.get_addon_page_dir() / f"{__ANKIMON}.html").write_text("current ankimon")

    IncrementalSeeder(previous_dir, current_dir).seed(headers)

    assert (current_dir.get_addon_page_dir() / f"{__ANKIMON}.html").read_text() == "current ankimon"


def test_seed_without_previous_author_pages(previous_dir: SnapshotDir, current_dir: SnapshotDir,
                                            headers: list[AddonHeader]):
    IncrementalSeeder(previous_dir, current_dir).seed(headers)

    assert list(current_dir.get_author_page_dir().iterdir()) == []


def __github_repo(user: str, name: str) -> GithubRepo:
    return GithubRepo(GithubUserName(user), GithubRepoName(name))


def __write(snapshot_dir: SnapshotDir, relative_path: str, content: str) -> None:
    file: Path = snapshot_dir.get_github_dir() / relative_path
    file.parent.mkdir(parents=True, exist_ok=True)
    file.write_text(content)


def test_seed_github_copies_the_repos_only_unchanged_addons_link(previous_dir: SnapshotDir, current_dir: SnapshotDir):
    __write(previous_dir, "a/one/info.json", "previous info")
    __write(previous_dir, "a/one/info.etag", "etag")
    __write(previous_dir, "a/one/readme.json", "previous readme")
    __write(previous_dir, "b/two/NOT_FOUND_404", "")
    __write(previous_dir, "c/shared/info.json", "previous shared")
    __write(previous_dir, "ankitects/anki/tags.json", "previous tags")
    __write(current_dir, "a/one/readme.json", "current readme")
    unchanged: set[GithubRepo] = {__github_repo("a", "one"), __github_repo("b", "two"), __github_repo("c", "shared"),
                                  __github_repo("ankitects", "anki"), __github_repo("d", "missing")}

    IncrementalSeeder(previous_dir, current_dir).seed_github(unchanged, {__github_repo("c", "shared")})

    github_dir: Path = current_dir.get_github_dir()
    assert sorted(file.relative_to(github_dir).as_posix() for file in github_dir.rglob("*") if file.is_file()) == [
        "a/one/info.etag", "a/one/info.json", "a/one/readme.json", "b/two/NOT_FOUND_404"]
    assert (github_dir / "a/one/readme.json").read_text() == "current readme"


def test_seed_github_counts_only_the_repos_it_copies(previous_dir: SnapshotDir, current_dir: SnapshotDir,
                                                     caplog: pytest.LogCaptureFixture):
    __write(previous_dir, "a/one/info.json", "previous info")
    seeder: IncrementalSeeder = IncrementalSeeder(previous_dir, current_dir)
    caplog.set_level(logging.INFO)

    seeder.seed_github({__github_repo("a", "one")}, set())
    seeder.seed_github({__github_repo("a", "one")}, set())

    assert [record.getMessage() for record in caplog.records if "GitHub repos" in record.getMessage()] == [
        "Copied 1 GitHub repos from 2026-01-01; 0 repos linked by changed addons are fetched",
        "Copied 0 GitHub repos from 2026-01-01; 0 repos linked by changed addons are fetched"]


def __topic(topic_id: int, last_posted_at: str, posts_count: int) -> dict[str, object]:
    return {"id": topic_id, "last_posted_at": last_posted_at, "posts_count": posts_count}


def __write_previous_topics(snapshot_dir: SnapshotDir, topics: dict[int, Optional[dict[str, object]]]) -> Path:
    topic_dir: Path = snapshot_dir.get_forum_topic_dir()
    topic_dir.mkdir(parents=True, exist_ok=True)
    for topic_id, topic in topics.items():
        (topic_dir / f"{topic_id}.json").write_text(json.dumps(topic) if topic is not None else "None")
    return topic_dir


def __write_category(snapshot_dir: SnapshotDir, topics: list[dict[str, object]]) -> None:
    category_file: Path = snapshot_dir.get_forum_category_file()
    category_file.parent.mkdir(parents=True, exist_ok=True)
    category_file.write_text(json.dumps(topics))


def __topic_names(snapshot_dir: SnapshotDir) -> list[str]:
    return sorted(file.name for file in snapshot_dir.get_forum_topic_dir().iterdir())


def test_seed_forum_copies_the_topics_only_unchanged_addons_link(previous_dir: SnapshotDir, current_dir: SnapshotDir):
    __write_previous_topics(previous_dir, {1: __topic(1, "2026-01-01", 1), 2: None, 3: __topic(3, "2026-01-01", 1)})
    topic_dir: Path = current_dir.get_forum_topic_dir()
    topic_dir.mkdir(parents=True)
    (topic_dir / "1.json").write_text("current 1")

    IncrementalSeeder(previous_dir, current_dir).seed_forum(
        {TopicId(1), TopicId(2), TopicId(3), TopicId(4)}, {TopicId(3)})

    assert __topic_names(current_dir) == ["1.json", "2.json"]
    assert (topic_dir / "1.json").read_text() == "current 1"
    assert (topic_dir / "2.json").read_text() == "None"


def test_seed_forum_fetches_a_linked_topic_with_new_posts(previous_dir: SnapshotDir, current_dir: SnapshotDir,
                                                          caplog: pytest.LogCaptureFixture):
    __write_previous_topics(previous_dir, {1: __topic(1, "2026-01-01", 8), 2: __topic(2, "2026-01-01", 3),
                                           3: __topic(3, "2026-01-01", 5)})
    __write_category(current_dir, [__topic(1, "2026-01-02", 10), __topic(2, "2026-01-01", 3)])

    with caplog.at_level(logging.INFO):
        IncrementalSeeder(previous_dir, current_dir).seed_forum({TopicId(1), TopicId(2), TopicId(3)}, set())

    assert __topic_names(current_dir) == ["2.json", "3.json"]
    assert "Copied 2 forum topics from 2026-01-01; 0 new topics, 1 topics with new posts and 0 topics linked by " \
           "changed addons are fetched" in caplog.messages


def test_seed_forum_counts_the_new_category_topics(previous_dir: SnapshotDir, current_dir: SnapshotDir,
                                                    caplog: pytest.LogCaptureFixture):
    __write_previous_topics(previous_dir, {1: __topic(1, "2026-01-01", 2), 2: __topic(2, "2026-01-01", 2)})
    __write_category(current_dir, [__topic(1, "2026-01-01", 2), __topic(2, "2026-01-01", 2),
                                   __topic(5, "2026-01-02", 1)])

    with caplog.at_level(logging.INFO):
        IncrementalSeeder(previous_dir, current_dir).seed_forum(set(), set())

    assert __topic_names(current_dir) == ["1.json", "2.json"]
    assert "Copied 2 forum topics from 2026-01-01; 1 new topics, 0 topics with new posts and 0 topics linked by " \
           "changed addons are fetched" in caplog.messages


def test_seed_forum_copies_the_category_topics_without_new_posts(previous_dir: SnapshotDir, current_dir: SnapshotDir):
    __write_previous_topics(previous_dir, {1: __topic(1, "2026-01-01", 2), 2: __topic(2, "2026-01-01", 2),
                                           3: __topic(3, "2026-01-01", 2), 4: None, 6: __topic(6, "2026-01-01", 2)})
    __write_category(current_dir, [__topic(1, "2026-01-01", 2), __topic(2, "2026-01-01", 3),
                                   __topic(3, "2026-01-01", 2), __topic(4, "2026-01-01", 1),
                                   __topic(5, "2026-01-01", 1)])

    IncrementalSeeder(previous_dir, current_dir).seed_forum(set(), {TopicId(3)})

    assert __topic_names(current_dir) == ["1.json"]


def test_seed_forum_without_a_category(previous_dir: SnapshotDir, current_dir: SnapshotDir):
    __write_previous_topics(previous_dir, {1: __topic(1, "2026-01-01", 2), 2: __topic(2, "2026-01-01", 2)})

    IncrementalSeeder(previous_dir, current_dir).seed_forum({TopicId(1)}, set())

    assert __topic_names(current_dir) == ["1.json"]
