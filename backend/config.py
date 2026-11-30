"""Caminhos do aplicativo e carregamento da configuração."""

import json
import sys
from pathlib import Path

FROZEN = getattr(sys, "frozen", False)  # True quando roda como .exe (PyInstaller)

# Arquivos que vêm com o app (interface, configuração padrão).
RESOURCES = Path(getattr(sys, "_MEIPASS", Path(__file__).resolve().parent.parent))
FRONTEND = RESOURCES / "frontend"

# Pasta do usuário: ao lado do .exe na versão instalada, ou a raiz do projeto.
HOME = Path(sys.executable).parent if FROZEN else RESOURCES


def merge(base: dict, override: dict) -> dict:
    """Mescla dicionários recursivamente; listas e valores simples são substituídos."""
    result = dict(base)
    for key, value in override.items():
        if isinstance(value, dict) and isinstance(result.get(key), dict):
            result[key] = merge(result[key], value)
        else:
            result[key] = value
    return result


def load_config() -> dict:
    """Configuração padrão + ajustes do usuário (config.json ao lado do .exe)."""
    default_file = RESOURCES / "config.json"
    config = json.loads(default_file.read_text(encoding="utf-8"))
    user_file = HOME / "config.json"
    if user_file.exists() and user_file.resolve() != default_file.resolve():
        config = merge(config, json.loads(user_file.read_text(encoding="utf-8")))
    return config
