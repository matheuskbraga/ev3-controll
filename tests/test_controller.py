"""Controller com o EV3 simulado: conexão, teclado, freio, níveis e reconexão."""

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
    assert ops[-1].startswith(ev3.op_speed(0x02, 50))
    assert ops.count(ops[-1]) == 1  # nada mudou: não reenvia
    assert c.snapshot()["motors"]["left"] == {"port": "B", "speed": 50}
    c.key("KeyW", False)
    c.tick(0.3)
    assert sent_ops(c)[-1].startswith(ev3.op_stop(0x02))


def test_ui_brake_and_level():
    c = connected_controller()
    c.hold("brake", True)
    c.tick(0.1)
    assert sent_ops(c)[-1] == ev3.op_stop(0x0F, brake=True)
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
