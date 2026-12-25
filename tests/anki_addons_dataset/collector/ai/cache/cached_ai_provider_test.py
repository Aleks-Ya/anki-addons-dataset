import hashlib
import json
import threading
from pathlib import Path
from typing import Optional

from anki_addons_dataset.collector.ai.cache.ai_cache_index import AiCacheIndex
from anki_addons_dataset.collector.ai.provider.ai_provider import AiProvider, AiPrompt, AiResponseText, AiInstructions
from anki_addons_dataset.collector.ai.cache.cached_ai_provider import CachedAiProvider
from anki_addons_dataset.common.data_types import AiModel


class StubAiProvider(AiProvider):
    def __init__(self, model: AiModel = AiModel("stub-model")):
        super().__init__(model)
        self.call_count: int = 0
        self.verify_count: int = 0
        self.instructions: Optional[AiInstructions] = None

    def response(self, prompt: AiPrompt, instructions: Optional[AiInstructions] = None) -> Optional[AiResponseText]:
        self.call_count += 1
        self.instructions = instructions
        return AiResponseText(f"answer-{self.call_count} to {prompt}")

    def verify_access(self) -> Optional[str]:
        self.verify_count += 1
        return "stub-details"


def read_lines(cache_file: Path) -> list[dict[str, str]]:
    return [json.loads(line) for line in cache_file.read_text(encoding="utf-8").splitlines() if line.strip()]


def test_miss_then_hit(tmp_path: Path) -> None:
    cache_file: Path = tmp_path / "4-ai" / "ai-cache.jsonl"
    stub: StubAiProvider = StubAiProvider()
    provider: CachedAiProvider = CachedAiProvider(stub, cache_file)
    prompt: AiPrompt = AiPrompt("What is the capital of France?")

    assert provider.response(prompt) == "answer-1 to What is the capital of France?"
    assert provider.response(prompt) == "answer-1 to What is the capital of France?"

    assert stub.call_count == 1
    assert provider.get_cache_stats().hit_count == 1
    assert provider.get_cache_stats().miss_count == 1
    lines: list[dict[str, str]] = read_lines(cache_file)
    assert len(lines) == 1
    assert lines[0]["model"] == "stub-model"
    assert lines[0]["response"] == "answer-1 to What is the capital of France?"


def test_providers_for_two_models_share_one_cache_file(tmp_path: Path) -> None:
    cache_file: Path = tmp_path / "ai-cache.jsonl"
    prompt: AiPrompt = AiPrompt("Question")
    CachedAiProvider(StubAiProvider(AiModel("flash")), cache_file).response(prompt)
    CachedAiProvider(StubAiProvider(AiModel("pro")), cache_file).response(prompt)

    flash: StubAiProvider = StubAiProvider(AiModel("flash"))
    pro: StubAiProvider = StubAiProvider(AiModel("pro"))
    assert CachedAiProvider(flash, cache_file).response(prompt) == "answer-1 to Question"
    assert CachedAiProvider(pro, cache_file).response(prompt) == "answer-1 to Question"
    assert flash.call_count == 0
    assert pro.call_count == 0
    assert [line["model"] for line in read_lines(cache_file)] == ["flash", "pro"]


def test_cache_survives_a_restart(tmp_path: Path) -> None:
    cache_file: Path = tmp_path / "ai-cache.jsonl"
    prompt: AiPrompt = AiPrompt("Question")
    CachedAiProvider(StubAiProvider(), cache_file).response(prompt)

    stub: StubAiProvider = StubAiProvider()
    provider: CachedAiProvider = CachedAiProvider(stub, cache_file)
    assert provider.response(prompt) == "answer-1 to Question"
    assert stub.call_count == 0
    assert len(read_lines(cache_file)) == 1


