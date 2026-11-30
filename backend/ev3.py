"""Comunicação com a central LEGO EV3 por Bluetooth.

O firmware original do EV3 executa *direct commands*: bytecode (a "linguagem de máquina"
da VM do EV3) recebido pela porta serial Bluetooth. O computador monta os bytes e o EV3
aciona os motores na hora, sem nenhum programa rodando no robô.

Formato do pacote:  tamanho(2) | contador(2) | tipo(1) | memória(2) | opcodes...
"""

import re
import struct
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass

import serial
from serial.tools import list_ports

MOTOR_PORTS = {"A": 0x01, "B": 0x02, "C": 0x04, "D": 0x08}
ALL_MOTORS = 0x0F
LEGO_MAC_PREFIX = "001653"  # todo EV3 tem endereço Bluetooth 00:16:53:xx:xx:xx

# Tipos de pacote
WITH_REPLY, NO_REPLY, REPLY_OK = 0x00, 0x80, 0x02

# Opcodes usados
OP_UI_READ, GET_VBATT = 0x81, 0x01
OP_SOUND, TONE = 0x94, 0x01
OP_OUTPUT_STOP, OP_OUTPUT_SPEED, OP_OUTPUT_START = 0xA3, 0xA5, 0xA6
OP_COM_GET, GET_BRICKNAME = 0xD3, 0x0D


# --- Montagem dos bytes ---------------------------------------------------------
def const(value: int) -> bytes:
    """Codifica uma constante no menor formato possível (1, 2 ou 3 bytes)."""
    if -31 <= value <= 31:
        return bytes([value & 0x3F])                    # LC0: 6 bits com sinal
    if -127 <= value <= 127:
        return bytes([0x81]) + struct.pack("<b", value)  # LC1
    return bytes([0x82]) + struct.pack("<h", value)      # LC2


def global_var(offset: int) -> bytes:
    """Referência a uma variável global (onde o EV3 escreve a resposta)."""
    return bytes([0x60 | offset])


def motors_mask(letters: str) -> int:
    return sum(MOTOR_PORTS[letter] for letter in letters.upper())


def packet(ops: bytes, counter: int, reply: bool = False, global_mem: int = 0) -> bytes:
    body = struct.pack("<HBH", counter, WITH_REPLY if reply else NO_REPLY, global_mem) + ops
    return struct.pack("<H", len(body)) + body


def op_speed(mask: int, speed: int) -> bytes:
    speed = max(-100, min(100, int(speed)))
    return bytes([OP_OUTPUT_SPEED, 0, mask]) + const(speed) + bytes([OP_OUTPUT_START, 0, mask])


def op_stop(mask: int, brake: bool = False) -> bytes:
    return bytes([OP_OUTPUT_STOP, 0, mask, 1 if brake else 0])


def op_tone(frequency: int, duration_ms: int, volume: int = 50) -> bytes:
    return bytes([OP_SOUND, TONE]) + const(volume) + const(frequency) + const(duration_ms)


# Pede o nome da central (16 bytes no offset 4) e a tensão da bateria (float no offset 0).
INFO_OPS = bytes([OP_COM_GET, GET_BRICKNAME]) + const(16) + global_var(4) \
         + bytes([OP_UI_READ, GET_VBATT]) + global_var(0)
INFO_MEM = 20


# --- Conexão ------------------------------------------------------------------
class EV3:
    """Uma central EV3 numa porta serial Bluetooth (ou 'mock' para simular)."""

    def __init__(self, port: str, timeout: float = 4.0, on_packet=None):
        """``on_packet(direction, data)`` é chamado a cada pacote: "tx" enviado, "rx" recebido."""
        self.port = port
        self.timeout = timeout
        self.on_packet = on_packet or (lambda direction, data: None)
        self.serial = None
        self.counter = 0
        self.name = ""
        self.battery = 0.0

    @property
    def connected(self) -> bool:
        return self.serial is not None

    def connect(self) -> None:
        """Abre a porta e confirma que há um EV3 respondendo do outro lado."""
        if self.port.lower() == "mock":
            self.serial = FakeSerial()
        else:
            self.serial = serial.Serial(self.port, timeout=self.timeout, write_timeout=self.timeout)
        try:
            self.read_info()
        except Exception:
            self.disconnect()
            raise ConnectionError(
                f"A porta {self.port} abriu, mas nenhum EV3 respondeu. Confira se o EV3 está ligado "
                "e se esta é a porta de SAÍDA dele."
            ) from None

    def disconnect(self) -> None:
        if self.serial is not None:
            try:
                self.serial.close()
            finally:
                self.serial = None

    def send(self, ops: bytes, reply: bool = False, global_mem: int = 0) -> bytes:
        """Envia opcodes. Com reply=True espera a resposta e devolve as variáveis globais."""
        if self.serial is None:
            raise ConnectionError("EV3 desconectado")
        self.counter = (self.counter + 1) & 0xFFFF
        data = packet(ops, self.counter, reply, global_mem)
        self.on_packet("tx", data)
        self.serial.write(data)
        if not reply:
            return b""
        while True:  # ignora respostas atrasadas de pedidos anteriores
            size = self.serial.read(2)
            if len(size) < 2:
                raise TimeoutError("O EV3 não respondeu")
            body = self.serial.read(struct.unpack("<H", size)[0])
            self.on_packet("rx", size + body)
            counter, status = struct.unpack_from("<HB", body)
            if counter == self.counter:
                break
        if status != REPLY_OK:
            raise RuntimeError("O EV3 recusou o comando")
        return body[3:]

    def read_info(self) -> tuple[str, float]:
        data = self.send(INFO_OPS, reply=True, global_mem=INFO_MEM)
        self.battery = struct.unpack_from("<f", data)[0]
        self.name = data[4:20].split(b"\0")[0].decode("utf-8", "replace")
        return self.name, self.battery

    def set_speeds(self, speeds: dict[str, int], brake: bool | set[str] = False) -> None:
        """Ex.: set_speeds({"B": 50, "C": -50}). Velocidade 0 para o motor.

        ``brake``: True trava todos ao parar; um conjunto de portas trava só essas
        (ex.: a garra, para continuar segurando o objeto).
        """
        ops = b"".join(
            op_speed(MOTOR_PORTS[p], s) if s
            else op_stop(MOTOR_PORTS[p], brake if isinstance(brake, bool) else p in brake)
            for p, s in speeds.items()
        )
        if ops:
            self.send(ops)

    def stop(self, mask: int = ALL_MOTORS, brake: bool = False) -> None:
        self.send(op_stop(mask, brake))

    def beep(self, frequency: int = 880, duration_ms: int = 150, volume: int = 50) -> None:
        self.send(op_tone(frequency, duration_ms, volume))


