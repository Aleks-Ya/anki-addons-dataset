import logging
from datetime import datetime, timedelta, timezone, tzinfo
from logging import Logger
from typing import Any, Optional
from urllib.parse import urlparse

import requests
from requests import Response

from anki_addons_dataset.collector.ai.provider.ai_provider import AiPrompt, AiResponseText, AiInstructions
from anki_addons_dataset.collector.ai.provider.openai_ai_provider import OpenAiAiProvider
from anki_addons_dataset.common.data_types import AiModel

log: Logger = logging.getLogger(__name__)

PEAK_HOURS_DESCRIPTION: str = "01:00-04:00 and 06:00-10:00 UTC, Monday through Friday"


class DeepSeekAiProvider(OpenAiAiProvider):
    __domain: str = "deepseek.com"
    __balance_timeout_seconds: int = 30

    def __init__(self, endpoint: str, api_key: str, model: AiModel, check_peak_hours: bool = True):
        super().__init__(endpoint, api_key, model)
        self.__check_peak_hours: bool = check_peak_hours

    @staticmethod
    def owns(endpoint: str) -> bool:
        host: str = (urlparse(endpoint).hostname or "").lower()
        return host == DeepSeekAiProvider.__domain or host.endswith(f".{DeepSeekAiProvider.__domain}")

    @staticmethod
    def is_peak(now_utc: datetime) -> bool:
        return now_utc.weekday() < 5 and (1 <= now_utc.hour < 4 or 6 <= now_utc.hour < 10)

    @staticmethod
    def next_off_peak(now_utc: datetime) -> tuple[datetime, datetime]:
        hour: timedelta = timedelta(hours=1)
        start: datetime = now_utc
        while DeepSeekAiProvider.is_peak(start):
            start = start.replace(minute=0, second=0, microsecond=0) + hour
        end: datetime = start.replace(minute=0, second=0, microsecond=0)
        while not DeepSeekAiProvider.is_peak(end):
            end += hour
        return start, end

    @staticmethod
    def peak_hours_message(now_utc: datetime, local_tz: Optional[tzinfo]) -> str:
        start, end = DeepSeekAiProvider.next_off_peak(now_utc)
        now_local: datetime = now_utc.astimezone(local_tz)
        start_local: datetime = start.astimezone(local_tz)
        end_local: datetime = end.astimezone(local_tz)
        return (f"DeepSeek peak hours ({PEAK_HOURS_DESCRIPTION}): it is {now_local:%Y-%m-%d %H:%M:%S %Z} and the rate "
                f"is double the off-peak one. The next off-peak window is from "
                f"{start_local:%Y-%m-%d %H:%M %Z} to {end_local:%Y-%m-%d %H:%M %Z}. "
                f"Pass --ignore-peak-hours to run now at the peak rate.")

    def response(self, prompt: AiPrompt, instructions: Optional[AiInstructions] = None) -> Optional[AiResponseText]:
        now_utc: datetime = datetime.now(timezone.utc)
        if self.__check_peak_hours and self.is_peak(now_utc):
            raise RuntimeError(self.peak_hours_message(now_utc, None))
        return super().response(prompt, instructions)

    def verify_access(self) -> Optional[str]:
        super().verify_access()
        return self.__balance()

    def __balance(self) -> Optional[str]:
        url: str = f"{self._get_endpoint().rstrip('/')}/user/balance"
        response: Response = requests.get(url, headers={"Authorization": f"Bearer {self._get_api_key()}"},
                                          timeout=self.__balance_timeout_seconds)
        response.raise_for_status()
        balance: dict[str, Any] = response.json()
        if not balance.get("is_available"):
            raise PermissionError(f"DeepSeek balance is not available for API requests: {url}")
        balance_infos: list[dict[str, Any]] = balance.get("balance_infos") or []
        if not balance_infos:
            log.warning(f"DeepSeek reported no balance details: {balance}")
            return None
        balance_info: dict[str, Any] = balance_infos[0]
        return f"balance {balance_info.get('total_balance')} {balance_info.get('currency')}"
