"""Runs before every test."""
import pytest

from fineprint import config


@pytest.fixture(autouse=True)
def empty_upload_folder(tmp_path_factory, monkeypatch):
    """Tests must never see the files you uploaded on your own computer."""
    monkeypatch.setattr(config, "UPLOAD_DIR", tmp_path_factory.mktemp("no_uploads"))
    monkeypatch.setattr(config, "DB_PATH", tmp_path_factory.mktemp("database") / "test.db")
