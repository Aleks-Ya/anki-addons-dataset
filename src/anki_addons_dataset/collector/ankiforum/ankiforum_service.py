import json
import logging
from datetime import datetime, timezone
from logging import Logger
from pathlib import Path
from typing import Optional

from bs4 import BeautifulSoup
from pydiscourse import DiscourseClient

from anki_addons_dataset.common.data_types import TopicId, TopicSlug, LastPostedAt, PostsCount, AnkiForumPost, \
    AnkiForumTopicContent, URL, AnkiForumCategoryTopic
from anki_addons_dataset.common.working_dir import SnapshotDir

log: Logger = logging.getLogger(__name__)


class AnkiForumService:
    __add_ons_category_id: int = 11

    def __init__(self, discourse_client: DiscourseClient, snapshot_dir: SnapshotDir, offline: bool):
        self.__discourse_client: DiscourseClient = discourse_client
        self.__topic = snapshot_dir.get_forum_topic_dir()
        self.__topic.mkdir(parents=True, exist_ok=True)
        self.__category_file: Path = snapshot_dir.get_forum_category_file()
        self.__offline: bool = offline

    def get_last_posted_at(self, topic_slug: Optional[TopicSlug], topic_id: Optional[TopicId]) -> Optional[
        LastPostedAt]:
        topic_dict: Optional[dict] = self.__read_topic_json(topic_slug, topic_id)
        if not topic_dict:
            return None
        last_posted_at_str: str = topic_dict['last_posted_at']
        last_posted_at: datetime = datetime.strptime(last_posted_at_str, "%Y-%m-%dT%H:%M:%S.%fZ").replace(
            tzinfo=timezone.utc)
        return LastPostedAt(last_posted_at)

    def get_posts_count(self, topic_slug: Optional[TopicSlug], topic_id: Optional[TopicId]) -> Optional[PostsCount]:
        topic_dict: Optional[dict] = self.__read_topic_json(topic_slug, topic_id)
        if not topic_dict:
            return None
        posts_count_str: str = topic_dict['posts_count']
        return PostsCount(int(posts_count_str))

    def get_created_by(self, topic_slug: Optional[TopicSlug], topic_id: Optional[TopicId]) -> Optional[str]:
        topic_dict: Optional[dict] = self.__read_topic_json(topic_slug, topic_id)
        if not topic_dict:
            return None
        return topic_dict.get('details', {}).get('created_by', {}).get('username')

    def get_topic_content(self, topic_slug: Optional[TopicSlug], topic_id: Optional[TopicId]
                          ) -> Optional[AnkiForumTopicContent]:
        topic_dict: Optional[dict] = self.__read_topic_json(topic_slug, topic_id)
        if not topic_dict or 'title' not in topic_dict:
            return None
        created_by: Optional[str] = topic_dict.get('details', {}).get('created_by', {}).get('username')
        posts: list[AnkiForumPost] = [self.__post(post) for post in topic_dict.get('post_stream', {}).get('posts', [])]
        return AnkiForumTopicContent(topic_dict['title'], created_by, int(topic_dict.get('posts_count', len(posts))),
                                     posts)

    def is_topic_cached(self, topic_id: TopicId) -> bool:
        return (self.__topic / f"{topic_id}.json").exists()

    def get_category_topics(self) -> list[AnkiForumCategoryTopic]:
        if not self.__category_file.exists():
            if self.__offline:
                log.debug(f"Offline mode is enabled. Skip crawling forum category: {self.__category_file}")
                return []
            topics: list[dict] = self.__crawl_category()
            self.__category_file.parent.mkdir(parents=True, exist_ok=True)
            self.__category_file.write_text(json.dumps(topics, indent=2))
        return [AnkiForumCategoryTopic(TopicId(topic['id']), TopicSlug(topic['slug']), topic['title'],
                                       PostsCount(topic['posts_count']))
                for topic in json.loads(self.__category_file.read_text())]

    def __crawl_category(self) -> list[dict]:
        topics: dict[int, dict] = {}
        page: int = 0
        while True:
            topic_list: dict = self.__discourse_client.category_topics(self.__add_ons_category_id, page=page)[
                'topic_list']
            topics.update({topic['id']: topic for topic in topic_list['topics']})
            log.info(f"Crawled forum category page {page}: {len(topics)} topics")
            if not topic_list['topics'] or 'more_topics_url' not in topic_list:
                return list(topics.values())
            page += 1

    @staticmethod
    def __post(post: dict) -> AnkiForumPost:
        soup: BeautifulSoup = BeautifulSoup(post['cooked'], 'html.parser')
        links: list[URL] = [URL(str(anchor['href'])) for anchor in soup.find_all('a', href=True)]
        return AnkiForumPost(post['post_number'], post['username'], soup.get_text(" ", strip=True), links)

    def __read_topic_json(self, topic_slug: Optional[TopicSlug], topic_id: Optional[TopicId]) -> Optional[dict]:
        json_file: Path = self.__topic / f"{topic_id}.json"
        topic_dict: Optional[dict]
        if json_file.exists():
            json_str: str = json_file.read_text()
            if json_str == "None":
                return None
            topic_dict = json.loads(json_str)
        else:
            if self.__offline:
                log.debug(f"Offline mode is enabled. Skip fetching last_posted_at for topic '{topic_slug}/{topic_id}'")
                return None
            topic_dict = self.__discourse_client.topic(
                topic_slug, topic_id, override_request_kwargs={"allow_redirects": True})
            if topic_dict is None:
                json_file.write_text("None")
                return None
            topic_json: str = json.dumps(topic_dict, indent=2)
            json_file.write_text(topic_json)
        return topic_dict