def test_shared_index_hit_is_copied_into_the_snapshot(tmp_path: Path) -> None:
    other_cache_file: Path = tmp_path / "other" / "ai-cache.jsonl"
    cache_file: Path = tmp_path / "current" / "ai-cache.jsonl"
    prompt: AiPrompt = AiPrompt("Question")
    CachedAiProvider(StubAiProvider(), other_cache_file).response(prompt)

    stub: StubAiProvider = StubAiProvider()
    provider: CachedAiProvider = CachedAiProvider(stub, cache_file, AiCacheIndex.load([other_cache_file]))
    assert provider.response(prompt) == "answer-1 to Question"

    assert stub.call_count == 0
    assert provider.get_cache_stats().hit_count == 1
    copied: dict[str, str] = read_lines(cache_file)[0]
    original: dict[str, str] = read_lines(other_cache_file)[0]
    assert copied["key"] == original["key"]
    assert copied["model"] == original["model"]
    assert copied["response"] == original["response"]


def test_unused_shared_entries_are_not_copied(tmp_path: Path) -> None:
    other_cache_file: Path = tmp_path / "other" / "ai-cache.jsonl"
    cache_file: Path = tmp_path / "current" / "ai-cache.jsonl"
    other_provider: CachedAiProvider = CachedAiProvider(StubAiProvider(), other_cache_file)
    other_provider.response(AiPrompt("Still asked"))
    other_provider.response(AiPrompt("No longer asked"))

    provider: CachedAiProvider = CachedAiProvider(StubAiProvider(), cache_file,
                                                  AiCacheIndex.load([other_cache_file]))
    provider.response(AiPrompt("Still asked"))

    assert len(read_lines(other_cache_file)) == 2
    assert [line["response"] for line in read_lines(cache_file)] == ["answer-1 to Still asked"]


def test_own_cache_file_shadows_the_shared_index(tmp_path: Path) -> None:
    other_cache_file: Path = tmp_path / "other" / "ai-cache.jsonl"
    cache_file: Path = tmp_path / "current" / "ai-cache.jsonl"
    prompt: AiPrompt = AiPrompt("Question")
    CachedAiProvider(StubAiProvider(), other_cache_file).response(prompt)
    cache_file.parent.mkdir(parents=True, exist_ok=True)
    key: str = read_lines(other_cache_file)[0]["key"]
    cache_file.write_text(json.dumps({"key": key, "model": "stub-model", "response": "fresh answer",
                                      "created_at": "2026-09-27T12:00:00"}) + "\n", encoding="utf-8")

    stub: StubAiProvider = StubAiProvider()
    provider: CachedAiProvider = CachedAiProvider(stub, cache_file, AiCacheIndex.load([other_cache_file]))
    assert provider.response(prompt) == "fresh answer"
    assert stub.call_count == 0
    assert len(read_lines(cache_file)) == 1


def test_an_answer_bought_for_one_snapshot_serves_the_next_one(tmp_path: Path) -> None:
    shared_index: AiCacheIndex = AiCacheIndex()
    prompt: AiPrompt = AiPrompt("Question")
    first_cache_file: Path = tmp_path / "first" / "ai-cache.jsonl"
    second_cache_file: Path = tmp_path / "second" / "ai-cache.jsonl"

    first_stub: StubAiProvider = StubAiProvider()
    assert CachedAiProvider(first_stub, first_cache_file, shared_index).response(prompt) == "answer-1 to Question"

    second_stub: StubAiProvider = StubAiProvider()
    second: CachedAiProvider = CachedAiProvider(second_stub, second_cache_file, shared_index)
    assert second.response(prompt) == "answer-1 to Question"

    assert first_stub.call_count == 1
    assert second_stub.call_count == 0
    assert second.get_cache_stats().hit_count == 1
    assert [line["response"] for line in read_lines(second_cache_file)] == ["answer-1 to Question"]


def test_truncated_line_is_skipped(tmp_path: Path) -> None:
    cache_file: Path = tmp_path / "ai-cache.jsonl"
    prompt: AiPrompt = AiPrompt("Question")
    CachedAiProvider(StubAiProvider(), cache_file).response(prompt)
    with cache_file.open("a", encoding="utf-8") as file:
        file.write('{"key": "abc", "resp')

    stub: StubAiProvider = StubAiProvider()
    provider: CachedAiProvider = CachedAiProvider(stub, cache_file)
    assert provider.response(prompt) == "answer-1 to Question"
    assert provider.response(AiPrompt("New question")) == "answer-1 to New question"
    assert stub.call_count == 1


