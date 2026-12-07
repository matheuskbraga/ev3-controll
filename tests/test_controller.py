"""Controller com o EV3 simulado: conexão, controles, freio, níveis, configuração e reconexão."""

import json

from backend import ev3
from backend.config import load_config
from backend.controller import Controller
from backend.mapping import default_controls


class FakePads:
    """Um controle simulado: o teste define o estado dos componentes."""

    def __init__(self):
        self.state = {}

    def read(self):
        return [{"name": "Xbox 360 Controller", "profile": "Xbox 360", "state": dict(self.state)}]

    def start(self): pass
    def stop(self): pass


def connected_controller():
    c = Controller(load_config(), mock=True, gamepads=False)
    c.gamepads = FakePads()
    c.connect("mock")
    c.tick(0)
    assert c.status == "connected"
    return c


def sent_ops(c):
    return [p[7:] for p in c.robot.serial.sent]


def test_connects_and_logs():
    c = connected_controller()
    state = c.snapshot()
    assert state["connection"]["name"] == "SIMULADO"
    assert any("conectado a 'SIMULADO'" in e["text"] for e in state["log"])
    last = state["log"][-1]["id"]
    assert c.snapshot(since=last)["log"] == []  # só manda o que a interface ainda não viu


def test_left_stick_drives_b_and_c_and_only_sends_on_change():
    c = connected_controller()
    c.gamepads.state = {"left_y": 1.0}
    c.tick(0.1)
    c.tick(0.2)
    ops = sent_ops(c)
    assert ops[-1] == ev3.op_speed(0x02, 50) + ev3.op_speed(0x04, 50)  # B e C a 50% (nível padrão)
    assert ops.count(ops[-1]) == 1  # nada mudou: não reenvia
    snap = c.snapshot()
    assert snap["speeds"] == {"B": 50, "C": 50} and snap["devices"][1]["state"]["left_y"] == 1.0
    c.gamepads.state = {}
    c.tick(0.3)
    assert sent_ops(c)[-1] == ev3.op_stop(0x02) + ev3.op_stop(0x04)


def test_by_default_keyboard_and_buttons_do_nothing():
    c = connected_controller()
    before = len(sent_ops(c))
    c.key("w", True)
    c.gamepads.state = {"a": 1.0, "rt": 1.0}
    c.tick(0.1)
    assert all(ev3.OP_OUTPUT_SPEED not in op[:1] for op in sent_ops(c)[before:])
    assert c.snapshot()["speeds"] == {"B": 0, "C": 0}


def test_ui_brake_and_level():
    c = connected_controller()
    c.hold("brake", True)
    c.tick(0.1)
    assert sent_ops(c)[-1] == ev3.op_stop(ev3.motors_mask("BC"), brake=True)  # só as portas em uso
    c.set_level(3)
    c.tick(0.2)
    assert c.snapshot()["level"] == 3


def test_connection_loss_schedules_reconnect():
    c = connected_controller()

    def broken(_):
        raise OSError("link perdido")

    c.robot.serial.write = broken
    c.gamepads.state = {"left_y": 1.0}
    c.tick(1.0)
    assert c.status == "error" and c.robot is None and c.port == "mock"
    c.next_attempt = 0
    c.tick(2.0)
    assert c.status == "connected"


def test_disconnect_forgets_port():
    c = connected_controller()
    c.disconnect()
    c.tick(1.0)
    assert (c.status, c.port, c.robot) == ("disconnected", None, None)


def test_scan_includes_mock(monkeypatch):
    monkeypatch.setattr("backend.controller.find_ev3_ports", lambda **kw: [])
    c = Controller(load_config(), mock=True, gamepads=False)
    assert c.scan()[0]["device"] == "mock"


def test_set_controls_applies_saves_and_reloads(isolated_settings):
    c = connected_controller()
    controls = default_controls()
    controls["bindings"] = [{"input": "rb", "action": "motor", "port": "A", "speed": 40},
                            {"input": "a", "action": "horn"}]
    controls["ports"]["A"]["brake"] = True
    c.set_controls(controls)
    c.tick(0.1)
    c.gamepads.state = {"rb": 1.0, "a": 1.0}
    c.tick(0.2)
    ops = sent_ops(c)
    assert ev3.op_tone(880, 200, 60) in ops  # buzina no botão A
    assert ops[-1] == ev3.op_speed(0x01, 40) + ev3.op_stop(0x02) + ev3.op_stop(0x04)
    c.gamepads.state = {}
    c.tick(0.3)
    assert sent_ops(c)[-1].startswith(ev3.op_stop(0x01, brake=True))  # garra segura ao soltar
    saved = json.loads(isolated_settings.read_text(encoding="utf-8"))
    assert saved["controls"]["bindings"][0]["port"] == "A"
    assert load_config()["controls"]["ports"]["A"]["brake"] is True  # vale ao abrir o app de novo


def test_test_motor_spins_then_stops():
    c = connected_controller()
    c.test_motor("D")
    c.tick(1.0)
    assert sent_ops(c)[-1] == ev3.op_speed(0x08, 30)
    assert c.snapshot()["testing"] == "D"
    c.tick(1.3)
    assert c.test is not None  # ainda girando
    c.tick(1.7)
    assert sent_ops(c)[-1] == ev3.op_stop(0x08) and c.test is None
