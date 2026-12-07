"""Mapeamento (componentes -> motores) e leitura das entradas."""

import json

import pytest

from backend import config
from backend.config import load_config
from backend.inputs import Keyboard, deadzone, label, merge, pick_profile, read_pad
from backend.mapping import Mapper, default_controls, describe, normalize_controls

CONFIG = load_config()
LEVELS = CONFIG["drive"]["speed_levels"]


def mapper(controls=None, level=3):
    return Mapper(controls or default_controls(), LEVELS, level)


def test_default_is_left_stick_on_b_and_c_only():
    m = mapper()  # 100%
    assert m.used_ports == ["B", "C"]
    assert m.compute({"left_y": 1.0})[0] == {"B": 100, "C": 100}
    assert m.compute({"left_x": 1.0})[0] == {"B": 60, "C": -60}  # gira no lugar
    # Nada mais mexe no robô por padrão: botões, gatilhos, outro analógico, teclado.
    assert m.compute({"a": 1.0, "rt": 1.0, "right_y": 1.0, "key:w": 1.0, "up": 1.0})[0] == {"B": 0, "C": 0}


def test_bindings_buttons_triggers_axes_and_actions():
    controls = default_controls()
    controls["bindings"] = [
        {"input": "rb", "action": "motor", "port": "A", "speed": 40},                  # botão: velocidade fixa
        {"input": "lb", "action": "motor", "port": "A", "speed": 40, "invert": True},  # ... e o sentido oposto
        {"input": "rt", "action": "motor", "port": "D", "speed": 80},                  # gatilho: proporcional
        {"input": "right_y", "action": "motor", "port": "D", "speed": 50},             # eixo: proporcional
        {"input": "key:h", "action": "horn"},
        {"input": "b", "action": "brake"},
    ]
    m = mapper(controls)
    assert m.used_ports == ["A", "B", "C", "D"]
    speeds, held, _ = m.compute({"rb": 1.0, "rt": 0.5, "right_y": -0.2, "key:h": 1.0})
    assert speeds == {"A": 40, "B": 0, "C": 0, "D": 30} and held == {"horn"}
    assert m.compute({"lb": 1.0})[0]["A"] == -40
    speeds, held, _ = m.compute({"b": 1.0, "left_y": 1.0, "rb": 1.0})
    assert held == {"brake"} and set(speeds.values()) == {0}


def test_port_invert_and_brake_hold():
    controls = default_controls()
    controls["ports"]["C"] = {"invert": True, "brake": True}
    m = mapper(controls)
    assert m.compute({"left_y": 1.0})[0] == {"B": 100, "C": -100}
    assert m.brake_ports == {"C"}


def test_tank_mode_and_keyboard_drive():
    controls = default_controls()
    controls["drive"].update(mode="tank", left=["A", "B"])
    assert mapper(controls).compute({"left_y": 1.0, "right_y": -0.5})[0] == {"A": 100, "B": 100, "C": -50}
    controls["drive"].update(mode="arcade", source="wasd")
    assert mapper(controls, level=0).compute({"key:w": 1.0})[0] == {"A": 30, "B": 30, "C": 30}


def test_drive_can_be_disabled_and_levels_clamp():
    controls = default_controls()
    controls["drive"]["enabled"] = False
    assert mapper(controls).used_ports == []
    m = mapper(level=0)
    assert not m.change_level(-1) and m.change_level(+1) and m.max_speed == 50
    m.set_level(99)
    assert m.max_speed == 100


def test_normalize_validates():
    with pytest.raises(ValueError, match="mesmo tempo"):
        normalize_controls({"drive": {"left": ["B"], "right": ["B"]}})
    with pytest.raises(ValueError, match="componente"):
        normalize_controls({"bindings": [{"input": "", "action": "horn"}]})
    with pytest.raises(ValueError, match="porta"):
        normalize_controls({"bindings": [{"input": "a", "action": "motor", "port": "E"}]})
    c = normalize_controls({"bindings": [{"input": "key:q", "action": "motor", "port": "a", "speed": 500}]})
    assert c["bindings"][0] == {"input": "key:q", "action": "motor", "port": "A", "speed": 100, "invert": False}


def test_old_settings_are_ignored(isolated_settings):
    isolated_settings.write_text(json.dumps({"motors": {"A": {"role": "left"}}}), encoding="utf-8")
    assert load_config()["controls"] == CONFIG["controls"]
    config.save_settings({"controls": default_controls()})
    assert "motors" not in json.loads(isolated_settings.read_text(encoding="utf-8"))


def test_describe_and_labels():
    assert describe({"B": 60, "C": -40, "A": 0}) == "B +60 · C -40 · A 0"
    assert label("rt") == "Gatilho RT / R2" and label("key:space") == "Tecla SPACE"


def test_keyboard_and_merge():
    kb = Keyboard()
    kb.set_key("W", True)
    assert kb.read() == {"key:w": 1.0}
    kb.release_all()
    assert kb.read() == {}
    assert merge([{"left_y": 0.3, "a": 1.0}, {"left_y": -1.0}]) == {"left_y": -1.0, "a": 1.0}


class FakePad:
    """Imita um pygame Joystick: eixos, botões e hat."""

    def __init__(self, axes, buttons=(), hat=(0, 0)):
        self.axes, self.buttons, self.hat = list(axes), set(buttons), hat

    def get_name(self): return "Xbox 360 Controller"
    def get_instance_id(self): return 1
    def get_numaxes(self): return len(self.axes)
    def get_axis(self, i): return self.axes[i]
    def get_numbuttons(self): return 11
    def get_button(self, i): return i in self.buttons
    def get_numhats(self): return 1
    def get_hat(self, i): return self.hat


def test_read_pad_components_and_trigger_arming():
    xbox = pick_profile("Xbox 360 Controller", CONFIG["gamepads"])
    armed = set()
    # Gatilho em 0 antes de ser visto em repouso: ignorado (o robô não sai andando sozinho).
    state = read_pad(FakePad([0, -1, 0, 0, 0, 0], buttons={0}), xbox, 0.15, armed)
    assert state["left_y"] == 1.0 and state["a"] == 1.0 and state["rt"] == 0.0  # para cima = positivo
    read_pad(FakePad([0, 0, -1, 0, 0, -1]), xbox, 0.15, armed)  # gatilhos em repouso
    state = read_pad(FakePad([0, 0, -1, 0.5, 0, 1], hat=(1, 0)), xbox, 0.15, armed)
    assert state["rt"] == 1.0 and state["right"] == 1.0 and 0 < state["right_x"] < 1


def test_profiles_and_deadzone():
    names = [pick_profile(n, CONFIG["gamepads"])["name"]
             for n in ("Xbox 360 Controller", "Xbox Series X Controller", "PS4 Controller", "USB Gamepad", "Outro")]
    assert names == ["Xbox 360", "Xbox One / Series", "PS4", "SNES", "Genérico"]
    assert deadzone(0.1, 0.15) == 0 and deadzone(-1, 0.15) == -1
