import pytest


@pytest.fixture(autouse=True)
def database(tmp_path, monkeypatch):
    """Give every test its own fresh database."""
    monkeypatch.setenv("UNDERCOVER_DB", str(tmp_path / "test.db"))
