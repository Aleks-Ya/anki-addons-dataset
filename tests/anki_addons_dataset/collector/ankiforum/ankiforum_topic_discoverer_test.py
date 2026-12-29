import logging
from dataclasses import replace
from typing import Optional
from unittest.mock import Mock

import pytest
from pydiscourse.exceptions import DiscourseClientError

from anki_addons_dataset.collector.ai.question.ai_forum_verifier import AiForumAnswer, AiForumVerifier
from anki_addons_dataset.collector.ankiforum.ankiforum_service import AnkiForumService
from anki_addons_dataset.collector.ankiforum.ankiforum_topic_discoverer import AnkiForumTopicDiscoverer
from anki_addons_dataset.collector.package.package_forum_links import PackageForumLinks, PackageTopicLink
from anki_addons_dataset.common.data_types import AddonId, AddonInfo, AddonInfos, AddonTitle, AnkiForumCategoryTopic, \
    AnkiForumInfo, AnkiForumPost, AnkiForumTopicContent, AnkiForumTopicSource, LastPostedAt, PostsCount, TopicId, \
    TopicSlug, URL

marked_topic: AnkiForumCategoryTopic = AnkiForumCategoryTopic(
    TopicId(1), TopicSlug("image-search-official"), "Image Search [Official Thread]", PostsCount(2))
plain_topic: AnkiForumCategoryTopic = AnkiForumCategoryTopic(
    TopicId(2), TopicSlug("image-search"), "Image Search", PostsCount(9))
content: AnkiForumTopicContent = AnkiForumTopicContent("Image Search [Official Thread]", "author", 2, [])


@pytest.fixture
def anki_forum_service(last_posted_at: LastPostedAt) -> Mock:
    service: Mock = Mock(spec=AnkiForumService)
    service.get_category_topics.return_value = [plain_topic, marked_topic]
    service.get_topic_content.return_value = content
    service.get_last_posted_at.return_value = last_posted_at
    service.get_posts_count.return_value = PostsCount(2)
    service.get_created_by.return_value = "author"
    service.is_topic_cached.return_value = False
    return service


def __addon_infos(addon_info: AddonInfo, forum: Optional[AnkiForumInfo] = None) -> AddonInfos:
    return AddonInfos([replace(addon_info, forum=forum, header=replace(
        addon_info.header, id=AddonId(10), title=AddonTitle("Image Search")))])


def __verifier(*answers: Optional[AiForumAnswer]) -> Mock:
    verifier: Mock = Mock(spec=AiForumVerifier)
    verifier.verify_title_match.side_effect = list(answers)
    return verifier


def test_yes_attaches_the_topic(anki_forum_service: Mock, addon_info: AddonInfo, last_posted_at: LastPostedAt):
    verifier: Mock = __verifier(AiForumAnswer(True))
    result: AddonInfos = AnkiForumTopicDiscoverer(anki_forum_service, verifier).discover(__addon_infos(addon_info))
    assert result[0].forum == AnkiForumInfo(
        URL("https://forums.ankiweb.net/t/image-search-official/1"), TopicSlug("image-search-official"), TopicId(1),
        last_posted_at, PostsCount(2), AnkiForumTopicSource.TITLE_MATCH, "author")
    verifier.verify_title_match.assert_called_once()


def test_no_tries_the_next_candidate(anki_forum_service: Mock, addon_info: AddonInfo):
    verifier: Mock = __verifier(AiForumAnswer(False), AiForumAnswer(True))
    result: AddonInfos = AnkiForumTopicDiscoverer(anki_forum_service, verifier).discover(__addon_infos(addon_info))
    assert result[0].forum.topic_id == 2


def test_no_for_every_candidate_attaches_nothing(anki_forum_service: Mock, addon_info: AddonInfo):
    verifier: Mock = __verifier(AiForumAnswer(False), AiForumAnswer(False))
    result: AddonInfos = AnkiForumTopicDiscoverer(anki_forum_service, verifier).discover(__addon_infos(addon_info))
    assert result[0].forum is None


def test_missing_answer_attaches_nothing(anki_forum_service: Mock, addon_info: AddonInfo):
    verifier: Mock = __verifier(None, None)
    result: AddonInfos = AnkiForumTopicDiscoverer(anki_forum_service, verifier).discover(__addon_infos(addon_info))
    assert result[0].forum is None


