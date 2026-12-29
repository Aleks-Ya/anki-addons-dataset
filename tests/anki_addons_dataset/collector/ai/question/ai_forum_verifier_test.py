from datetime import date
from typing import Optional

import pytest

from anki_addons_dataset.collector.ai.question.ai_forum_verifier import AiForumVerifier, AiForumAnswer
from anki_addons_dataset.collector.ai.provider.ai_provider import AiProvider, AiPrompt, AiResponseText, AiInstructions
from anki_addons_dataset.common.data_types import AddonInfo, AddonHeader, AddonId, AddonTitle, URL, AddonRating, \
    UpdateDate, AnkiVersion, AddonPage, HtmlStr, PageLink, PageLinkSection, AddonDescription, AiModel, \
    AnkiForumTopicContent, AnkiForumPost


class RecordingAiProvider(AiProvider):
    def __init__(self, response: Optional[AiResponseText]):
        super().__init__(AiModel("stub-model"))
        self.__response: Optional[AiResponseText] = response
        self.prompt: Optional[AiPrompt] = None
        self.instructions: Optional[AiInstructions] = None

    def response(self, prompt: AiPrompt, instructions: Optional[AiInstructions] = None) -> Optional[AiResponseText]:
        self.prompt = prompt
        self.instructions = instructions
        return self.__response

    def verify_access(self) -> Optional[str]:
        return None


forum_url: URL = URL("https://forums.ankiweb.net/t/anki-crashes-because-of-mpv/3359")


def __addon_info() -> AddonInfo:
    return AddonInfo(
        AddonHeader(AddonId(123456789), AddonTitle("Video Fix"), URL("https://ankiweb.net/shared/info/123456789"),
                    AddonRating(0), UpdateDate(date(2026, 1, 1)), AnkiVersion("25.09")),
        AddonPage(HtmlStr(""), 0, 0, [], [
            PageLink(URL("https://forums.ankiweb.net/t/anki-crashes-because-of-mpv/3359/5"),
                     PageLinkSection.DESCRIPTION, 1, ["this issue"]),
            PageLink(URL("https://forums.ankiweb.net/t/other-thread/42"), PageLinkSection.DESCRIPTION, 1, ["other"]),
        ], AddonDescription("Fixes the MPV crash.")),
        None, None)


def __topic() -> AnkiForumTopicContent:
    return AnkiForumTopicContent("Anki crashes because of MPV", "influencia", 13, [
        AnkiForumPost(1, "influencia", "My Anki keeps on crashing.", []),
        AnkiForumPost(2, "someone", "Me too.", []),
        AnkiForumPost(3, "author", "Try my addon " + "x" * 2000, [URL("https://ankiweb.net/shared/info/123456789")]),
        AnkiForumPost(4, "other", "Another addon", [URL("https://ankiweb.net/shared/info/1234567890")]),
    ])


@pytest.mark.parametrize("response, exp_answer", [
    ("yes", AiForumAnswer(True)),
    (" No. ", AiForumAnswer(False)),
    ("`YES`", AiForumAnswer(True)),
    ("maybe", None),
    (None, None),
])
def test_verify_answer(response: Optional[str], exp_answer: Optional[AiForumAnswer]):
    ai_provider: RecordingAiProvider = RecordingAiProvider(AiResponseText(response) if response else None)
    assert AiForumVerifier(ai_provider).verify(__addon_info(), forum_url, __topic()) == exp_answer


def test_verify_prompt():
    ai_provider: RecordingAiProvider = RecordingAiProvider(AiResponseText("no"))
    AiForumVerifier(ai_provider).verify(__addon_info(), forum_url, __topic())
    assert ai_provider.prompt is not None
    assert "<addon_title>\nVideo Fix\n</addon_title>" in ai_provider.prompt
    assert "Fixes the MPV crash." in ai_provider.prompt
    assert "<forum_link_texts>this issue</forum_link_texts>" in ai_provider.prompt
    assert "<topic_title>Anki crashes because of MPV</topic_title>" in ai_provider.prompt
    assert "<created_by>influencia</created_by>" in ai_provider.prompt
    assert "<posts_count>13</posts_count>" in ai_provider.prompt
    assert '<post number="1" author="influencia" links_this_addon="no">' in ai_provider.prompt
    assert '<post number="3" author="author" links_this_addon="yes">' in ai_provider.prompt
    assert "(post truncated)" in ai_provider.prompt
    assert 'number="2"' not in ai_provider.prompt
    assert 'number="4"' not in ai_provider.prompt


def test_verify_instructions():
    ai_provider: RecordingAiProvider = RecordingAiProvider(AiResponseText("yes"))
    AiForumVerifier(ai_provider).verify(__addon_info(), forum_url, __topic())
    assert ai_provider.instructions is not None
    assert "announced, released or supported" in ai_provider.instructions
    assert "Output only the word yes or the word no" in ai_provider.instructions


def test_verify_without_link_texts():
    addon_info: AddonInfo = __addon_info()
    ai_provider: RecordingAiProvider = RecordingAiProvider(AiResponseText("yes"))
    AiForumVerifier(ai_provider).verify(addon_info, URL("https://forums.ankiweb.net/t/unlinked/7"), __topic())
    assert ai_provider.prompt is not None
    assert "<forum_link_texts>None.</forum_link_texts>" in ai_provider.prompt


def test_verify_title_match_yes():
    provider: RecordingAiProvider = RecordingAiProvider(AiResponseText("yes"))
    assert AiForumVerifier(provider).verify_title_match(__addon_info(), __topic()) == AiForumAnswer(True)
    assert "<forum_link_texts>None.</forum_link_texts>" in provider.prompt


