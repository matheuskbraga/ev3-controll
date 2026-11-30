import tempfile
from pathlib import Path

import pytest

from backend import config

# Já na importação: módulos de teste que leem a configuração no topo não veem o arquivo real.
config.SETTINGS_FILE = Path(tempfile.mkdtemp()) / "ev3-settings.json"


@pytest.fixture(autouse=True)
def isolated_settings(tmp_path, monkeypatch):
    """Os testes nunca leem nem gravam o ev3-settings.json real do usuário."""
    monkeypatch.setattr(config, "SETTINGS_FILE", tmp_path / "ev3-settings.json")
    return tmp_path / "ev3-settings.json"