def test_uncached_topic_is_not_verified(anki_forum_service: Mock, addon_info: AddonInfo):
    anki_forum_service.get_topic_content.return_value = None
    verifier: Mock = __verifier()
    result: AddonInfos = AnkiForumTopicDiscoverer(anki_forum_service, verifier).discover(__addon_infos(addon_info))
    assert result[0].forum is None
    verifier.verify_title_match.assert_not_called()


def test_addon_with_a_topic_is_kept(anki_forum_service: Mock, addon_info: AddonInfo):
    forum: AnkiForumInfo = AnkiForumInfo(URL("https://forums.ankiweb.net/t/other/9"), TopicSlug("other"), TopicId(9),
                                         None, None, AnkiForumTopicSource.AI, None)
    verifier: Mock = __verifier()
    result: AddonInfos = AnkiForumTopicDiscoverer(anki_forum_service, verifier).discover(
        __addon_infos(addon_info, forum))
    assert result[0].forum == forum
    verifier.verify_title_match.assert_not_called()


def test_snapshot_without_category_is_unchanged(anki_forum_service: Mock, addon_info: AddonInfo):
    anki_forum_service.get_category_topics.return_value = []
    addon_infos: AddonInfos = __addon_infos(addon_info)
    verifier: Mock = __verifier()
    assert AnkiForumTopicDiscoverer(anki_forum_service, verifier).discover(addon_infos) is addon_infos
    verifier.verify_title_match.assert_not_called()


def test_verifier_failure_names_the_addon(anki_forum_service: Mock, addon_info: AddonInfo):
    verifier: Mock = Mock(spec=AiForumVerifier)
    verifier.verify_title_match.side_effect = ValueError("boom")
    discoverer: AnkiForumTopicDiscoverer = AnkiForumTopicDiscoverer(anki_forum_service, verifier)
    addon_infos: AddonInfos = __addon_infos(addon_info)
    with pytest.raises(RuntimeError, match="Cannot verify forum topic 1 of addon: 10"):
        discoverer.discover(addon_infos)


def test_download_fetches_candidates_and_attaches_nothing(anki_forum_service: Mock, addon_info: AddonInfo):
    addon_infos: AddonInfos = __addon_infos(addon_info)
    assert AnkiForumTopicDiscoverer(anki_forum_service, None).discover(addon_infos) is addon_infos
    fetched: set[int] = {call.args[1] for call in anki_forum_service.get_topic_content.call_args_list}
    assert fetched == {1, 2}


def test_download_fetches_candidates_of_a_most_linked_addon(anki_forum_service: Mock, addon_info: AddonInfo):
    forum: AnkiForumInfo = AnkiForumInfo(URL("https://forums.ankiweb.net/t/other/9"), TopicSlug("other"), TopicId(9),
                                         None, None, AnkiForumTopicSource.MOST_LINKED, None)
    AnkiForumTopicDiscoverer(anki_forum_service, None).discover(__addon_infos(addon_info, forum))
    assert anki_forum_service.get_topic_content.call_count == 2


def test_download_skips_candidates_of_a_decided_addon(anki_forum_service: Mock, addon_info: AddonInfo):
    forum: AnkiForumInfo = AnkiForumInfo(URL("https://forums.ankiweb.net/t/other/9"), TopicSlug("other"), TopicId(9),
                                         None, None, AnkiForumTopicSource.CONTACT_AUTHOR, None)
    AnkiForumTopicDiscoverer(anki_forum_service, None).discover(__addon_infos(addon_info, forum))
    anki_forum_service.get_topic_content.assert_not_called()


def test_download_survives_a_deleted_topic(anki_forum_service: Mock, addon_info: AddonInfo):
    anki_forum_service.get_topic_content.side_effect = [DiscourseClientError("gone"), content]
    AnkiForumTopicDiscoverer(anki_forum_service, None).discover(__addon_infos(addon_info))
    assert anki_forum_service.get_topic_content.call_count == 2


