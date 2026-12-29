import re
from dataclasses import dataclass

from anki_addons_dataset.collector.ankiforum.ankiforum_title_matcher import AnkiForumTitleMatcher
from anki_addons_dataset.collector.url_parser import UrlParser
from anki_addons_dataset.common.data_types import AddonId, AddonInfo, AddonInfos, AnkiForumCategoryTopic, \
    AnkiForumPost, AnkiForumTopicContent


@dataclass(frozen=True)
class AnkiForumLinkedTopic:
    topic: AnkiForumCategoryTopic
    content: AnkiForumTopicContent


@dataclass(frozen=True)
class AnkiForumLinkCandidate:
    topic: AnkiForumCategoryTopic
    direct: bool
    by_code: bool


class AnkiForumLinkMatcher:
    __addon_code: re.Pattern[str] = re.compile(r"\b(?:code|id|ankiweb)\W{0,4}(\d{6,10})(?!\d)", re.IGNORECASE)

    @classmethod
    def find_candidates(cls, addon_infos: AddonInfos, linked_topics: list[AnkiForumLinkedTopic],
                        forum_creators: dict[AddonId, str]) -> dict[AddonId, list[AnkiForumLinkCandidate]]:
        catalog: dict[AddonId, AddonInfo] = {addon_info.header.id: addon_info for addon_info in addon_infos}
        author_names: dict[AddonId, set[str]] = cls.__author_names(addon_infos, forum_creators)
        candidates: dict[AddonId, list[AnkiForumLinkCandidate]] = {}
        for linked_topic in linked_topics:
            posts: list[AnkiForumPost] = linked_topic.content.posts
            if not posts:
                continue
            question: bool = AnkiForumTitleMatcher.is_question(linked_topic.topic.title)
            linked_ids: list[AddonId] = [addon_id for addon_id in UrlParser.find_ankiweb_addon_ids(posts[0].links)
                                         if addon_id in catalog]
            code_ids: list[AddonId] = [] if question else [
                addon_id for addon_id in cls.__find_addon_codes(posts[0].text)
                if addon_id in catalog and addon_id not in linked_ids]
            creator: str = (linked_topic.content.created_by or posts[0].username).lower()
            sole_addon: bool = len(linked_ids) + len(code_ids) == 1 and not question
            for addon_id, by_code in [(addon_id, False) for addon_id in linked_ids] + \
                                     [(addon_id, True) for addon_id in code_ids]:
                if catalog[addon_id].forum is None:
                    direct: bool = sole_addon and creator in author_names[addon_id]
                    candidates.setdefault(addon_id, []).append(
                        AnkiForumLinkCandidate(linked_topic.topic, direct, by_code))
        return {addon_id: sorted(addon_candidates, key=cls.__preference)
                for addon_id, addon_candidates in candidates.items()}

    @classmethod
    def __find_addon_codes(cls, text: str) -> list[AddonId]:
        return sorted({AddonId(int(code)) for code in cls.__addon_code.findall(text)})

    @staticmethod
    def __author_names(addon_infos: AddonInfos, forum_creators: dict[AddonId, str]) -> dict[AddonId, set[str]]:
        names_by_author: dict[int, set[str]] = {}
        for addon_info in addon_infos:
            names: set[str] = names_by_author.setdefault(AnkiForumLinkMatcher.__author_key(addon_info), set())
            if addon_info.header.id in forum_creators:
                names.add(forum_creators[addon_info.header.id].lower())
            if addon_info.github is not None:
                names.add(addon_info.github.github_repo.user.lower())
        return {addon_info.header.id: names_by_author[AnkiForumLinkMatcher.__author_key(addon_info)]
                for addon_info in addon_infos}

    @staticmethod
    def __author_key(addon_info: AddonInfo) -> int:
        return addon_info.author.author_id if addon_info.author is not None else addon_info.header.id

    @staticmethod
    def __preference(candidate: AnkiForumLinkCandidate) -> tuple[bool, bool, int, int]:
        return not candidate.direct, candidate.by_code, -candidate.topic.posts_count, candidate.topic.id
