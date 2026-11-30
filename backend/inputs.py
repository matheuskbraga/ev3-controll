"""Entradas: teclado (enviado pela interface) e controles (lidos pelo pygame).

Tudo vira um ``Command``: acelerador, direção e o conjunto de ações pressionadas.
"""

import os
import threading
import time
from dataclasses import dataclass, field

MOVES = ("forward", "backward", "left", "right")
# Valem enquanto pressionadas. mech1/mech2 = os dois mecanismos (garra, braço...).
HOLD_ACTIONS = ("brake", "mech1_forward", "mech1_backward", "mech2_forward", "mech2_backward")
PRESS_ACTIONS = ("horn", "speed_up", "speed_down")        # valem no momento do toque
ACTIONS = HOLD_ACTIONS + PRESS_ACTIONS


@dataclass
class Command:
    throttle: float = 0.0                   # -1 (ré) .. 1 (frente)
    steering: float = 0.0                   # -1 (esquerda) .. 1 (direita)
    held: set = field(default_factory=set)  # ações pressionadas agora
    source: str = ""                        # quem está dirigindo


def deadzone(value: float, size: float) -> float:
    """Ignora pequenas folgas do analógico e reescala o resto para -1..1."""
    if abs(value) < size:
        return 0.0
    return (abs(value) - size) / (1 - size) * (1 if value > 0 else -1)


def merge(commands: list[Command]) -> Command:
    """Junta várias entradas: em cada eixo vence o maior valor; ações são somadas."""
    result = Command()
    for cmd in commands:
        if abs(cmd.throttle) > abs(result.throttle):
            result.throttle = cmd.throttle
        if abs(cmd.steering) > abs(result.steering):
            result.steering = cmd.steering
        if (cmd.throttle or cmd.steering or cmd.held) and not result.source:
            result.source = cmd.source
        result.held |= cmd.held
    return result


# --- Teclado ------------------------------------------------------------------
class Keyboard:
    """Teclas pressionadas na janela do app, pelo código físico (KeyboardEvent.code)."""

    def __init__(self, bindings: dict[str, list[str]]):
        self.bindings = {code: name for name, codes in bindings.items() for code in codes}
        self.down: set[str] = set()
        self.lock = threading.Lock()

    def set_key(self, code: str, pressed: bool) -> bool:
        """Registra a tecla. Devolve True se ela tem alguma função."""
        if code not in self.bindings:
            return False
        with self.lock:
            (self.down.add if pressed else self.down.discard)(code)
        return True

    def release_all(self) -> None:
        with self.lock:
            self.down.clear()

    def read(self) -> Command:
        with self.lock:
            names = {self.bindings[code] for code in self.down}
        return Command(
            throttle=("forward" in names) - ("backward" in names),
            steering=("right" in names) - ("left" in names),
            held={n for n in names if n in ACTIONS},
            source="Teclado",
        )


# --- Controles -----------------------------------------------------------------
def pick_profile(device_name: str, profiles: list[dict]) -> dict:
    """Escolhe o perfil pelo nome do controle; o último perfil é o padrão."""
    name = device_name.lower()
    for profile in profiles:
        if any(word in name for word in profile["match"]):
            return profile
    return profiles[-1]


def read_pad(js, profile: dict, dead: float, armed: set) -> Command:
    """Lê um controle (objeto Joystick do pygame) conforme o perfil."""

    def axis(i):
        return js.get_axis(i) if i < js.get_numaxes() else 0.0

    def button(i):
        return i < js.get_numbuttons() and bool(js.get_button(i))

    # Analógico esquerdo: eixo 0 = direção, eixo 1 = acelerador (para cima é negativo).
    steering = deadzone(axis(0), dead)
    throttle = -deadzone(axis(1), dead)

    # Gatilhos [frente, ré]: repousam em -1. Só valem depois de vistos em repouso,
    # pois alguns drivers informam 0 até o primeiro toque (pareceria meio apertado).
    if "triggers" in profile:
        values = []
        for i in profile["triggers"]:
            key = (js.get_instance_id(), i)
            if axis(i) <= -0.9:
                armed.add(key)
            values.append(deadzone((axis(i) + 1) / 2, dead) if key in armed else 0.0)
        throttle = max(throttle, values[0] - values[1], key=abs)

    # D-pad: "hat" ou lista de botões [cima, baixo, esquerda, direita].
    dpad = profile.get("dpad", "hat")
    if dpad == "hat" and js.get_numhats():
        dx, dy = js.get_hat(0)
    elif isinstance(dpad, list):
        up, down, left, right = (button(i) for i in dpad)
        dx, dy = right - left, up - down
    else:
        dx = dy = 0
    throttle = max(throttle, float(dy), key=abs)
    steering = max(steering, float(dx), key=abs)

    held = {action for i, action in profile["buttons"].items() if button(int(i))}
    return Command(throttle, steering, held, js.get_name())


class Gamepads:
    """Lê os controles numa thread própria (funciona com a janela fora de foco)."""

    def __init__(self, profiles: list[dict], dead: float):
        self.profiles = profiles
        self.dead = dead
        self.lock = threading.Lock()
        self.latest: list[tuple[str, str, Command]] = []  # (nome, perfil, comando)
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

    def read(self) -> list[tuple[str, str, Command]]:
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
            frames = [(js.get_name(), prof["name"], read_pad(js, prof, self.dead, armed))
                      for js, prof in pads.values()]
            with self.lock:
                self.latest = frames
            time.sleep(0.01)
        pygame.quit()