def test_download_fetches_every_category_topic(anki_forum_service: Mock, addon_info: AddonInfo):
    forum: AnkiForumInfo = AnkiForumInfo(URL("https://forums.ankiweb.net/t/other/9"), TopicSlug("other"), TopicId(9),
                                         None, None, AnkiForumTopicSource.CONTACT_AUTHOR, None)
    AnkiForumTopicDiscoverer(anki_forum_service, None, True).discover(__addon_infos(addon_info, forum))
    fetched: set[int] = {call.args[1] for call in anki_forum_service.get_topic_content.call_args_list}
    assert fetched == {1, 2}


def test_crawl_category_returns_the_category_topics(anki_forum_service: Mock):
    assert AnkiForumTopicDiscoverer(anki_forum_service, None).crawl_category() == [plain_topic, marked_topic]


def test_download_skips_saved_topics_and_logs_progress(anki_forum_service: Mock, addon_info: AddonInfo,
                                                       caplog: pytest.LogCaptureFixture):
    anki_forum_service.is_topic_cached.side_effect = lambda topic_id: topic_id == 2
    with caplog.at_level(logging.INFO):
        AnkiForumTopicDiscoverer(anki_forum_service, None, True).discover(__addon_infos(addon_info))
    assert [call.args[1] for call in anki_forum_service.get_topic_content.call_args_list] == [1]
    assert "Downloading 1 forum category topics (1 already saved)" in caplog.messages
    assert "Downloading forum topic 1 (1/1)" in caplog.messages


def __linking_content(creator: str, addon_ids: list[int]) -> AnkiForumTopicContent:
    links: list[URL] = [URL(f"https://ankiweb.net/shared/info/{addon_id}") for addon_id in addon_ids]
    return AnkiForumTopicContent("Image Search [Official Thread]", creator, 2,
                                 [AnkiForumPost(1, creator, "My addon", links)])


def __contents(anki_forum_service: Mock, by_topic: dict[int, AnkiForumTopicContent]) -> None:
    anki_forum_service.get_topic_content.side_effect = lambda slug, topic_id: by_topic.get(topic_id, content)


def test_link_by_the_author_attaches_without_ai(anki_forum_service: Mock, addon_info: AddonInfo,
                                                last_posted_at: LastPostedAt):
    __contents(anki_forum_service, {1: __linking_content("john", [10])})
    verifier: Mock = __verifier()
    result: AddonInfos = AnkiForumTopicDiscoverer(anki_forum_service, verifier).discover(__addon_infos(addon_info))
    assert result[0].forum == AnkiForumInfo(
        URL("https://forums.ankiweb.net/t/image-search-official/1"), TopicSlug("image-search-official"), TopicId(1),
        last_posted_at, PostsCount(2), AnkiForumTopicSource.TOPIC_LINK, "author")
    verifier.verify_topic_link.assert_not_called()
    verifier.verify_title_match.assert_not_called()


def test_link_by_an_unknown_user_asks_the_ai(anki_forum_service: Mock, addon_info: AddonInfo):
    __contents(anki_forum_service, {2: __linking_content("someone", [10])})
    verifier: Mock = __verifier()
    verifier.verify_topic_link.return_value = AiForumAnswer(True)
    result: AddonInfos = AnkiForumTopicDiscoverer(anki_forum_service, verifier).discover(__addon_infos(addon_info))
    assert (result[0].forum.topic_id, result[0].forum.topic_source) == (2, AnkiForumTopicSource.TOPIC_LINK)
    verifier.verify_title_match.assert_not_called()


def test_rejected_link_falls_back_to_title_match(anki_forum_service: Mock, addon_info: AddonInfo):
    __contents(anki_forum_service, {2: __linking_content("someone", [10])})
    verifier: Mock = __verifier(AiForumAnswer(True))
    verifier.verify_topic_link.return_value = AiForumAnswer(False)
    result: AddonInfos = AnkiForumTopicDiscoverer(anki_forum_service, verifier).discover(__addon_infos(addon_info))
    assert (result[0].forum.topic_id, result[0].forum.topic_source) == (1, AnkiForumTopicSource.TITLE_MATCH)


