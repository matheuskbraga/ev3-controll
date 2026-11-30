"""Direção (velocidades dos motores) e leitura das entradas."""

import pytest

from backend.config import load_config, migrate
from backend.drive import Drive, describe, motor_warnings, normalize_motors
from backend.inputs import Command, Keyboard, deadzone, merge, pick_profile, read_pad

CONFIG = load_config()


def make_drive(level=3, motors=None):
    return Drive(motors or CONFIG["motors"], CONFIG["drive"], level=level)


def test_default_ports_drive_and_claw():
    d = make_drive()  # 100%: B esquerda, C direita, A garra (mecanismo 1)
    assert d.compute(Command(throttle=1))[0] == {"A": 0, "B": 100, "C": 100}
    assert d.compute(Command(steering=1))[0] == {"A": 0, "B": 60, "C": -60}  # gira no lugar
    assert d.compute(Command(held={"mech1_forward"}))[0]["A"] == 50
    assert d.compute(Command(throttle=1, held={"brake"}))[0] == {"A": 0, "B": 0, "C": 0}
    assert d.used_ports == ["A", "B", "C"] and d.brake_ports == {"A"}  # a garra segura ao parar


def test_four_wheel_robot_two_claws_and_invert():
    motors = {
        "A": {"role": "left"}, "B": {"role": "left", "invert": True},
        "C": {"role": "right"}, "D": {"role": "mechanism", "slot": 2, "speed": 80, "name": "Braço"},
    }
    speeds, summary = make_drive(motors=motors).compute(Command(throttle=1, held={"mech2_backward"}))
    assert speeds == {"A": 100, "B": -100, "C": 100, "D": -80}
    assert summary["left"] == {"ports": "AB", "speed": 100}  # a tela mostra a intenção, sem a inversão
    assert summary["mechanisms"] == [{"port": "D", "slot": 2, "name": "Braço", "speed": -80}]


def test_unused_ports_are_never_touched():
    motors = {"B": {"role": "left"}, "C": {"role": "right"}}
    assert set(make_drive(motors=motors).compute(Command(throttle=1))[0]) == {"B", "C"}


def test_normalize_validates_and_fills_defaults():
    m = normalize_motors({"A": {"role": "mechanism", "speed": 500, "name": "  Garra  "}})
    assert m["A"] == {"role": "mechanism", "name": "Garra", "invert": False, "speed": 100, "brake": False, "slot": 1}
    assert m["D"]["role"] == "none"
    with pytest.raises(ValueError):
        normalize_motors({"A": {"role": "voar"}})
    with pytest.raises(ValueError):
        normalize_motors({"A": {"role": "mechanism", "slot": 3}})
    assert motor_warnings(m)  # sem tração: avisa


def test_migrates_version_1_config():
    old = {"motors": {"left": "C", "right": "B", "aux": "D", "invert_left": True, "aux_speed": 30},
           "keyboard": {"aux_forward": ["KeyE"]}, "gamepads": [{"buttons": {"5": "aux_forward"}}]}
    new = migrate(old)
    assert new["motors"]["C"]["role"] == "left" and new["motors"]["C"]["invert"] is True
    assert new["motors"]["D"] == {"role": "mechanism", "name": "Garra", "slot": 1, "speed": 30}
    assert new["keyboard"] == {"mech1_forward": ["KeyE"]}
    assert new["gamepads"][0]["buttons"] == {"5": "mech1_forward"}


def test_levels_are_clamped():
    d = make_drive(0)
    assert not d.change_level(-1)
    assert d.change_level(+1) and d.max_speed == 50
    d.set_level(99)
    assert d.max_speed == 100


def test_describe():
    assert describe({"B": 60, "C": -40, "A": 0}) == "B +60 · C -40 · A 0"


def test_keyboard_uses_physical_key_codes():
    kb = Keyboard(CONFIG["keyboard"])
    assert kb.set_key("KeyW", True) and kb.set_key("Space", True)
    assert not kb.set_key("KeyX", True)  # tecla sem função
    cmd = kb.read()
    assert (cmd.throttle, cmd.held, cmd.source) == (1, {"brake"}, "Teclado")
    kb.release_all()
    assert kb.read().throttle == 0


def test_merge_prefers_largest_movement():
    m = merge([Command(0.3, 0, {"horn"}, "Teclado"), Command(-1, 0.5, set(), "Xbox")])
    assert (m.throttle, m.steering, m.held) == (-1, 0.5, {"horn"})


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


def test_read_pad_stick_buttons_and_trigger_arming():
    xbox = pick_profile("Xbox 360 Controller", CONFIG["gamepads"])
    armed = set()
    # Gatilho em 0 antes de ser visto em repouso: ignorado (não sai andando sozinho).
    cmd = read_pad(FakePad([0, 0, 0, 0, 0, 0], buttons={0}), xbox, 0.15, armed)
    assert cmd.throttle == 0 and cmd.held == {"horn"}
    read_pad(FakePad([0, 0, -1, 0, 0, -1]), xbox, 0.15, armed)  # gatilhos em repouso
    assert read_pad(FakePad([0, 0, -1, 0, 0, 1]), xbox, 0.15, armed).throttle == 1  # RT
    assert read_pad(FakePad([1, -1, -1, 0, 0, -1]), xbox, 0.15, armed).steering == 1
    assert read_pad(FakePad([0, 0, -1, 0, 0, -1], hat=(0, -1)), xbox, 0.15, armed).throttle == -1


def test_profiles_and_deadzone():
    names = {pick_profile(n, CONFIG["gamepads"])["name"] for n in ("PS4 Controller", "USB Gamepad")}
    assert names == {"PS4", "SNES"}
    assert pick_profile("Outro", CONFIG["gamepads"]) is CONFIG["gamepads"][-1]
    assert deadzone(0.1, 0.15) == 0 and deadzone(-1, 0.15) == -1
