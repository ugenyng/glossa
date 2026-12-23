import pytest


@pytest.fixture(autouse=True)
def private_data_dir(tmp_path, monkeypatch):
    """Tests never touch the real settings, history or log."""
    monkeypatch.setenv("GLOSSA_DATA_DIR", str(tmp_path))
    return tmp_path