def test_another_model_is_a_miss(tmp_path: Path) -> None:
    cache_file: Path = tmp_path / "ai-cache.jsonl"
    prompt: AiPrompt = AiPrompt("Question")
    CachedAiProvider(StubAiProvider(AiModel("model-a")), cache_file).response(prompt)

    stub: StubAiProvider = StubAiProvider(AiModel("model-b"))
    provider: CachedAiProvider = CachedAiProvider(stub, cache_file)
    provider.response(prompt)

    assert stub.call_count == 1
    assert provider.get_cache_stats().miss_count == 1
    assert [line["model"] for line in read_lines(cache_file)] == ["model-a", "model-b"]


def test_other_instructions_are_a_miss(tmp_path: Path) -> None:
    stub: StubAiProvider = StubAiProvider()
    provider: CachedAiProvider = CachedAiProvider(stub, tmp_path / "ai-cache.jsonl")
    prompt: AiPrompt = AiPrompt("Question")

    provider.response(prompt, AiInstructions("Be brief."))
    provider.response(prompt, AiInstructions("Be verbose."))
    assert stub.instructions == "Be verbose."
    provider.response(prompt, AiInstructions("Be brief."))

    assert stub.call_count == 2
    assert provider.get_cache_stats().hit_count == 1
    assert provider.get_cache_stats().miss_count == 2


def test_key_without_instructions_is_unchanged(tmp_path: Path) -> None:
    cache_file: Path = tmp_path / "ai-cache.jsonl"
    CachedAiProvider(StubAiProvider(), cache_file).response(AiPrompt("Question"))

    expected: str = hashlib.sha256(json.dumps(["stub-model", "Question"]).encode("utf-8")).hexdigest()
    assert read_lines(cache_file)[0]["key"] == expected


def test_offline_miss_returns_none(tmp_path: Path) -> None:
    cache_file: Path = tmp_path / "ai-cache.jsonl"
    stub: StubAiProvider = StubAiProvider()
    provider: CachedAiProvider = CachedAiProvider(stub, cache_file, offline=True)

    assert provider.response(AiPrompt("Question")) is None
    assert stub.call_count == 0
    assert provider.get_cache_stats().miss_count == 1
    assert not cache_file.exists()


def test_offline_hit_is_served_from_the_cache(tmp_path: Path) -> None:
    cache_file: Path = tmp_path / "ai-cache.jsonl"
    prompt: AiPrompt = AiPrompt("Question")
    CachedAiProvider(StubAiProvider(), cache_file).response(prompt)

    provider: CachedAiProvider = CachedAiProvider(StubAiProvider(), cache_file, offline=True)
    assert provider.response(prompt) == "answer-1 to Question"


def test_concurrent_appends_produce_readable_lines(tmp_path: Path) -> None:
    cache_file: Path = tmp_path / "ai-cache.jsonl"
    provider: CachedAiProvider = CachedAiProvider(StubAiProvider(), cache_file)
    prompts: list[AiPrompt] = [AiPrompt(f"Question {i}") for i in range(50)]

    threads: list[threading.Thread] = [threading.Thread(target=provider.response, args=(prompt,))
                                       for prompt in prompts]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join()

    lines: list[dict[str, str]] = read_lines(cache_file)
    assert len(lines) == 50
    assert len({line["key"] for line in lines}) == 50


def test_verify_access_is_delegated(tmp_path: Path) -> None:
    stub: StubAiProvider = StubAiProvider()
    provider: CachedAiProvider = CachedAiProvider(stub, tmp_path / "4-ai" / "ai-cache.jsonl")

    assert provider.verify_access() == "stub-details"
    assert stub.verify_count == 1


