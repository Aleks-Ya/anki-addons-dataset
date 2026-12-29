import copy
import logging
from functools import partial
from logging import Logger
from typing import Callable, Optional

from pydiscourse.exceptions import DiscourseClientError

from anki_addons_dataset.collector.ai.question.ai_forum_verifier import AiForumAnswer, AiForumVerifier
from anki_addons_dataset.collector.ankiforum.ankiforum_link_matcher import AnkiForumLinkCandidate, \
    AnkiForumLinkedTopic, AnkiForumLinkMatcher
from anki_addons_dataset.collector.ankiforum.ankiforum_service import AnkiForumService
from anki_addons_dataset.collector.ankiforum.ankiforum_title_matcher import AnkiForumTitleCandidate, \
    AnkiForumTitleMatcher
from anki_addons_dataset.collector.ankiforum.ankiforum_topic import AnkiForumTopic
from anki_addons_dataset.collector.package.package_forum_links import PackageForumLinks
from anki_addons_dataset.common.data_types import AddonId, AddonInfo, AddonInfos, AnkiForumCategoryTopic, \
    AnkiForumInfo, AnkiForumTopicContent, AnkiForumTopicSource

log: Logger = logging.getLogger(__name__)

AiForumQuestion = Callable[[AddonInfo, AnkiForumTopicContent], Optional[AiForumAnswer]]


