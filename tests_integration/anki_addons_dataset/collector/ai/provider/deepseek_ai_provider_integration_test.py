from typing import Optional

from anki_addons_dataset.collector.ai.provider.ai_provider import AiProvider, AiPrompt, AiResponseText
from anki_addons_dataset.collector.ai.provider.deepseek_ai_provider import DeepSeekAiProvider
from anki_addons_dataset.common.data_types import AiModel
from anki_addons_dataset.config.app_config import AppConfig


def test_response(integration_config: AppConfig, ai_model: AiModel) -> None:
    api_key: str = integration_config.ai.api_key_file.read_text().strip()
    ai_provider: AiProvider = DeepSeekAiProvider(integration_config.ai.endpoint, api_key, ai_model,
                                                     integration_config.ai.check_peak_hours)
    prompt: AiPrompt = AiPrompt("What is the capital of France?")
    answer: Optional[AiResponseText] = ai_provider.response(prompt)
    print(answer)
    assert answer is not None


def test_verify_access(integration_config: AppConfig, ai_model: AiModel) -> None:
    api_key: str = integration_config.ai.api_key_file.read_text().strip()
    ai_provider: AiProvider = DeepSeekAiProvider(integration_config.ai.endpoint, api_key, ai_model,
                                                     integration_config.ai.check_peak_hours)
    details: Optional[str] = ai_provider.verify_access()
    print(details)
    assert details is not None
    assert details.startswith("balance ")
