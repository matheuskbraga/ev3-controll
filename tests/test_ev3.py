"""Protocolo do EV3 e busca de portas."""

from types import SimpleNamespace

from backend import ev3


def test_const_encoding():
    assert ev3.const(5) == b"\x05"
    assert ev3.const(-1) == b"\x3f"            # LC0: 6 bits com sinal
    assert ev3.const(50) == b"\x81\x32"        # LC1
    assert ev3.const(1000) == b"\x82\xe8\x03"  # LC2


def test_packet_matches_lego_documentation():
    # "EV3 Communication Developer Kit": tom de 1000 Hz por 1 s, volume 2 (sem resposta).
    frame = ev3.packet(ev3.op_tone(1000, 1000, 2), counter=0)
    assert frame.hex(" ") == "0e 00 00 00 80 00 00 94 01 02 82 e8 03 82 e8 03"


def test_motor_commands():
    assert ev3.motors_mask("BC") == 0x06
    assert ev3.op_speed(0x02, 50) == bytes([0xA5, 0, 0x02, 0x81, 0x32, 0xA6, 0, 0x02])
    assert ev3.op_stop(0x0F, brake=True) == bytes([0xA3, 0, 0x0F, 1])


def test_mock_connection_and_packet_hook():
    packets = []
    robot = ev3.EV3("mock", on_packet=lambda direction, data: packets.append(direction))
    robot.connect()
    assert (robot.name, round(robot.battery, 1)) == ("SIMULADO", 7.9)
    assert packets == ["tx", "rx"]
    robot.set_speeds({"B": 40, "C": 0})
    assert robot.serial.sent[-1][7:] == ev3.op_speed(0x02, 40) + ev3.op_stop(0x04)


def test_port_detection_from_windows_hardware_id(monkeypatch):
    fake = [
        SimpleNamespace(device="COM4", hwid=r"BTHENUM\{1101}_LOCALMFG&0000\7&36EC&0&000000000000_00000004"),
        SimpleNamespace(device="COM3", hwid=r"BTHENUM\{1101}_LOCALMFG&0002\7&36EC&0&001653AABBCC_C00000000"),
        SimpleNamespace(device="COM7", hwid=r"BTHENUM\{1101}_LOCALMFG&0002\7&36EC&0&A4C138000001_C00000000"),
        SimpleNamespace(device="COM1", hwid="ACPI\\PNP0501\\0"),
    ]
    monkeypatch.setattr(ev3.list_ports, "comports", lambda: fake)
    ports = {p.device: p for p in ev3.find_ev3_ports(probe=False)}
    assert ports["COM3"].is_ev3 and ports["COM3"].mac == "00:16:53:AA:BB:CC"
    assert ports["COM4"].incoming and not ports["COM4"].is_ev3
    assert not ports["COM7"].is_ev3 and ports["COM7"].mac
    assert not ports["COM1"].mac
    assert ev3.find_ev3_ports(probe=False)[0].device == "COM3"  # EV3 aparece primeiro
