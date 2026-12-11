from dataclasses import replace
from typing import Optional
from unittest.mock import Mock

import pytest

from anki_addons_dataset.collector.addon_infos_collector import AddonInfosCollector
from anki_addons_dataset.collector.author_resolver import AuthorResolver
from anki_addons_dataset.collector.incremental.changed_addon_detector import ChangedAddons
from anki_addons_dataset.collector.incremental.incremental_seeder import IncrementalSeeder
from anki_addons_dataset.common.data_types import AddonHeader, AddonId, AddonInfo, AddonInfos, GithubRepo, \
    GithubRepoName, GithubUserName, TopicId


def __collector(headers: list[AddonHeader], addon_info: AddonInfo, max_addons: Optional[int],
                seeder: Optional[Mock] = None, anki_forum_topic_discoverer: Optional[Mock] = None
                ) -> tuple[AddonInfosCollector, Mock, Mock, Mock]:
    ankiweb_service: Mock = Mock()
    ankiweb_service.get_headers.return_value = headers
    ankiweb_service.get_addon_info.side_effect = lambda header: replace(addon_info, header=header)
    ankiweb_service.has_author_pages.return_value = False
    github_enricher: Mock = Mock()
    github_enricher.enrich.side_effect = lambda addon_infos: addon_infos
    anki_forum_enricher: Mock = Mock()
    anki_forum_enricher.enrich.side_effect = lambda addon_infos: addon_infos
    anki_forum_topic_discoverer = anki_forum_topic_discoverer or Mock()
    anki_forum_topic_discoverer.discover.side_effect = lambda addon_infos: addon_infos
    author_resolver: Mock = Mock(spec=AuthorResolver)
    author_resolver.resolve.side_effect = lambda addon_infos, author_items: addon_infos
    collector: AddonInfosCollector = AddonInfosCollector(
        ankiweb_service, github_enricher, anki_forum_enricher, anki_forum_topic_discoverer, author_resolver,
        max_addons, seeder)
    return collector, ankiweb_service, github_enricher, anki_forum_enricher


@pytest.fixture
def addon_headers(addon_header: AddonHeader) -> list[AddonHeader]:
    return [replace(addon_header, id=AddonId(addon_id)) for addon_id in [10, 20, 30, 40, 50]]


def test_collect_addons_without_a_sample(addon_headers: list[AddonHeader], addon_info: AddonInfo):
    collector, ankiweb_service, github_enricher, anki_forum_enricher = __collector(addon_headers, addon_info, None)

    addon_infos: AddonInfos = collector.collect_addons()

    assert [info.header.id for info in addon_infos] == [10, 20, 30, 40, 50]
    assert ankiweb_service.get_addon_info.call_count == 5
    assert github_enricher.download_in_background.call_count == 5
    assert anki_forum_enricher.download_in_background.call_count == 5


def test_collect_addons_keeps_the_first_addons_by_id(addon_headers: list[AddonHeader], addon_info: AddonInfo):
    collector, ankiweb_service, github_enricher, anki_forum_enricher = __collector(addon_headers, addon_info, 2)

    addon_infos: AddonInfos = collector.collect_addons()

    assert [info.header.id for info in addon_infos] == [10, 20]
    assert ankiweb_service.get_addon_info.call_count == 2
    assert github_enricher.download_in_background.call_count == 2
    assert anki_forum_enricher.download_in_background.call_count == 2


def test_collect_addons_with_a_sample_larger_than_the_catalog(addon_headers: list[AddonHeader],
                                                              addon_info: AddonInfo):
    collector, ankiweb_service, _, _ = __collector(addon_headers, addon_info, 99)

    assert len(collector.collect_addons()) == 5
    assert ankiweb_service.get_addon_info.call_count == 5


def test_collect_addons_downloads_one_author_page_per_author(addon_headers: list[AddonHeader], addon_info: AddonInfo):
    other_items_counts: dict[int, int] = {10: 1, 20: 1, 30: 0, 40: 1, 50: 1}
    collector, ankiweb_service, _, _ = __collector(addon_headers, addon_info, None)
    ankiweb_service.get_addon_info.side_effect = lambda header: replace(
        addon_info, header=header, page=replace(addon_info.page, other_items_count=other_items_counts[header.id]))
    ankiweb_service.has_author_pages.return_value = True
    ankiweb_service.get_author_item_ids.side_effect = lambda addon_id: {
        10: [AddonId(10), AddonId(20)], 40: None, 50: [AddonId(40), AddonId(50)]}[addon_id]

    collector.collect_addons()

    assert [call.args[0] for call in ankiweb_service.get_author_item_ids.call_args_list] == [10, 40, 50]


def test_incremental_collect_seeds_pages_then_github_and_forum_then_queues(addon_headers: list[AddonHeader],
                                                                 addon_info: AddonInfo):
    seeder: Mock = Mock(spec=IncrementalSeeder)
    seeder.seed.return_value = ChangedAddons([AddonId(30)], [AddonId(10)], [])
    anki_forum_topic_discoverer: Mock = Mock()
    collector, ankiweb_service, github_enricher, anki_forum_enricher = __collector(
        addon_headers, addon_info, 3, seeder, anki_forum_topic_discoverer)
    repos: dict[int, list[GithubRepo]] = {
        10: [__repo("changed")], 20: [__repo("unchanged"), __repo("shared")], 30: [__repo("shared")]}
    github_enricher.linked_repos.side_effect = lambda info: repos[info.header.id]
    topics: dict[int, Optional[TopicId]] = {10: TopicId(1), 20: TopicId(2), 30: None}
    anki_forum_enricher.linked_topic_id.side_effect = lambda info: topics[info.header.id]
    calls: Mock = Mock()
    calls.attach_mock(seeder.seed, "seed")
    calls.attach_mock(ankiweb_service.get_addon_info, "get_addon_info")
    calls.attach_mock(seeder.seed_github, "seed_github")
    calls.attach_mock(anki_forum_topic_discoverer.crawl_category, "crawl_category")
    calls.attach_mock(seeder.seed_forum, "seed_forum")
    calls.attach_mock(github_enricher.download_in_background, "github")
    calls.attach_mock(anki_forum_enricher.download_in_background, "forum")

    collector.collect_addons()

    seeder.seed.assert_called_once_with(addon_headers[:3])
    seeder.seed_github.assert_called_once_with({__repo("unchanged"), __repo("shared")},
                                               {__repo("changed"), __repo("shared")})
    seeder.seed_forum.assert_called_once_with({TopicId(2)}, {TopicId(1)})
    assert [name for name, _, _ in calls.mock_calls] == [
        "seed", "get_addon_info", "get_addon_info", "get_addon_info", "seed_github", "crawl_category", "seed_forum",
        "github", "forum", "github", "forum", "github", "forum"]


def test_full_collect_queues_each_addon_after_its_page(addon_headers: list[AddonHeader], addon_info: AddonInfo):
    collector, ankiweb_service, github_enricher, anki_forum_enricher = __collector(addon_headers, addon_info, 2)
    calls: Mock = Mock()
    calls.attach_mock(ankiweb_service.get_addon_info, "get_addon_info")
    calls.attach_mock(github_enricher.download_in_background, "github")

    collector.collect_addons()

    assert [name for name, _, _ in calls.mock_calls] == ["get_addon_info", "github", "get_addon_info", "github"]
    github_enricher.linked_repos.assert_not_called()
    anki_forum_enricher.linked_topic_id.assert_not_called()


def __repo(name: str) -> GithubRepo:
    return GithubRepo(GithubUserName("user"), GithubRepoName(name))