class FakeSerial:
    """EV3 simulado: registra os pacotes e responde ao pedido de nome/bateria."""

    def __init__(self):
        self.sent: list[bytes] = []
        self.buffer = bytearray()

    def write(self, data: bytes) -> None:
        self.sent.append(data)
        counter, kind = struct.unpack_from("<HB", data, 2)
        if kind == WITH_REPLY:
            answer = struct.pack("<f", 7.9) + b"SIMULADO".ljust(16, b"\0")
            body = struct.pack("<HB", counter, REPLY_OK) + answer
            self.buffer += struct.pack("<H", len(body)) + body

    def read(self, size: int) -> bytes:
        data = bytes(self.buffer[:size])
        del self.buffer[:size]
        return data

    def close(self) -> None:
        pass


# --- Busca de centrais ----------------------------------------------------------
@dataclass
class PortInfo:
    device: str            # ex.: COM3
    mac: str = ""          # endereço Bluetooth do aparelho do outro lado
    device_name: str = ""  # nome do aparelho pareado no Windows
    is_ev3: bool = False   # endereço da LEGO
    incoming: bool = False # porta de entrada: não serve para conectar
    responded: bool = False
    brick_name: str = ""
    battery: float = 0.0
    error: str = ""


def _windows_bt_name(mac: str) -> str:
    """Nome do aparelho pareado, lido do registro do Windows (vazio se não achar)."""
    try:
        import winreg
        path = rf"SYSTEM\CurrentControlSet\Services\BTHPORT\Parameters\Devices\{mac.lower()}"
        with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, path) as key:
            raw = winreg.QueryValueEx(key, "Name")[0]
        return bytes(raw).split(b"\0")[0].decode("utf-8", "replace")
    except (ImportError, OSError):
        return ""


def friendly_error(exc: Exception) -> str:
    """Traduz os erros mais comuns do Windows ao abrir uma porta Bluetooth."""
    text = str(exc)
    if "121" in text or "semáforo" in text or "semaphore" in text.lower():
        return "EV3 não alcançável: está desligado, com Bluetooth desligado ou fora de alcance"
    if "Access is denied" in text or "Acesso negado" in text or isinstance(exc, PermissionError):
        return "porta em uso por outro programa (feche-o ou desconecte do EV3)"
    if "FileNotFoundError" in text or "could not open port" in text:
        return "não foi possível abrir a porta"
    return text


def _probe(info: PortInfo) -> PortInfo:
    robot = EV3(info.device, timeout=4.0)
    try:
        robot.connect()
        info.responded, info.brick_name, info.battery = True, robot.name, robot.battery
    except Exception as exc:  # porta ocupada, EV3 desligado, fora de alcance...
        info.error = friendly_error(exc)
    finally:
        robot.disconnect()
    return info


def find_ev3_ports(probe: bool = True, skip_probe: frozenset[str] = frozenset()) -> list[PortInfo]:
    """Lista as portas seriais e indica quais são centrais EV3.

    1. Lê o endereço Bluetooth de cada porta no ID de hardware do Windows
       (ex.: ...&001653AABBCC_C00000000). Portas de entrada têm endereço 000000000000.
    2. Se ``probe``, testa as portas EV3 (em paralelo) pedindo nome e bateria à central.
       Portas em ``skip_probe`` (ex.: a que já está conectada) não são testadas.
    """
    ports = []
    for p in sorted(list_ports.comports(), key=lambda p: p.device):
        info = PortInfo(p.device)
        match = re.search(r"&([0-9A-F]{12})_", p.hwid or "", re.IGNORECASE)
        if match:
            mac = match.group(1).upper()
            info.incoming = mac == "000000000000"
            if not info.incoming:
                info.mac = ":".join(mac[i:i + 2] for i in range(0, 12, 2))
                info.device_name = _windows_bt_name(mac)
                info.is_ev3 = mac.startswith(LEGO_MAC_PREFIX)
        ports.append(info)

    candidates = [p for p in ports if p.is_ev3 and p.device not in skip_probe]
    if probe and candidates:
        with ThreadPoolExecutor(len(candidates)) as pool:
            list(pool.map(_probe, candidates))

    # EV3 confirmados primeiro, depois os outros EV3, depois o resto.
    ports.sort(key=lambda p: (not p.responded, not p.is_ev3, p.incoming))
    return ports
