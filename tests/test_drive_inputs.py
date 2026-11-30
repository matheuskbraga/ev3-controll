"""Direção (velocidades dos motores) e leitura das entradas."""

from backend.config import load_config
from backend.drive import Drive, describe
from backend.inputs import Command, Keyboard, deadzone, merge, pick_profile, read_pad

CONFIG = load_config()


def make_drive(level=3):
    drive = Drive(CONFIG["motors"], CONFIG["drive"])
    drive.set_level(level)
    return drive


def test_speeds_forward_turn_aux_and_brake():
    d = make_drive()  # 100%
    assert d.speeds(Command(throttle=1)) == {"B": 100, "C": 100, "A": 0}
    assert d.speeds(Command(steering=1)) == {"B": 60, "C": -60, "A": 0}  # gira no lugar
    assert d.speeds(Command(held={"aux_forward"}))["A"] == 50
    assert d.speeds(Command(throttle=1, held={"brake"})) == {"B": 0, "C": 0, "A": 0}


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
    assert not kb.set_key("KeyZ", True)  # tecla sem função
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
