"""Coração do app: um loop que lê as entradas e comanda o EV3.

Toda a comunicação com o robô acontece na thread do loop. A interface só faz
pedidos (conectar, tecla pressionada, mudar velocidade...) e lê o estado.
"""

import queue
import threading
import time
from collections import deque
from datetime import datetime

from .drive import Drive, describe
from .ev3 import EV3, find_ev3_ports, friendly_error
from .inputs import ACTIONS, HOLD_ACTIONS, Command, Gamepads, Keyboard, merge

MOCK_PORT = "mock"


class Controller:
    def __init__(self, config: dict, mock: bool = False, gamepads: bool = True):
        self.config = config
        self.mock = mock
        self.drive = Drive(config["motors"], config["drive"])
        self.keyboard = Keyboard(config["keyboard"])
        self.gamepads = Gamepads(config["gamepads"], config["drive"]["deadzone"]) if gamepads else None
        self.rate = config["drive"].get("rate_hz", 30)
        self.reconnect_every = config["drive"].get("reconnect_seconds", 3)

        self.lock = threading.Lock()        # protege o estado lido pela interface
        self.requests = queue.Queue()       # pedidos da interface para o loop
        self.robot: EV3 | None = None
        self.port: str | None = None        # porta escolhida (tenta reconectar nela)
        self.status = "disconnected"        # disconnected | connecting | connected | error
        self.message = ""
        self.next_attempt = 0.0

        self.ui_held: set[str] = set()      # ações seguradas na interface (ex.: botão Freio)
        self.ui_pressed: set[str] = set()   # toques na interface (ex.: botão Buzina)
        self.prev_held: set[str] = set()
        self.cmd = Command()
        self.speeds = self.drive.speeds(Command())
        self.last_sent = None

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

    def key(self, code: str, down: bool) -> bool:
        return self.keyboard.set_key(code, down)

    def release_keys(self) -> None:
        self.keyboard.release_all()
        with self.lock:
            self.ui_held.clear()

    def hold(self, action: str, down: bool) -> None:
        if action in HOLD_ACTIONS:
            with self.lock:
                (self.ui_held.add if down else self.ui_held.discard)(action)

    def press(self, action: str) -> None:
        if action in ACTIONS:
            with self.lock:
                self.ui_pressed.add(action)

    def set_level(self, index: int) -> None:
        self.requests.put(("level", index))

    def scan(self) -> list[dict]:
        """Procura as portas e descreve cada uma para a interface."""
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
            pads = self.gamepads.read() if self.gamepads else []
            m = self.config["motors"]
            return {
                "connection": {
                    "status": self.status,
                    "port": self.port,
                    "name": robot.name if robot else "",
                    "battery": round(robot.battery, 2) if robot else None,
                    "message": self.message,
                },
                "motors": {side: {"port": m[side], "speed": self.speeds[m[side]]}
                           for side in ("left", "right", "aux")},
                "brake": "brake" in self.cmd.held,
                "level": self.drive.level,
                "levels": self.drive.levels,
                "input": {"throttle": self.cmd.throttle, "steering": self.cmd.steering,
                          "source": self.cmd.source},
                "inputs": [{"name": "Teclado", "profile": ""}]
                          + [{"name": name, "profile": prof} for name, prof, _ in pads],
                "log": [entry for entry in self.log if entry["id"] > since],
            }

    # --- Loop ------------------------------------------------------------------------
    def tick(self, now: float) -> None:
        """Uma iteração: atende pedidos, (re)conecta, lê entradas e envia ao robô."""
        self._handle_requests()
        if self.port and not self._online() and now >= self.next_attempt:
            self._try_connect(now)

        pads = self.gamepads.read() if self.gamepads else []
        with self.lock:
            cmd = merge([self.keyboard.read()] + [c for _, _, c in pads])
            cmd.held |= self.ui_held
            pressed = (cmd.held - self.prev_held) | self.ui_pressed
            self.ui_pressed = set()
            self.prev_held = set(cmd.held)

        if "horn" in pressed:
            self._send("buzina", lambda r: r.beep(880, 200, 60))
        for action, step in (("speed_up", 1), ("speed_down", -1)):
            if action in pressed and self.drive.change_level(step):
                self._level_beep()

        speeds = self.drive.speeds(cmd)
        with self.lock:
            self.cmd, self.speeds = cmd, speeds

        brake = "brake" in cmd.held
        if self._online() and (speeds, brake) != self.last_sent:
            if brake:
                ok = self._send("freio", lambda r: r.stop(brake=True))
            else:
                ok = self._send(describe(speeds), lambda r: r.set_speeds(speeds))
            if ok:
                self.last_sent = (speeds, brake)

    def _handle_requests(self) -> None:
        while not self.requests.empty():
            kind, value = self.requests.get_nowait()
            if kind == "connect":
                self._disconnect()
                self.port, self.next_attempt = value, 0.0
            elif kind == "disconnect":
                self._disconnect()
                self._set_status("disconnected", "")
            elif kind == "level" and self.drive.set_level(value):
                self._level_beep()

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
        self._send(f"velocidade {self.drive.max_speed}%",
                   lambda r: r.beep(400 + 200 * self.drive.level, 60, 30))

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
