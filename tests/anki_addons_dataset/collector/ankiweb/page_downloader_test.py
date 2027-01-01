from typing import Iterator
from unittest.mock import Mock, call, patch

import pytest
from selenium.common.exceptions import InvalidSessionIdException, SessionNotCreatedException, TimeoutException
from urllib3.exceptions import MaxRetryError, ReadTimeoutError

from anki_addons_dataset.collector.ankiweb.page_downloader import PageDownloader
from anki_addons_dataset.common.data_types import HtmlStr, PageLoadTimeout, ElementWaitTimeout

__MODULE: str = "anki_addons_dataset.collector.ankiweb.page_downloader"
__URL: str = "https://ankiweb.net/shared/addons"
__HTML: HtmlStr = HtmlStr("<html><body><div><main>Addon</main></div></body></html>")


@pytest.fixture
def chrome() -> Iterator[Mock]:
    with patch(f"{__MODULE}.webdriver.Chrome") as chrome_mock:
        yield chrome_mock


@pytest.fixture
def sleep() -> Iterator[Mock]:
    with patch(f"{__MODULE}.time.sleep") as sleep_mock:
        yield sleep_mock


def __working_driver() -> Mock:
    return Mock(page_source=__HTML)


def __failing_driver(error: Exception) -> Mock:
    driver: Mock = Mock()
    driver.get.side_effect = error
    return driver


def test_configures_timeouts(chrome: Mock, page_load_timeout: PageLoadTimeout,
                             element_wait_timeout: ElementWaitTimeout):
    page_downloader: PageDownloader = PageDownloader(page_load_timeout, element_wait_timeout)

    chrome.return_value.set_page_load_timeout.assert_called_once_with(page_load_timeout)
    assert chrome.return_value.command_executor.client_config.timeout == page_load_timeout + 30
    assert page_downloader is not None


def test_load_page_returns_page_source(chrome: Mock, sleep: Mock, page_load_timeout: PageLoadTimeout,
                                       element_wait_timeout: ElementWaitTimeout):
    driver: Mock = __working_driver()
    chrome.side_effect = [driver]
    page_downloader: PageDownloader = PageDownloader(page_load_timeout, element_wait_timeout)

    assert page_downloader.load_page(__URL) == __HTML

    driver.get.assert_called_once_with(__URL)
    sleep.assert_not_called()


def test_restarts_the_browser_after_a_lost_session(chrome: Mock, sleep: Mock, page_load_timeout: PageLoadTimeout,
                                                   element_wait_timeout: ElementWaitTimeout):
    lost: Mock = __failing_driver(InvalidSessionIdException("session deleted"))
    restarted: Mock = __working_driver()
    chrome.side_effect = [lost, restarted]
    page_downloader: PageDownloader = PageDownloader(page_load_timeout, element_wait_timeout)

    assert page_downloader.load_page(__URL) == __HTML

    lost.quit.assert_called_once_with()
    restarted.set_page_load_timeout.assert_called_once_with(page_load_timeout)
    assert restarted.command_executor.client_config.timeout == page_load_timeout + 30
    restarted.get.assert_called_once_with(__URL)
    sleep.assert_called_once_with(5)


def test_retries_when_the_lost_browser_cannot_quit(chrome: Mock, sleep: Mock, page_load_timeout: PageLoadTimeout,
                                                   element_wait_timeout: ElementWaitTimeout):
    lost: Mock = __failing_driver(InvalidSessionIdException("session deleted"))
    lost.quit.side_effect = InvalidSessionIdException("session deleted")
    chrome.side_effect = [lost, __working_driver()]
    page_downloader: PageDownloader = PageDownloader(page_load_timeout, element_wait_timeout)

    assert page_downloader.load_page(__URL) == __HTML


def test_retries_a_failed_browser_start(chrome: Mock, sleep: Mock, page_load_timeout: PageLoadTimeout,
                                        element_wait_timeout: ElementWaitTimeout):
    lost: Mock = __failing_driver(InvalidSessionIdException("session deleted"))
    chrome.side_effect = [lost, SessionNotCreatedException("Chrome failed to start"), __working_driver()]
    page_downloader: PageDownloader = PageDownloader(page_load_timeout, element_wait_timeout)

    assert page_downloader.load_page(__URL) == __HTML

    assert sleep.call_args_list == [call(5), call(10)]


def test_restarts_the_browser_after_chromedriver_died(chrome: Mock, sleep: Mock, page_load_timeout: PageLoadTimeout,
                                                      element_wait_timeout: ElementWaitTimeout):
    chrome.side_effect = [__failing_driver(MaxRetryError(Mock(), "/session")), __working_driver()]
    page_downloader: PageDownloader = PageDownloader(page_load_timeout, element_wait_timeout)

    assert page_downloader.load_page(__URL) == __HTML


def test_restarts_the_browser_when_chromedriver_does_not_answer(chrome: Mock, sleep: Mock,
                                                                page_load_timeout: PageLoadTimeout,
                                                                element_wait_timeout: ElementWaitTimeout):
    hung: Mock = __failing_driver(ReadTimeoutError(Mock(), "/session", "Read timed out."))
    chrome.side_effect = [hung, __working_driver()]
    page_downloader: PageDownloader = PageDownloader(page_load_timeout, element_wait_timeout)

    assert page_downloader.load_page(__URL) == __HTML

    hung.quit.assert_called_once_with()
    sleep.assert_called_once_with(5)


def test_gives_up_after_the_last_attempt(chrome: Mock, sleep: Mock, page_load_timeout: PageLoadTimeout,
                                         element_wait_timeout: ElementWaitTimeout):
    errors: list[InvalidSessionIdException] = [InvalidSessionIdException(f"lost {i}") for i in range(4)]
    chrome.side_effect = [__failing_driver(error) for error in errors]
    page_downloader: PageDownloader = PageDownloader(page_load_timeout, element_wait_timeout)

    with pytest.raises(InvalidSessionIdException) as ex_info:
        page_downloader.load_page(__URL)

    assert ex_info.value is errors[-1]
    assert sleep.call_args_list == [call(5), call(10), call(15)]


def test_does_not_retry_a_timeout(chrome: Mock, sleep: Mock, page_load_timeout: PageLoadTimeout,
                                  element_wait_timeout: ElementWaitTimeout):
    driver: Mock = __failing_driver(TimeoutException("no content"))
    chrome.side_effect = [driver]
    page_downloader: PageDownloader = PageDownloader(page_load_timeout, element_wait_timeout)

    with pytest.raises(TimeoutException):
        page_downloader.load_page(__URL)

    driver.get.assert_called_once_with(__URL)
    driver.quit.assert_not_called()
    sleep.assert_not_called()
