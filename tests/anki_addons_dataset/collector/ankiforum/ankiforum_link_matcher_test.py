from dataclasses import replace
from typing import Optional

from anki_addons_dataset.collector.ankiforum.ankiforum_link_matcher import AnkiForumLinkCandidate, \
    AnkiForumLinkedTopic, AnkiForumLinkMatcher
from anki_addons_dataset.common.data_types import AddonId, AddonInfo, AddonInfos, AnkiForumCategoryTopic, \
    AnkiForumInfo, AnkiForumPost, AnkiForumTopicContent, AnkiForumTopicSource, AuthorId, AuthorInfo, GithubInfo, \
    GithubRepo, GithubRepoName, GithubUserName, PostsCount, TopicId, TopicSlug, URL

restart: AddonId = AddonId(237169833)
restart_v2: AddonId = AddonId(1766024579)
other: AddonId = AddonId(42)


def __addon(addon_info: AddonInfo, addon_id: AddonId, author_id: Optional[AddonId] = None,
            github_user: Optional[str] = None, forum: Optional[AnkiForumInfo] = None) -> AddonInfo:
    author: Optional[AuthorInfo] = AuthorInfo(AuthorId(author_id), [addon_id]) if author_id is not None else None
    github: Optional[GithubInfo] = replace(addon_info.github, github_repo=GithubRepo(
        GithubUserName(github_user), GithubRepoName("repo"))) if github_user and addon_info.github else None
    return replace(addon_info, header=replace(addon_info.header, id=addon_id), github=github, forum=forum,
                   author=author)


def __linked(topic_id: int, creator: str, addon_ids: list[AddonId], title: str = "AnkiRestart [Support Thread]",
             posts_count: int = 5) -> AnkiForumLinkedTopic:
    links: list[URL] = [URL(f"https://ankiweb.net/shared/info/{addon_id}") for addon_id in addon_ids]
    return AnkiForumLinkedTopic(
        AnkiForumCategoryTopic(TopicId(topic_id), TopicSlug(f"topic-{topic_id}"), title, PostsCount(posts_count)),
        AnkiForumTopicContent(title, creator, posts_count, [AnkiForumPost(1, creator, "Hello", links)]))


def __forum(topic_id: int) -> AnkiForumInfo:
    return AnkiForumInfo(URL(f"https://forums.ankiweb.net/t/topic-{topic_id}/{topic_id}"),
                         TopicSlug(f"topic-{topic_id}"), TopicId(topic_id), None, None,
                         AnkiForumTopicSource.CONTACT_AUTHOR, None)


def __directs(candidates: dict[AddonId, list[AnkiForumLinkCandidate]]) -> dict[AddonId, list[tuple[int, bool]]]:
    return {addon_id: [(candidate.topic.id, candidate.direct) for candidate in addon_candidates]
            for addon_id, addon_candidates in candidates.items()}


def test_creator_known_from_a_contact_author_topic_is_direct(addon_info: AddonInfo):
    addon_infos: AddonInfos = AddonInfos([__addon(addon_info, restart, author_id=other),
                                          __addon(addon_info, other, author_id=other, forum=__forum(9))])
    candidates = AnkiForumLinkMatcher.find_candidates(addon_infos, [__linked(1, "Shigeyuki", [restart])],
                                                      {other: "shigeyuki"})
    assert __directs(candidates) == {restart: [(1, True)]}


def test_creator_known_from_the_github_user_is_direct(addon_info: AddonInfo):
    addon_infos: AddonInfos = AddonInfos([__addon(addon_info, restart, github_user="shigeyukey")])
    candidates = AnkiForumLinkMatcher.find_candidates(addon_infos, [__linked(1, "ShigeyukeY", [restart])], {})
    assert __directs(candidates) == {restart: [(1, True)]}


def test_unknown_creator_is_not_direct(addon_info: AddonInfo):
    addon_infos: AddonInfos = AddonInfos([__addon(addon_info, restart, github_user="shigeyukey")])
    candidates = AnkiForumLinkMatcher.find_candidates(addon_infos, [__linked(1, "a_user", [restart])], {})
    assert __directs(candidates) == {restart: [(1, False)]}


def test_several_linked_addons_are_not_direct(addon_info: AddonInfo):
    addon_infos: AddonInfos = AddonInfos([__addon(addon_info, restart, github_user="shige"),
                                          __addon(addon_info, restart_v2, github_user="shige")])
    candidates = AnkiForumLinkMatcher.find_candidates(addon_infos, [__linked(1, "shige", [restart, restart_v2])], {})
    assert __directs(candidates) == {restart: [(1, False)], restart_v2: [(1, False)]}


def test_question_title_is_not_direct(addon_info: AddonInfo):
    addon_infos: AddonInfos = AddonInfos([__addon(addon_info, restart, github_user="shige")])
    candidates = AnkiForumLinkMatcher.find_candidates(
        addon_infos, [__linked(1, "shige", [restart], title="AnkiRestart is not working")], {})
    assert __directs(candidates) == {restart: [(1, False)]}


def test_addon_with_a_topic_and_addons_outside_the_catalog_get_no_candidates(addon_info: AddonInfo):
    addon_infos: AddonInfos = AddonInfos([__addon(addon_info, restart, github_user="shige", forum=__forum(9))])
    candidates = AnkiForumLinkMatcher.find_candidates(addon_infos, [__linked(1, "shige", [restart, other])], {})
    assert candidates == {}


def test_topic_without_posts_is_skipped(addon_info: AddonInfo):
    linked: AnkiForumLinkedTopic = __linked(1, "shige", [restart])
    empty: AnkiForumLinkedTopic = replace(linked, content=replace(linked.content, posts=[]))
    candidates = AnkiForumLinkMatcher.find_candidates(AddonInfos([__addon(addon_info, restart)]), [empty], {})
    assert candidates == {}


def test_candidates_are_ordered_direct_first_then_by_posts(addon_info: AddonInfo):
    addon_infos: AddonInfos = AddonInfos([__addon(addon_info, restart, github_user="shige")])
    candidates = AnkiForumLinkMatcher.find_candidates(addon_infos, [
        __linked(1, "user", [restart], posts_count=3),
        __linked(2, "user", [restart], posts_count=9),
        __linked(3, "shige", [restart], posts_count=1),
    ], {})
    assert __directs(candidates) == {restart: [(3, True), (2, False), (1, False)]}