def test_link_verifier_failure_names_the_addon(anki_forum_service: Mock, addon_info: AddonInfo):
    __contents(anki_forum_service, {2: __linking_content("someone", [10])})
    verifier: Mock = __verifier()
    verifier.verify_topic_link.side_effect = ValueError("boom")
    discoverer: AnkiForumTopicDiscoverer = AnkiForumTopicDiscoverer(anki_forum_service, verifier)
    addon_infos: AddonInfos = __addon_infos(addon_info)
    with pytest.raises(RuntimeError, match="Cannot verify forum topic 2 of addon: 10"):
        discoverer.discover(addon_infos)


def test_linked_topic_is_not_a_title_candidate(anki_forum_service: Mock, addon_info: AddonInfo):
    __contents(anki_forum_service, {1: __linking_content("john", [10])})
    linked: AddonInfo = __addon_infos(addon_info)[0]
    title_only: AddonInfo = replace(linked, header=replace(linked.header, id=AddonId(11)), github=None)
    verifier: Mock = __verifier(AiForumAnswer(True))
    result: AddonInfos = AnkiForumTopicDiscoverer(anki_forum_service, verifier).discover(
        AddonInfos([linked, title_only]))
    assert [(info.forum.topic_id, info.forum.topic_source) for info in result] == [
        (1, AnkiForumTopicSource.TOPIC_LINK), (2, AnkiForumTopicSource.TITLE_MATCH)]


def __coded_addon_infos(addon_info: AddonInfo) -> AddonInfos:
    return AddonInfos([replace(addon_info, forum=None, github=None, header=replace(
        addon_info.header, id=AddonId(addon_id), title=AddonTitle(title))) for addon_id, title in [
        (1325171975, "Bold Color Buttons"), (1620503194, "One-Click Translator"), (238518472, "Wallpaper")]])


def __coded_content() -> AnkiForumTopicContent:
    text: str = ("This is the contact topic for three add-ons: Bold Color Buttons: AnkiWeb code 1325171975 "
                 "One-Click Translator: AnkiWeb code 1620503194 Wallpaper: AnkiWeb code 238518472")
    return AnkiForumTopicContent("Image Search", "cartoes_br", 1, [AnkiForumPost(1, "cartoes_br", text, [])])


def test_topic_naming_several_addon_codes_is_attached_to_each(anki_forum_service: Mock, addon_info: AddonInfo,
                                                              last_posted_at: LastPostedAt):
    __contents(anki_forum_service, {2: __coded_content()})
    verifier: Mock = __verifier()
    verifier.verify_topic_code.return_value = AiForumAnswer(True)
    result: AddonInfos = AnkiForumTopicDiscoverer(anki_forum_service, verifier).discover(
        __coded_addon_infos(addon_info))
    assert {info.forum for info in result} == {AnkiForumInfo(
        URL("https://forums.ankiweb.net/t/image-search/2"), TopicSlug("image-search"), TopicId(2), last_posted_at,
        PostsCount(2), AnkiForumTopicSource.TOPIC_CODE, "author")}
    assert verifier.verify_topic_code.call_count == 3
    verifier.verify_topic_link.assert_not_called()


def test_topic_code_rejected_by_ai_attaches_nothing(anki_forum_service: Mock, addon_info: AddonInfo):
    __contents(anki_forum_service, {2: __coded_content()})
    verifier: Mock = __verifier()
    verifier.verify_topic_code.return_value = AiForumAnswer(False)
    result: AddonInfos = AnkiForumTopicDiscoverer(anki_forum_service, verifier).discover(
        __coded_addon_infos(addon_info))
    assert [info.forum for info in result] == [None, None, None]


def __package_links(*links: PackageTopicLink) -> Mock:
    package_forum_links: Mock = Mock(spec=PackageForumLinks)
    package_forum_links.topic_links.return_value = list(links)
    return package_forum_links


def __discover_with_packages(anki_forum_service: Mock, verifier: Mock, package_forum_links: Mock,
                             addon_infos: AddonInfos) -> AddonInfos:
    return AnkiForumTopicDiscoverer(anki_forum_service, verifier, package_forum_links=package_forum_links).discover(
        addon_infos)


