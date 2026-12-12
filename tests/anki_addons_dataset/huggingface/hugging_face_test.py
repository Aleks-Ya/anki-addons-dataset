import tempfile
from pathlib import Path

from anki_addons_dataset.huggingface.hugging_face import HuggingFace


def test_create_dataset_card():
    bundle_dir: Path = Path(tempfile.mkdtemp())
    exp_file: Path = bundle_dir / "README.md"
    assert not exp_file.exists()
    HuggingFace.create_dataset_card(bundle_dir)
    assert exp_file.exists()


def test_create_git_attributes_stores_packages_and_excel_files_in_lfs(tmp_path: Path):
    HuggingFace.create_git_attributes(tmp_path)

    rules: list[str] = (tmp_path / ".gitattributes").read_text().splitlines()
    for pattern in ["*.ankiaddon", "*.xlsx", "*.parquet", "*.zip"]:
        assert f"{pattern} filter=lfs diff=lfs merge=lfs -text" in rules
    assert not [rule for rule in rules if rule.startswith(("packages/", "history/", "latest/"))]
