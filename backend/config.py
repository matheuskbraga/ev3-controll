"""Caminhos do aplicativo, leitura da configuração e gravação dos ajustes do usuário.

Ordem (cada uma sobrepõe a anterior):
    1. config.json que vem com o app (padrão)
    2. config.json ao lado do .exe (ajustes manuais, opcional)
    3. ev3-settings.json (gravado pelo próprio app: tela Configuração)
"""

import json
import sys
from pathlib import Path

FROZEN = getattr(sys, "frozen", False)  # True quando roda como .exe (PyInstaller)

# Arquivos que vêm com o app (configuração padrão).
RESOURCES = Path(getattr(sys, "_MEIPASS", Path(__file__).resolve().parent.parent))

# Pasta do usuário: ao lado do .exe na versão instalada, ou a raiz do projeto.
HOME = Path(sys.executable).parent if FROZEN else RESOURCES
SETTINGS_FILE = HOME / "ev3-settings.json"


def merge(base: dict, override: dict) -> dict:
    """Mescla dicionários recursivamente; listas e valores simples são substituídos."""
    result = dict(base)
    for key, value in override.items():
        if isinstance(value, dict) and isinstance(result.get(key), dict):
            result[key] = merge(result[key], value)
        else:
            result[key] = value
    return result


def clean(override: dict) -> dict:
    """Ignora formatos antigos (até a versão 1.1): funções das portas, teclas e perfis sem "axes".

    Desde a 1.2, tudo isso fica em "controls" (tela Configuração) e o padrão vale de novo.
    """
    override = {k: v for k, v in override.items() if k not in ("keyboard", "motors")}
    pads = override.get("gamepads")
    if isinstance(pads, list) and any("axes" not in p for p in pads):
        del override["gamepads"]
    return override


def _read(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def load_config() -> dict:
    default_file = RESOURCES / "config.json"
    config = _read(default_file)
    user_file = HOME / "config.json"
    if user_file.exists() and user_file.resolve() != default_file.resolve():
        config = merge(config, clean(_read(user_file)))
    if SETTINGS_FILE.exists():
        config = merge(config, clean(_read(SETTINGS_FILE)))
    return config


def save_settings(changes: dict) -> None:
    """Grava ajustes feitos no app (ex.: {"controls": {...}}) em ev3-settings.json."""
    current = clean(_read(SETTINGS_FILE)) if SETTINGS_FILE.exists() else {}
    current.update(changes)
    SETTINGS_FILE.write_text(json.dumps(current, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
