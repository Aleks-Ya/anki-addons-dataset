import json
import tempfile
from pathlib import Path
from typing import Any

import yaml

from anki_addons_dataset.huggingface.hugging_face import HuggingFace


def test_create_dataset_card():
    bundle_dir: Path = Path(tempfile.mkdtemp())
    exp_file: Path = bundle_dir / "README.md"
    assert not exp_file.exists()
    HuggingFace.create_dataset_card(bundle_dir)
    assert exp_file.exists()


def test_dataset_card_configs_point_to_the_published_tables(tmp_path: Path):
    HuggingFace.create_dataset_card(tmp_path)

    schema_file: Path = Path(__file__).parents[3] / "docs" / "dataset" / "schema.json"
    tables: list[str] = list(json.loads(schema_file.read_text())["tables"])
    card: dict[str, Any] = yaml.safe_load((tmp_path / "README.md").read_text().split("---\n")[1])
    act_files: dict[str, str] = {config["config_name"]: config["data_files"] for config in card["configs"]}
    assert act_files == {"default" if table == "data" else table: f"latest/{table}.parquet" for table in tables}


def test_create_git_attributes_stores_packages_in_lfs(tmp_path: Path):
    HuggingFace.create_git_attributes(tmp_path)

    rules: list[str] = (tmp_path / ".gitattributes").read_text().splitlines()
    for pattern in ["*.ankiaddon", "*.parquet", "*.zip"]:
        assert f"{pattern} filter=lfs diff=lfs merge=lfs -text" in rules
    assert not [rule for rule in rules if rule.startswith(("packages/", "history/", "latest/"))]
