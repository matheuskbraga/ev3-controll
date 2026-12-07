"""Entradas: controles (lidos pelo pygame) e teclado (enviado pela janela), como componentes com nome.

Componentes de controle, iguais em Xbox, PS4, SNES e genéricos:
    eixos     -1..1  left_x, left_y, right_x, right_y   (y positivo = para cima)
    gatilhos   0..1  lt, rt
    botões     0/1   a, b, x, y, lb, rb, back, start, ls, rs, up, down, left, right (direcional)
Teclas: "key:<nome>" (ex.: key:w, key:space, key:up), valor 0/1.

Cada perfil do config.json diz em que índice do pygame está cada componente.
"""

import os
import threading
import time

AXES = ("left_x", "left_y", "right_x", "right_y")
TRIGGERS = ("lt", "rt")
BUTTONS = ("a", "b", "x", "y", "lb", "rb", "back", "start", "ls", "rs", "up", "down", "left", "right")
COMPONENTS = AXES + TRIGGERS + BUTTONS

LABELS = {
    "left_x": "Analógico esq. ↔", "left_y": "Analógico esq. ↕",
    "right_x": "Analógico dir. ↔", "right_y": "Analógico dir. ↕",
    "lt": "Gatilho LT / L2", "rt": "Gatilho RT / R2",
    "a": "Botão A / ✕", "b": "Botão B / ○", "x": "Botão X / □", "y": "Botão Y / △",
    "lb": "LB / L1", "rb": "RB / R1", "back": "Back / Share / Select", "start": "Start / Options",
    "ls": "Clique analógico esq.", "rs": "Clique analógico dir.",
    "up": "Direcional ▲", "down": "Direcional ▼", "left": "Direcional ◀", "right": "Direcional ▶",
}


def label(component: str) -> str:
    """Nome amigável de um componente (inclui teclas: key:w -> Tecla W)."""
    if component.startswith("key:"):
        return f"Tecla {component[4:].upper()}"
    return LABELS.get(component, component)


def deadzone(value: float, size: float) -> float:
    """Ignora pequenas folgas do analógico e reescala o resto para -1..1."""
    if abs(value) < size:
        return 0.0
    return (abs(value) - size) / (1 - size) * (1 if value > 0 else -1)


def merge(states: list[dict]) -> dict:
    """Junta várias fontes: em cada componente vence o maior valor absoluto."""
    result: dict[str, float] = {}
    for state in states:
        for name, value in state.items():
            if abs(value) > abs(result.get(name, 0.0)):
                result[name] = value
    return result


# --- Teclado --------------------------------------------------------------------
class Keyboard:
    """Teclas pressionadas na janela do app (nome da tecla em minúsculas, ex.: 'w', 'space')."""

    def __init__(self):
        self.down: set[str] = set()
        self.lock = threading.Lock()

    def set_key(self, name: str, pressed: bool) -> None:
        with self.lock:
            (self.down.add if pressed else self.down.discard)(name.lower())

    def release_all(self) -> None:
        with self.lock:
            self.down.clear()

    def read(self) -> dict:
        with self.lock:
            return {f"key:{name}": 1.0 for name in self.down}


# --- Controles ------------------------------------------------------------------
def pick_profile(device_name: str, profiles: list[dict]) -> dict:
    """Escolhe o perfil pelo nome do controle; o último perfil é o padrão."""
    name = device_name.lower()
    for profile in profiles:
        if any(word in name for word in profile["match"]):
            return profile
    return profiles[-1]


def read_pad(js, profile: dict, dead: float, armed: set) -> dict:
    """Lê um controle (Joystick do pygame) e devolve {componente: valor}."""

    def axis(i):
        return js.get_axis(i) if i is not None and i < js.get_numaxes() else 0.0

    def button(i):
        return i is not None and i < js.get_numbuttons() and bool(js.get_button(i))

    state = {}
    for name, index in profile.get("axes", {}).items():
        value = deadzone(axis(index), dead)
        state[name] = -value if name.endswith("_y") else value  # no pygame, para cima é negativo

    # Gatilhos repousam em -1. Só valem depois de vistos em repouso, pois alguns drivers
    # informam 0 até o primeiro toque (pareceria meio apertado).
    for name, index in profile.get("triggers", {}).items():
        key = (js.get_instance_id(), index)
        if axis(index) <= -0.9:
            armed.add(key)
        state[name] = deadzone((axis(index) + 1) / 2, dead) if key in armed else 0.0

    for name, index in profile.get("buttons", {}).items():
        state[name] = 1.0 if button(index) else 0.0

    dpad = profile.get("dpad", "hat")
    if dpad == "hat" and js.get_numhats():
        dx, dy = js.get_hat(0)
        state.update(up=float(dy > 0), down=float(dy < 0), left=float(dx < 0), right=float(dx > 0))
    elif isinstance(dpad, dict):
        state.update({name: 1.0 if button(index) else 0.0 for name, index in dpad.items()})
    return state


class Gamepads:
    """Lê os controles numa thread própria (funciona com a janela fora de foco)."""

    def __init__(self, profiles: list[dict], dead: float):
        self.profiles = profiles
        self.dead = dead
        self.lock = threading.Lock()
        self.latest: list[dict] = []  # [{"name", "profile", "state"}]
        self.running = False
        self.thread = None
        self.error = ""

    def start(self) -> None:
        self.running = True
        self.thread = threading.Thread(target=self._run, name="gamepads", daemon=True)
        self.thread.start()

    def stop(self) -> None:
        self.running = False
        if self.thread:
            self.thread.join(timeout=1)

    def read(self) -> list[dict]:
        with self.lock:
            return list(self.latest)

    def _run(self) -> None:
        os.environ.setdefault("PYGAME_HIDE_SUPPORT_PROMPT", "1")
        os.environ.setdefault("SDL_JOYSTICK_ALLOW_BACKGROUND_EVENTS", "1")
        try:
            import pygame
            pygame.init()
        except Exception as exc:  # sem pygame/SDL: o app segue só com o teclado
            self.error = f"Controles indisponíveis: {exc}"
            return
        pads, armed = {}, set()
        while self.running:
            for event in pygame.event.get():
                if event.type == pygame.JOYDEVICEADDED:
                    js = pygame.joystick.Joystick(event.device_index)
                    pads[js.get_instance_id()] = (js, pick_profile(js.get_name(), self.profiles))
                elif event.type == pygame.JOYDEVICEREMOVED:
                    pads.pop(event.instance_id, None)
            frames = [{"name": js.get_name(), "profile": prof["name"],
                       "state": read_pad(js, prof, self.dead, armed)} for js, prof in pads.values()]
            with self.lock:
                self.latest = frames
            time.sleep(0.01)
        pygame.quit()
