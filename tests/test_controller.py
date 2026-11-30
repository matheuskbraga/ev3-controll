"""Controller com o EV3 simulado: conexão, teclado, freio, níveis, motores e reconexão."""

import json

from backend import ev3
from backend.config import load_config
from backend.controller import Controller


def connected_controller():
    c = Controller(load_config(), mock=True, gamepads=False)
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


def test_key_drives_motors_and_only_sends_on_change():
    c = connected_controller()
    c.key("KeyW", True)
    c.tick(0.1)
    c.tick(0.2)
    ops = sent_ops(c)
    assert ev3.op_speed(0x02, 50) in ops[-1]  # B; o pacote começa pela garra (A) parada
    assert ops.count(ops[-1]) == 1  # nada mudou: não reenvia
    assert c.snapshot()["drive"]["left"] == {"ports": "B", "speed": 50}
    c.key("KeyW", False)
    c.tick(0.3)
    assert ev3.op_stop(0x02) in sent_ops(c)[-1]


def test_ui_brake_and_level():
    c = connected_controller()
    c.hold("brake", True)
    c.tick(0.1)
    assert sent_ops(c)[-1] == ev3.op_stop(ev3.motors_mask("ABC"), brake=True)  # só as portas em uso
    c.set_level(3)
    c.tick(0.2)
    assert c.snapshot()["level"] == 3


def test_connection_loss_schedules_reconnect():
    c = connected_controller()

    def broken(_):
        raise OSError("link perdido")

    c.robot.serial.write = broken
    c.key("KeyW", True)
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


def test_claw_holds_with_brake_when_released():
    c = connected_controller()
    c.key("KeyE", True)   # mecanismo 1 (garra na porta A) para frente
    c.tick(0.1)
    assert sent_ops(c)[-1].startswith(ev3.op_speed(0x01, 50))
    c.key("KeyE", False)
    c.tick(0.2)
    assert sent_ops(c)[-1].startswith(ev3.op_stop(0x01, brake=True))  # garra continua segurando


def test_set_motors_applies_saves_and_reloads(isolated_settings):
    c = connected_controller()
    motors = c.set_motors({"A": {"role": "left"}, "D": {"role": "right", "invert": True}})
    c.tick(0.1)
    assert c.snapshot()["setup"]["motors"]["D"]["role"] == "right"
    c.key("KeyW", True)
    c.tick(0.2)
    assert sent_ops(c)[-1] == ev3.op_speed(0x01, 50) + ev3.op_speed(0x08, -50)  # B e C fora de uso
    saved = json.loads(isolated_settings.read_text(encoding="utf-8"))
    assert saved["motors"] == motors
    assert load_config()["motors"]["D"]["invert"] is True  # vale na próxima vez que abrir o app


def test_test_motor_spins_then_stops():
    c = connected_controller()
    c.test_motor("D")
    c.tick(1.0)
    assert sent_ops(c)[-1] == ev3.op_speed(0x08, 30)
    assert c.snapshot()["setup"]["testing"] == "D"
    c.tick(1.3)
    assert c.test is not None  # ainda girando
    c.tick(1.7)
    assert sent_ops(c)[-1] == ev3.op_stop(0x08) and c.test is None