def test_verify_title_match_no():
    provider: RecordingAiProvider = RecordingAiProvider(AiResponseText("No."))
    assert AiForumVerifier(provider).verify_title_match(__addon_info(), __topic()) == AiForumAnswer(False)


def test_verify_title_match_missing_answer():
    provider: RecordingAiProvider = RecordingAiProvider(None)
    assert AiForumVerifier(provider).verify_title_match(__addon_info(), __topic()) is None


def test_verify_title_match_has_its_own_instructions():
    title_provider: RecordingAiProvider = RecordingAiProvider(AiResponseText("yes"))
    link_provider: RecordingAiProvider = RecordingAiProvider(AiResponseText("yes"))
    AiForumVerifier(title_provider).verify_title_match(__addon_info(), __topic())
    AiForumVerifier(link_provider).verify(__addon_info(), forum_url, __topic())
    assert "does not link this topic" in title_provider.instructions
    assert title_provider.instructions != link_provider.instructions


@pytest.mark.parametrize("response, exp_answer", [
    ("yes", AiForumAnswer(True)),
    ("no", AiForumAnswer(False)),
    (None, None),
])
def test_verify_topic_link_answer(response: Optional[str], exp_answer: Optional[AiForumAnswer]):
    provider: RecordingAiProvider = RecordingAiProvider(AiResponseText(response) if response else None)
    assert AiForumVerifier(provider).verify_topic_link(__addon_info(), __topic()) == exp_answer
    assert "<forum_link_texts>None.</forum_link_texts>" in provider.prompt


def test_verify_topic_link_has_its_own_instructions():
    topic_link_provider: RecordingAiProvider = RecordingAiProvider(AiResponseText("yes"))
    title_provider: RecordingAiProvider = RecordingAiProvider(AiResponseText("yes"))
    link_provider: RecordingAiProvider = RecordingAiProvider(AiResponseText("yes"))
    AiForumVerifier(topic_link_provider).verify_topic_link(__addon_info(), __topic())
    AiForumVerifier(title_provider).verify_title_match(__addon_info(), __topic())
    AiForumVerifier(link_provider).verify(__addon_info(), forum_url, __topic())
    assert "the first post of the topic links the addon's AnkiWeb page" in topic_link_provider.instructions
    assert topic_link_provider.instructions not in (title_provider.instructions, link_provider.instructions)


@pytest.mark.parametrize("response, exp_answer", [
    ("yes", AiForumAnswer(True)),
    ("no", AiForumAnswer(False)),
    (None, None),
])
def test_verify_package_link_answer(response: Optional[str], exp_answer: Optional[AiForumAnswer]):
    provider: RecordingAiProvider = RecordingAiProvider(AiResponseText(response) if response else None)
    contexts: list[str] = ["menu.py: url = 'https://forums.ankiweb.net/t/video-fix/3359'", "config.md: report bugs"]
    assert AiForumVerifier(provider).verify_package_link(__addon_info(), __topic(), contexts) == exp_answer
    assert ("<forum_link_texts>menu.py: url = 'https://forums.ankiweb.net/t/video-fix/3359'; config.md: report bugs"
            "</forum_link_texts>") in provider.prompt


def test_verify_package_link_has_its_own_instructions():
    providers: list[RecordingAiProvider] = [RecordingAiProvider(AiResponseText("yes")) for _ in range(4)]
    AiForumVerifier(providers[0]).verify_package_link(__addon_info(), __topic(), [])
    AiForumVerifier(providers[1]).verify_topic_link(__addon_info(), __topic())
    AiForumVerifier(providers[2]).verify_title_match(__addon_info(), __topic())
    AiForumVerifier(providers[3]).verify(__addon_info(), forum_url, __topic())
    assert "a file of the addon's own package does" in providers[0].instructions
    assert len({provider.instructions for provider in providers}) == 4


@pytest.mark.parametrize("response, exp_answer", [
    ("yes", AiForumAnswer(True)),
    ("no", AiForumAnswer(False)),
    (None, None),
])
def test_verify_topic_code_answer(response: Optional[str], exp_answer: Optional[AiForumAnswer]):
    provider: RecordingAiProvider = RecordingAiProvider(AiResponseText(response) if response else None)
    assert AiForumVerifier(provider).verify_topic_code(__addon_info(), __topic()) == exp_answer


def test_verify_topic_code_adds_the_code_to_the_topic_link_prompt():
    code_provider: RecordingAiProvider = RecordingAiProvider(AiResponseText("yes"))
    link_provider: RecordingAiProvider = RecordingAiProvider(AiResponseText("yes"))
    AiForumVerifier(code_provider).verify_topic_code(__addon_info(), __topic())
    AiForumVerifier(link_provider).verify_topic_link(__addon_info(), __topic())
    assert code_provider.prompt == f"<addon_code>123456789</addon_code>\n{link_provider.prompt}"
    assert link_provider.prompt is not None
    assert "addon_code" not in link_provider.prompt


def test_verify_topic_code_has_its_own_instructions():
    providers: list[RecordingAiProvider] = [RecordingAiProvider(AiResponseText("yes")) for _ in range(5)]
    AiForumVerifier(providers[0]).verify_topic_code(__addon_info(), __topic())
    AiForumVerifier(providers[1]).verify_topic_link(__addon_info(), __topic())
    AiForumVerifier(providers[2]).verify_title_match(__addon_info(), __topic())
    AiForumVerifier(providers[3]).verify(__addon_info(), forum_url, __topic())
    AiForumVerifier(providers[4]).verify_package_link(__addon_info(), __topic(), [])
    assert providers[0].instructions is not None
    assert "names the addon's AnkiWeb code" in providers[0].instructions
    assert "names several addons by their codes is the own topic of each of them" in providers[0].instructions
    assert len({provider.instructions for provider in providers}) == 5