def test_offline_verify_access_makes_no_request(tmp_path: Path) -> None:
    stub: StubAiProvider = StubAiProvider()
    provider: CachedAiProvider = CachedAiProvider(stub, tmp_path / "4-ai" / "ai-cache.jsonl", offline=True)

    assert provider.verify_access() is None
    assert stub.verify_count == 0


class BlankAiProvider(StubAiProvider):
    def response(self, prompt: AiPrompt, instructions: Optional[AiInstructions] = None) -> Optional[AiResponseText]:
        super().response(prompt, instructions)
        return AiResponseText(" \n")


def test_blank_answer_is_not_cached_when_blank_is_excluded(tmp_path: Path) -> None:
    cache_file: Path = tmp_path / "ai-cache.jsonl"
    stub: BlankAiProvider = BlankAiProvider()
    provider: CachedAiProvider = CachedAiProvider(stub, cache_file, cache_blank=False)

    assert provider.response(AiPrompt("Question")) == " \n"
    assert provider.response(AiPrompt("Question")) == " \n"

    assert stub.call_count == 2
    assert provider.get_cache_stats().miss_count == 2
    assert not cache_file.exists()


def test_blank_answer_is_cached_by_default(tmp_path: Path) -> None:
    cache_file: Path = tmp_path / "ai-cache.jsonl"
    stub: BlankAiProvider = BlankAiProvider()
    provider: CachedAiProvider = CachedAiProvider(stub, cache_file)

    assert provider.response(AiPrompt("Question")) == " \n"
    assert provider.response(AiPrompt("Question")) == " \n"

    assert stub.call_count == 1
    assert [line["response"] for line in read_lines(cache_file)] == [" \n"]


def test_cached_blank_answer_is_asked_again_when_blank_is_excluded(tmp_path: Path) -> None:
    cache_file: Path = tmp_path / "ai-cache.jsonl"
    prompt: AiPrompt = AiPrompt("Question")
    CachedAiProvider(BlankAiProvider(), cache_file).response(prompt)

    stub: StubAiProvider = StubAiProvider()
    provider: CachedAiProvider = CachedAiProvider(stub, cache_file, cache_blank=False)
    assert provider.response(prompt) == "answer-1 to Question"
    assert stub.call_count == 1
    assert [line["response"] for line in read_lines(cache_file)] == [" \n", "answer-1 to Question"]

    restarted: CachedAiProvider = CachedAiProvider(StubAiProvider(), cache_file, cache_blank=False)
    assert restarted.response(prompt) == "answer-1 to Question"
    assert restarted.get_cache_stats().hit_count == 1


def test_blank_shared_answer_is_not_copied_when_blank_is_excluded(tmp_path: Path) -> None:
    other_cache_file: Path = tmp_path / "other" / "ai-cache.jsonl"
    cache_file: Path = tmp_path / "current" / "ai-cache.jsonl"
    prompt: AiPrompt = AiPrompt("Question")
    CachedAiProvider(BlankAiProvider(), other_cache_file).response(prompt)

    stub: StubAiProvider = StubAiProvider()
    provider: CachedAiProvider = CachedAiProvider(stub, cache_file, AiCacheIndex.load([other_cache_file]),
                                                  cache_blank=False)
    assert provider.response(prompt) == "answer-1 to Question"

    assert stub.call_count == 1
    assert provider.get_cache_stats().miss_count == 1
    assert [line["response"] for line in read_lines(cache_file)] == ["answer-1 to Question"]


def test_offline_cached_blank_answer_is_a_miss_when_blank_is_excluded(tmp_path: Path) -> None:
    cache_file: Path = tmp_path / "ai-cache.jsonl"
    prompt: AiPrompt = AiPrompt("Question")
    CachedAiProvider(BlankAiProvider(), cache_file).response(prompt)

    stub: StubAiProvider = StubAiProvider()
    provider: CachedAiProvider = CachedAiProvider(stub, cache_file, offline=True, cache_blank=False)
    assert provider.response(prompt) is None
    assert stub.call_count == 0
    assert provider.get_cache_stats().miss_count == 1
