"""Coração do app: um loop que lê as entradas e comanda o EV3.

Toda a comunicação com o robô acontece na thread do loop. A interface só faz
pedidos (conectar, tecla pressionada, salvar configuração...) e lê o estado com snapshot().
"""

import queue
import threading
import time
from collections import deque
from datetime import datetime

from .config import save_settings
from .ev3 import EV3, find_ev3_ports, friendly_error, motors_mask
from .inputs import Gamepads, Keyboard, merge
from .mapping import PORTS, Mapper, describe, normalize_controls

MOCK_PORT = "mock"
TEST_SPEED, TEST_SECONDS = 30, 0.6   # botão "Testar" de uma porta
PRESS_ACTIONS = ("horn", "speed_up", "speed_down")


class Controller:
    def __init__(self, config: dict, mock: bool = False, gamepads: bool = True):
        self.config = config
        self.mock = mock
        drive = config["drive"]
        self.mapper = Mapper(config["controls"], drive["speed_levels"], drive["start_level"])
        self.keyboard = Keyboard()
        self.gamepads = Gamepads(config["gamepads"], drive["deadzone"]) if gamepads else None
        self.rate = drive.get("rate_hz", 30)
        self.reconnect_every = drive.get("reconnect_seconds", 3)

        self.lock = threading.Lock()        # protege o estado lido pela interface
        self.requests = queue.Queue()       # pedidos da interface para o loop
        self.robot: EV3 | None = None
        self.port: str | None = None        # porta escolhida (tenta reconectar nela)
        self.status = "disconnected"        # disconnected | connecting | connected | error
        self.message = ""
        self.next_attempt = 0.0

        self.ui_held: set[str] = set()      # ações seguradas na tela (ex.: botão Parar)
        self.ui_pressed: set[str] = set()   # toques na tela (ex.: botão Buzina)
        self.prev_held: set[str] = set()
        self.devices: list[dict] = []       # entradas ao vivo, para a tela de monitoramento
        self.state: dict = {}
        self.held: set[str] = set()
        self.speeds, _, self.summary = self.mapper.compute({})
        self.last_sent = None
        self.test: tuple[str, float] | None = None  # (porta, até quando) do botão Testar

        self.log = deque(maxlen=300)
        self.log_id = 0
        self.note = ""
        self.running = False
        self.thread = None

    # --- Ciclo de vida -----------------------------------------------------------
    def start(self) -> None:
        if self.gamepads:
            self.gamepads.start()
        self.running = True
        self.thread = threading.Thread(target=self._loop, name="controller", daemon=True)
        self.thread.start()

    def stop(self) -> None:
        self.running = False
        if self.thread:
            self.thread.join(timeout=2)
        if self.gamepads:
            self.gamepads.stop()
        self._disconnect()

    def _loop(self) -> None:
        period = 1 / self.rate
        while self.running:
            started = time.monotonic()
            self.tick(started)
            time.sleep(max(0.0, period - (time.monotonic() - started)))

    # --- Pedidos da interface (podem vir de qualquer thread) -----------------------
    def connect(self, port: str) -> None:
        self.requests.put(("connect", port))

    def disconnect(self) -> None:
        self.requests.put(("disconnect", None))

    def key(self, name: str, down: bool) -> None:
        self.keyboard.set_key(name, down)

    def release_keys(self) -> None:
        self.keyboard.release_all()
        with self.lock:
            self.ui_held.clear()

    def hold(self, action: str, down: bool) -> None:
        if action == "brake":
            with self.lock:
                (self.ui_held.add if down else self.ui_held.discard)(action)

    def press(self, action: str) -> None:
        if action in PRESS_ACTIONS:
            with self.lock:
                self.ui_pressed.add(action)

    def set_level(self, index: int) -> None:
        self.requests.put(("level", index))

    def test_motor(self, port: str) -> None:
        if port in PORTS:
            self.requests.put(("test", port))

    @property
    def controls(self) -> dict:
        with self.lock:
            return self.mapper.controls

    def set_controls(self, controls: dict, save: bool = True) -> dict:
        """Aplica (e grava) a configuração dos controles. Lança ValueError se for inválida."""
        controls = normalize_controls(controls)
        if save:
            save_settings({"controls": controls})
        with self.lock:  # troca já, para a tela mostrar o novo; o loop para os motores no próximo ciclo
            self.mapper = Mapper(controls, self.mapper.levels, self.mapper.level)
            self.config["controls"] = controls
        self.requests.put(("controls", None))
        return controls

    def scan(self) -> list[dict]:
        """Procura as portas e descreve cada uma para a interface (demora alguns segundos)."""
        connected = self.robot.port if self.robot and self.robot.connected else None
        ports = [describe_port(p) for p in find_ev3_ports(skip_probe=frozenset({connected} - {None}))]
        for p in ports:
            if p["device"] == connected:
                p.update(kind="ok", title=f"{connected} — EV3 '{self.robot.name}'",
                         detail="conectado agora", recommended=True)
        if self.mock:
            ports.insert(0, {"device": MOCK_PORT, "kind": "ok", "title": "EV3 simulado",
                             "detail": "para testar sem o robô", "selectable": True, "recommended": False})
        ports.sort(key=lambda p: not p["recommended"])
        return ports

    def snapshot(self, since: int = 0) -> dict:
        """Estado atual para a interface; ``since`` = último id de log já recebido."""
        with self.lock:
            robot = self.robot if self.robot and self.robot.connected else None
            return {
                "connection": {
                    "status": self.status,
                    "port": self.port,
                    "name": robot.name if robot else "",
                    "battery": round(robot.battery, 2) if robot else None,
                    "message": self.message,
                },
                "devices": self.devices,
                "state": self.state,
                "held": sorted(self.held),
                "speeds": dict(self.speeds),
                "drive": self.summary,
                "level": self.mapper.level,
                "levels": self.mapper.levels,
                "testing": self.test[0] if self.test else None,
                "log": [entry for entry in self.log if entry["id"] > since],
            }

    # --- Loop ------------------------------------------------------------------------
    def tick(self, now: float) -> None:
        """Uma iteração: atende pedidos, (re)conecta, lê entradas e envia ao robô."""
        self._handle_requests(now)
        if self.port and not self._online() and now >= self.next_attempt:
            self._try_connect(now)

        pads = self.gamepads.read() if self.gamepads else []
        keys = self.keyboard.read()
        state = merge([keys] + [p["state"] for p in pads])
        with self.lock:
            mapper = self.mapper
            speeds, held, summary = mapper.compute(state)
            held |= self.ui_held
            pressed = (held - self.prev_held) | self.ui_pressed
            self.ui_pressed = set()
            self.prev_held = set(held)
            if "brake" in held:
                speeds = {port: 0 for port in speeds}
            self.devices = [{"name": "Teclado", "profile": "", "state": keys}] + pads
            self.state, self.held, self.speeds, self.summary = state, held, speeds, summary

        if "horn" in pressed:
            self._send("buzina", lambda r: r.beep(880, 200, 60))
        for action, step in (("speed_up", 1), ("speed_down", -1)):
            if action in pressed and mapper.change_level(step):
                self._level_beep()

        if self.test:  # durante o teste de um motor, não manda outros comandos
            if now >= self.test[1]:
                port = self.test[0]
                self._send(f"fim do teste {port}", lambda r: r.stop(motors_mask(port)))
                with self.lock:
                    self.test, self.last_sent = None, None
            return

        brake = "brake" in held
        if self._online() and speeds and (speeds, brake) != self.last_sent:
            if brake:
                mask = motors_mask("".join(speeds))
                ok = self._send("freio", lambda r: r.stop(mask, brake=True))
            else:
                hold = mapper.brake_ports
                ok = self._send(describe(speeds), lambda r: r.set_speeds(speeds, brake=hold))
            if ok:
                self.last_sent = (speeds, brake)

    def _handle_requests(self, now: float) -> None:
        while not self.requests.empty():
            kind, value = self.requests.get_nowait()
            if kind == "connect":
                self._disconnect()
                self.port, self.next_attempt = value, 0.0
            elif kind == "disconnect":
                self._disconnect()
                self._set_status("disconnected", "")
            elif kind == "level" and self.mapper.set_level(value):
                self._level_beep()
            elif kind == "controls":
                # Nova configuração: para tudo (inclusive portas que saíram de uso) e recomeça.
                self._send("nova configuração: parar tudo", lambda r: r.stop())
                self.last_sent = None
                self._add_log("info", "configuração dos controles aplicada", "")
            elif kind == "test" and self._online():
                invert = self.mapper.controls["ports"][value]["invert"]
                speed = -TEST_SPEED if invert else TEST_SPEED
                if self._send(f"teste do motor {value}", lambda r: r.set_speeds({value: speed})):
                    with self.lock:
                        self.test = (value, now + TEST_SECONDS)

    def _online(self) -> bool:
        return self.robot is not None and self.robot.connected

    def _try_connect(self, now: float) -> None:
        # Numa nova tentativa, mantém a mensagem de erro anterior (evita repetir no console).
        retrying = self.status == "error"
        self._set_status("connecting", self.message if retrying else f"Conectando em {self.port}...")
        robot = EV3(self.port, on_packet=self._on_packet)
        self.note = "nome + bateria"
        try:
            robot.connect()
        except Exception as exc:
            self.next_attempt = now + self.reconnect_every
            self._set_status("error", f"{friendly_error(exc)}. Tentando de novo em {self.reconnect_every} s.")
            return
        with self.lock:
            self.robot = robot
        self.last_sent = None
        battery = f"{robot.battery:.1f}".replace(".", ",")
        self._add_log("info", f"conectado a '{robot.name}' · bateria {battery} V", "")
        self._set_status("connected", "")
        self._send("bipe de conexão", lambda r: r.beep(660, 100, 30))

    def _disconnect(self) -> None:
        if self._online():
            self._send("parar tudo", lambda r: r.stop())
        with self.lock:
            if self.robot:
                self.robot.disconnect()
            self.robot, self.port, self.last_sent = None, None, None

    def _send(self, note: str, action) -> bool:
        """Executa um envio ao robô; se a conexão cair, marca para reconectar."""
        if not self._online():
            return False
        self.note = note
        try:
            action(self.robot)
            return True
        except Exception as exc:
            with self.lock:
                self.robot.disconnect()
                self.robot, self.last_sent = None, None
            self.next_attempt = time.monotonic() + self.reconnect_every
            self._set_status("error", f"Conexão perdida: {friendly_error(exc)}")
            return False

    def _level_beep(self) -> None:
        level = self.mapper.level
        self._send(f"velocidade {self.mapper.max_speed}%", lambda r: r.beep(400 + 200 * level, 60, 30))

    def _set_status(self, status: str, message: str) -> None:
        with self.lock:
            repeated = message == self.message
            self.status, self.message = status, message
        if message and not repeated:  # não repete no console a mesma mensagem a cada tentativa
            self._add_log("info", message, "")

    def _on_packet(self, direction: str, data: bytes) -> None:
        self._add_log(direction, data.hex(" "), self.note if direction == "tx" else "resposta")

    def _add_log(self, direction: str, text: str, note: str) -> None:
        with self.lock:
            self.log_id += 1
            self.log.append({"id": self.log_id, "time": datetime.now().strftime("%H:%M:%S.%f")[:-3],
                             "dir": direction, "text": text, "note": note})


def describe_port(p) -> dict:
    """Converte o resultado da busca (ev3.PortInfo) em textos para a interface."""
    if p.responded:
        return {"device": p.device, "kind": "ok", "title": f"{p.device} — EV3 '{p.brick_name}'",
                "detail": f"{p.mac} · respondeu · bateria {p.battery:.1f} V",
                "selectable": True, "recommended": True}
    if p.is_ev3:
        return {"device": p.device, "kind": "ev3", "title": f"{p.device} — EV3 '{p.device_name or p.mac}'",
                "detail": f"pareado, sem resposta: {p.error}", "selectable": True, "recommended": False}
    if p.incoming:
        return {"device": p.device, "kind": "incoming", "title": p.device,
                "detail": "porta de entrada — não serve para conectar", "selectable": False, "recommended": False}
    if p.mac:
        return {"device": p.device, "kind": "other", "title": p.device,
                "detail": f"outro aparelho Bluetooth: {p.device_name or p.mac}",
                "selectable": True, "recommended": False}
    return {"device": p.device, "kind": "serial", "title": p.device, "detail": "porta serial (não é Bluetooth)",
            "selectable": True, "recommended": False}