def test_package_link_confirmed_by_ai_attaches_the_topic(anki_forum_service: Mock, addon_info: AddonInfo):
    verifier: Mock = __verifier()
    verifier.verify_package_link.side_effect = [AiForumAnswer(False), AiForumAnswer(True)]
    package_forum_links: Mock = __package_links(PackageTopicLink(TopicId(1), 3, ["menu.py: support"]),
                                                PackageTopicLink(TopicId(2), 1, ["help.md: report"]))
    result: AddonInfos = __discover_with_packages(anki_forum_service, verifier, package_forum_links,
                                                  __addon_infos(addon_info))
    assert (result[0].forum.topic_id, result[0].forum.topic_source) == (2, AnkiForumTopicSource.PACKAGE_LINK)
    assert [call.kwargs["contexts"] for call in verifier.verify_package_link.call_args_list] == [
        ["menu.py: support"], ["help.md: report"]]
    package_forum_links.topic_links.assert_called_once_with(AddonId(10))
    verifier.verify_title_match.assert_not_called()


def test_package_link_outside_the_category_is_not_asked(anki_forum_service: Mock, addon_info: AddonInfo):
    verifier: Mock = __verifier(None, None)
    result: AddonInfos = __discover_with_packages(anki_forum_service, verifier,
                                                  __package_links(PackageTopicLink(TopicId(99), 1, [])),
                                                  __addon_infos(addon_info))
    assert result[0].forum is None
    verifier.verify_package_link.assert_not_called()


def test_rejected_package_link_falls_back_to_title_match(anki_forum_service: Mock, addon_info: AddonInfo):
    verifier: Mock = __verifier(AiForumAnswer(True))
    verifier.verify_package_link.return_value = AiForumAnswer(False)
    result: AddonInfos = __discover_with_packages(anki_forum_service, verifier,
                                                  __package_links(PackageTopicLink(TopicId(2), 1, [])),
                                                  __addon_infos(addon_info))
    assert (result[0].forum.topic_id, result[0].forum.topic_source) == (1, AnkiForumTopicSource.TITLE_MATCH)


def test_package_linked_topic_is_not_a_title_candidate(anki_forum_service: Mock, addon_info: AddonInfo):
    package_linked: AddonInfo = __addon_infos(addon_info)[0]
    title_only: AddonInfo = replace(package_linked, header=replace(package_linked.header, id=AddonId(11)))
    package_forum_links: Mock = Mock(spec=PackageForumLinks)
    package_forum_links.topic_links.side_effect = lambda addon_id: [PackageTopicLink(TopicId(1), 1, [])] \
        if addon_id == 10 else []
    verifier: Mock = __verifier(AiForumAnswer(True))
    verifier.verify_package_link.return_value = AiForumAnswer(True)
    result: AddonInfos = __discover_with_packages(anki_forum_service, verifier, package_forum_links,
                                                  AddonInfos([package_linked, title_only]))
    assert [(info.forum.topic_id, info.forum.topic_source) for info in result] == [
        (1, AnkiForumTopicSource.PACKAGE_LINK), (2, AnkiForumTopicSource.TITLE_MATCH)]


def test_package_link_is_not_read_for_an_addon_with_a_topic(anki_forum_service: Mock, addon_info: AddonInfo):
    forum: AnkiForumInfo = AnkiForumInfo(URL("https://forums.ankiweb.net/t/other/9"), TopicSlug("other"), TopicId(9),
                                         None, None, AnkiForumTopicSource.CONTACT_AUTHOR, None)
    package_forum_links: Mock = __package_links(PackageTopicLink(TopicId(1), 1, []))
    __discover_with_packages(anki_forum_service, __verifier(), package_forum_links, __addon_infos(addon_info, forum))
    package_forum_links.topic_links.assert_not_called()


def test_package_verifier_failure_names_the_addon(anki_forum_service: Mock, addon_info: AddonInfo):
    verifier: Mock = __verifier()
    verifier.verify_package_link.side_effect = ValueError("boom")
    discoverer: AnkiForumTopicDiscoverer = AnkiForumTopicDiscoverer(
        anki_forum_service, verifier, package_forum_links=__package_links(PackageTopicLink(TopicId(2), 1, [])))
    addon_infos: AddonInfos = __addon_infos(addon_info)
    with pytest.raises(RuntimeError, match="Cannot verify forum topic 2 of addon: 10"):
        discoverer.discover(addon_infos)