class AnkiForumTopicDiscoverer:
    __author_sources: frozenset[AnkiForumTopicSource] = frozenset(
        {AnkiForumTopicSource.OVERRIDE, AnkiForumTopicSource.CONTACT_AUTHOR})

    def __init__(self, anki_forum_service: AnkiForumService, ai_forum_verifier: Optional[AiForumVerifier],
                 fetch_all_topics: bool = False, package_forum_links: Optional[PackageForumLinks] = None):
        self.__anki_forum_service: AnkiForumService = anki_forum_service
        self.__ai_forum_verifier: Optional[AiForumVerifier] = ai_forum_verifier
        self.__fetch_all_topics: bool = fetch_all_topics
        self.__package_forum_links: Optional[PackageForumLinks] = package_forum_links

    def crawl_category(self) -> list[AnkiForumCategoryTopic]:
        return self.__anki_forum_service.get_category_topics()

    def discover(self, addon_infos: AddonInfos) -> AddonInfos:
        topics: list[AnkiForumCategoryTopic] = self.__anki_forum_service.get_category_topics()
        if not topics:
            log.info("No forum category topics in the snapshot")
            return addon_infos
        if self.__ai_forum_verifier is None:
            self.__download(addon_infos, topics)
            return addon_infos
        linked_addon_infos: AddonInfos = self.__attach_linked(addon_infos, topics, self.__ai_forum_verifier)
        package_linked_addon_infos: AddonInfos = self.__attach_package_linked(
            linked_addon_infos, topics, self.__ai_forum_verifier)
        return self.__attach_title_matched(package_linked_addon_infos, topics, self.__ai_forum_verifier)

    def __download(self, addon_infos: AddonInfos, topics: list[AnkiForumCategoryTopic]) -> None:
        targets: list[AnkiForumCategoryTopic] = topics if self.__fetch_all_topics \
            else self.__title_candidate_topics(addon_infos, topics)
        missing: list[AnkiForumCategoryTopic] = [
            topic for topic in targets if not self.__anki_forum_service.is_topic_cached(topic.id)]
        log.info(f"Downloading {len(missing)} forum category topics ({len(targets) - len(missing)} already saved)")
        for i, topic in enumerate(missing, start=1):
            log.info(f"Downloading forum topic {topic.id} ({i}/{len(missing)})")
            try:
                self.__anki_forum_service.get_topic_content(topic.slug, topic.id)
            except DiscourseClientError as e:
                log.warning(f"Cannot download forum topic {topic.slug}/{topic.id}: {e}")

    @staticmethod
    def __title_candidate_topics(addon_infos: AddonInfos,
                                 topics: list[AnkiForumCategoryTopic]) -> list[AnkiForumCategoryTopic]:
        candidates: dict[AddonId, list[AnkiForumTitleCandidate]] = AnkiForumTitleMatcher.find_candidates(
            addon_infos, topics)
        # A most_linked topic may be rejected by the AI step, which runs offline and needs the replacement cached.
        open_addons: list[AddonInfo] = [
            addon_info for addon_info in addon_infos
            if addon_info.forum is None or addon_info.forum.topic_source == AnkiForumTopicSource.MOST_LINKED]
        return list({candidate.topic.id: candidate.topic
                     for addon_info in open_addons
                     for candidate in candidates.get(addon_info.header.id, [])}.values())

    def __attach_linked(self, addon_infos: AddonInfos, topics: list[AnkiForumCategoryTopic],
                        verifier: AiForumVerifier) -> AddonInfos:
        linked_topics: list[AnkiForumLinkedTopic] = []
        for topic in topics:
            content: Optional[AnkiForumTopicContent] = self.__anki_forum_service.get_topic_content(topic.slug, topic.id)
            if content is not None:
                linked_topics.append(AnkiForumLinkedTopic(topic, content))
        candidates: dict[AddonId, list[AnkiForumLinkCandidate]] = AnkiForumLinkMatcher.find_candidates(
            addon_infos, linked_topics, self.__forum_creators(addon_infos))
        contents: dict[int, AnkiForumTopicContent] = {
            linked_topic.topic.id: linked_topic.content for linked_topic in linked_topics}
        result: list[AddonInfo] = [
            self.__attach_link(addon_info, candidates.get(addon_info.header.id, []), contents, verifier)
            if addon_info.forum is None else addon_info for addon_info in addon_infos]
        self.__log_attached("first post link", addon_infos, result)
        return AddonInfos(result)

    def __forum_creators(self, addon_infos: AddonInfos) -> dict[AddonId, str]:
        creators: dict[AddonId, str] = {}
        for addon_info in addon_infos:
            forum: Optional[AnkiForumInfo] = addon_info.forum
            if forum is None or forum.topic_source not in self.__author_sources:
                continue
            content: Optional[AnkiForumTopicContent] = self.__anki_forum_service.get_topic_content(
                forum.topic_slug, forum.topic_id)
            if content is not None and content.created_by:
                creators[addon_info.header.id] = content.created_by
        return creators

    def __attach_link(self, addon_info: AddonInfo, candidates: list[AnkiForumLinkCandidate],
                      contents: dict[int, AnkiForumTopicContent], verifier: AiForumVerifier) -> AddonInfo:
        for candidate in candidates:
            question: AiForumQuestion = verifier.verify_topic_code if candidate.by_code else verifier.verify_topic_link
            if candidate.direct or self.__is_own(question, addon_info, candidate.topic, contents[candidate.topic.id]):
                topic_source: AnkiForumTopicSource = AnkiForumTopicSource.TOPIC_CODE if candidate.by_code \
                    else AnkiForumTopicSource.TOPIC_LINK
                return copy.replace(addon_info, forum=self.__forum_info(candidate.topic, topic_source))
        return addon_info

    def __attach_package_linked(self, addon_infos: AddonInfos, topics: list[AnkiForumCategoryTopic],
                                verifier: AiForumVerifier) -> AddonInfos:
        if self.__package_forum_links is None:
            return addon_infos
        category: dict[int, AnkiForumCategoryTopic] = {topic.id: topic for topic in topics}
        result: list[AddonInfo] = [
            self.__attach_package(addon_info, self.__package_forum_links, category, verifier)
            if addon_info.forum is None else addon_info for addon_info in addon_infos]
        self.__log_attached("package link", addon_infos, result)
        return AddonInfos(result)

    def __attach_package(self, addon_info: AddonInfo, package_forum_links: PackageForumLinks,
                         category: dict[int, AnkiForumCategoryTopic], verifier: AiForumVerifier) -> AddonInfo:
        for link in package_forum_links.topic_links(addon_info.header.id):
            topic: Optional[AnkiForumCategoryTopic] = category.get(link.topic_id)
            if topic is None:
                continue
            content: Optional[AnkiForumTopicContent] = self.__anki_forum_service.get_topic_content(
                topic.slug, topic.id)
            if content is not None and self.__is_own(
                    partial(verifier.verify_package_link, contexts=link.contexts), addon_info, topic, content):
                return copy.replace(addon_info,
                                    forum=self.__forum_info(topic, AnkiForumTopicSource.PACKAGE_LINK))
        return addon_info

    def __attach_title_matched(self, addon_infos: AddonInfos, topics: list[AnkiForumCategoryTopic],
                               verifier: AiForumVerifier) -> AddonInfos:
        candidates: dict[AddonId, list[AnkiForumTitleCandidate]] = AnkiForumTitleMatcher.find_candidates(
            addon_infos, topics)
        result: list[AddonInfo] = [
            self.__attach_title(addon_info, candidates.get(addon_info.header.id, []), verifier)
            if addon_info.forum is None else addon_info for addon_info in addon_infos]
        self.__log_attached("title match", addon_infos, result)
        return AddonInfos(result)

    def __attach_title(self, addon_info: AddonInfo, candidates: list[AnkiForumTitleCandidate],
                       verifier: AiForumVerifier) -> AddonInfo:
        for candidate in candidates:
            content: Optional[AnkiForumTopicContent] = self.__anki_forum_service.get_topic_content(
                candidate.topic.slug, candidate.topic.id)
            if content is not None and self.__is_own(verifier.verify_title_match, addon_info, candidate.topic,
                                                     content):
                return copy.replace(addon_info,
                                    forum=self.__forum_info(candidate.topic, AnkiForumTopicSource.TITLE_MATCH))
        return addon_info

    @staticmethod
    def __is_own(question: AiForumQuestion, addon_info: AddonInfo, topic: AnkiForumCategoryTopic,
                 content: AnkiForumTopicContent) -> bool:
        try:
            answer: Optional[AiForumAnswer] = question(addon_info, content)
        except Exception as e:
            raise RuntimeError(f"Cannot verify forum topic {topic.id} of addon: {addon_info.header.id}") from e
        return answer is not None and answer.own

    @staticmethod
    def __log_attached(how: str, before: AddonInfos, after: list[AddonInfo]) -> None:
        attached: int = sum(1 for old, new in zip(before, after, strict=True) if old.forum is None and new.forum)
        log.info(f"Forum topics attached by {how}: {attached}")

    def __forum_info(self, topic: AnkiForumCategoryTopic, topic_source: AnkiForumTopicSource) -> AnkiForumInfo:
        return AnkiForumInfo(AnkiForumTopic.build_topic_url(topic.slug, topic.id), topic.slug, topic.id,
                             self.__anki_forum_service.get_last_posted_at(topic.slug, topic.id),
                             self.__anki_forum_service.get_posts_count(topic.slug, topic.id),
                             topic_source,
                             self.__anki_forum_service.get_created_by(topic.slug, topic.id))
