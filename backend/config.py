"""Caminhos do aplicativo, leitura da configuração e gravação dos ajustes do usuário.

Ordem (cada uma sobrepõe a anterior):
    1. config.json que vem com o app (padrão)
    2. config.json ao lado do .exe (ajustes manuais, opcional)
    3. ev3-settings.json (gravado pelo próprio app, ex.: aba Motores)
"""

import json
import sys
from pathlib import Path

FROZEN = getattr(sys, "frozen", False)  # True quando roda como .exe (PyInstaller)

# Arquivos que vêm com o app (interface, configuração padrão).
RESOURCES = Path(getattr(sys, "_MEIPASS", Path(__file__).resolve().parent.parent))
FRONTEND = RESOURCES / "frontend"

# Pasta do usuário: ao lado do .exe na versão instalada, ou a raiz do projeto.
HOME = Path(sys.executable).parent if FROZEN else RESOURCES
SETTINGS_FILE = HOME / "ev3-settings.json"

# Nomes de ações da versão 1.0 -> nomes atuais.
RENAMED_ACTIONS = {"aux_forward": "mech1_forward", "aux_backward": "mech1_backward"}


def merge(base: dict, override: dict) -> dict:
    """Mescla dicionários recursivamente; listas e valores simples são substituídos."""
    result = dict(base)
    for key, value in override.items():
        if isinstance(value, dict) and isinstance(result.get(key), dict):
            result[key] = merge(result[key], value)
        else:
            result[key] = value
    return result


def migrate(config: dict) -> dict:
    """Converte configurações da versão 1.0 (motores left/right/aux) para o formato por porta."""
    motors = config.get("motors", {})
    if isinstance(motors.get("left"), str):
        new = {port: {"role": "none"} for port in "ABCD"}
        new[motors["left"]] = {"role": "left", "name": "Roda esquerda", "invert": motors.get("invert_left", False)}
        new[motors["right"]] = {"role": "right", "name": "Roda direita", "invert": motors.get("invert_right", False)}
        if motors.get("aux"):
            new[motors["aux"]] = {"role": "mechanism", "name": "Garra", "slot": 1,
                                  "speed": motors.get("aux_speed", 50)}
        config["motors"] = new
    keyboard = config.get("keyboard", {})
    for old, new_name in RENAMED_ACTIONS.items():
        if old in keyboard:
            keyboard.setdefault(new_name, keyboard.pop(old))
    for profile in config.get("gamepads", []):
        buttons = profile.get("buttons", {})
        for key, action in list(buttons.items()):
            buttons[key] = RENAMED_ACTIONS.get(action, action)
    return config


def _read(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def load_config() -> dict:
    default_file = RESOURCES / "config.json"
    config = _read(default_file)
    user_file = HOME / "config.json"
    if user_file.exists() and user_file.resolve() != default_file.resolve():
        config = merge(config, _read(user_file))
    if SETTINGS_FILE.exists():
        config = merge(config, _read(SETTINGS_FILE))
    return migrate(config)


def save_settings(changes: dict) -> None:
    """Grava ajustes feitos no app (ex.: {"motors": {...}}) em ev3-settings.json."""
    current = _read(SETTINGS_FILE) if SETTINGS_FILE.exists() else {}
    current.update(changes)
    SETTINGS_FILE.write_text(json.dumps(current, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
