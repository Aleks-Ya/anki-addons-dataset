import logging
import time
from logging import Logger
from typing import Optional, cast

from selenium import webdriver
from selenium.common.exceptions import TimeoutException, WebDriverException
from selenium.webdriver.chrome.options import Options
from selenium.webdriver.chrome.webdriver import WebDriver
from selenium.webdriver.common.by import By
from selenium.webdriver.remote.remote_connection import RemoteConnection
from selenium.webdriver.support import expected_conditions
from selenium.webdriver.support.wait import WebDriverWait
from urllib3.exceptions import HTTPError

from anki_addons_dataset.common.data_types import HtmlStr, PageLoadTimeout, ElementWaitTimeout

log: Logger = logging.getLogger(__name__)


class PageDownloader:
    __attempts: int = 4
    __retry_delay_seconds: int = 5
    __driver_response_margin_seconds: int = 30

    def __init__(self, page_load_timeout: PageLoadTimeout, element_wait_timeout: ElementWaitTimeout) -> None:
        self.__page_load_timeout: PageLoadTimeout = page_load_timeout
        self.__element_wait_timeout: ElementWaitTimeout = element_wait_timeout
        self.__driver: Optional[WebDriver] = None
        self.__driver = self.__start_browser()

    def __del__(self) -> None:
        self.__quit_browser()

    def load_page(self, url: str, wait_xpath: str = "/html/body/div/main") -> HtmlStr:
        for attempt in range(1, self.__attempts):
            try:
                return self.__load(url, wait_xpath)
            except TimeoutException:
                raise
            except (WebDriverException, HTTPError) as e:
                reason: str = str(e).partition("\n")[0]
                log.warning(f"Browser failed on {url} (attempt {attempt}), restarting it: "
                            f"{type(e).__name__}: {reason}")
                self.__quit_browser()
                time.sleep(attempt * self.__retry_delay_seconds)
        return self.__load(url, wait_xpath)

    def __load(self, url: str, wait_xpath: str) -> HtmlStr:
        if self.__driver is None:
            self.__driver = self.__start_browser()
        self.__driver.get(url)
        WebDriverWait(self.__driver, self.__element_wait_timeout).until(
            expected_conditions.presence_of_element_located((By.XPATH, wait_xpath)))
        return HtmlStr(self.__driver.page_source)

    def __start_browser(self) -> WebDriver:
        options: Options = Options()
        options.add_argument('--headless')
        driver: WebDriver = webdriver.Chrome(options=options)
        connection: RemoteConnection = cast(RemoteConnection, driver.command_executor)
        connection.client_config.timeout = self.__page_load_timeout + self.__driver_response_margin_seconds
        driver.set_page_load_timeout(self.__page_load_timeout)
        return driver

    def __quit_browser(self) -> None:
        driver: Optional[WebDriver] = self.__driver
        self.__driver = None
        if driver is None:
            return
        try:
            driver.quit()
        except Exception as e:
            log.debug(f"Cannot quit the browser: {type(e).__name__}: {e}")
