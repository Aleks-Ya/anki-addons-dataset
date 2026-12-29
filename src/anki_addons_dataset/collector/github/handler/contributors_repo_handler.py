from pathlib import Path
from typing import Any, Optional

from requests import Response

from anki_addons_dataset.collector.github.handler.repo_handler import RepoHandler
from anki_addons_dataset.common.data_types import GithubContributor, GithubRepo, GithubUserName
from anki_addons_dataset.common.json_helper import JsonHelper


class ContributorsRepoHandler(RepoHandler):
    page_size: int = 100

    def __init__(self, repo: GithubRepo, raw_dir: Path, stage_dir: Path,
                 prev_raw_dir: Optional[Path] = None, page: int = 1) -> None:
        super().__init__(repo, raw_dir, stage_dir, prev_raw_dir)
        self.__page: int = page

    def _get_raw_filename(self) -> str:
        return self.__filename()

    def _get_stage_filename(self) -> str:
        return self.__filename()

    def get_url(self) -> str:
        url: str = f"https://api.github.com/repos/{self._repo.user}/{self._repo.repo_name}/contributors" \
                   f"?per_page={ContributorsRepoHandler.page_size}"
        return url if self.__page == 1 else f"{url}&page={self.__page}"

    def __filename(self) -> str:
        return "contributors" if self.__page == 1 else f"contributors-page-{self.__page}"

    def status_204(self, response: Response) -> None:
        raw_file: Path = self.get_raw_file()
        JsonHelper.write_content_to_file("[]", raw_file)

    def _extract_return_value_from_dict(self, content_obj: Any) -> Optional[list[GithubContributor]]:
        if not isinstance(content_obj, list):
            return None
        return [GithubContributor(GithubUserName(contributor["login"]), contributor.get("contributions", 0))
                for contributor in content_obj if contributor.get("login")]

    def _prepare_stage_dict(self, return_value: Optional[list[GithubContributor]]) -> dict[str, Any]:
        contributors: Optional[list[dict[str, Any]]] = \
            [{"login": contributor.login, "contributions": contributor.contributions} for contributor in return_value] \
            if return_value is not None else None
        return {"contributors": contributors}
