"""Transforma o estado dos componentes (analógicos, botões, teclas...) na velocidade de cada motor.

A configuração ("controls") tem três partes:

    drive     tração de tanque: um comando (analógico, direcional ou teclas) move os motores
              do lado esquerdo e do direito. Padrão: analógico esquerdo nos motores B e C.
    bindings  mapeamentos livres: componente -> ação. A ação "motor" gira uma porta
              (proporcional para eixos e gatilhos; velocidade fixa para botões e teclas).
              As outras ações: buzina, freio, mais/menos velocidade.
    ports     por porta: inverter sentido e segurar ao parar (freio).
"""

import copy

from .inputs import AXES, COMPONENTS

PORTS = ("A", "B", "C", "D")
ACTIONS = {
    "motor": "Girar motor",
    "brake": "Freio (enquanto segura)",
    "horn": "Buzina",
    "speed_up": "Mais velocidade",
    "speed_down": "Menos velocidade",
}
DRIVE_SOURCES = {
    "left": "Analógico esquerdo",
    "right": "Analógico direito",
    "dpad": "Direcional (D-pad)",
    "wasd": "Teclado W A S D",
    "arrows": "Teclado (setas)",
}
DRIVE_MODES = {"arcade": "Arcade (um comando)", "tank": "Tanque (dois analógicos)"}

DEFAULT_CONTROLS = {
    "drive": {"enabled": True, "mode": "arcade", "source": "left", "left": ["B"], "right": ["C"], "turn": 0.6},
    "bindings": [],
    "ports": {port: {"invert": False, "brake": False} for port in PORTS},
}


def default_controls() -> dict:
    return copy.deepcopy(DEFAULT_CONTROLS)


def _ports(value, where: str) -> list[str]:
    ports = [str(p).upper() for p in (value or [])]
    bad = [p for p in ports if p not in PORTS]
    if bad:
        raise ValueError(f"Porta inválida em {where}: {', '.join(bad)}")
    return sorted(set(ports))


def normalize_controls(controls: dict) -> dict:
    """Completa e valida a configuração. Lança ValueError com uma mensagem clara."""
    if not isinstance(controls, dict):
        raise ValueError("Configuração de controles inválida")
    base = default_controls()

    drive = {**base["drive"], **(controls.get("drive") or {})}
    if drive["mode"] not in DRIVE_MODES:
        raise ValueError(f"Modo de tração desconhecido: {drive['mode']!r}")
    if drive["source"] not in DRIVE_SOURCES:
        raise ValueError(f"Comando de tração desconhecido: {drive['source']!r}")
    drive["left"], drive["right"] = _ports(drive["left"], "tração esquerda"), _ports(drive["right"], "tração direita")
    if set(drive["left"]) & set(drive["right"]):
        raise ValueError("Uma porta não pode ser da tração esquerda e da direita ao mesmo tempo")
    drive["enabled"] = bool(drive["enabled"])
    drive["turn"] = max(0.1, min(1.0, float(drive["turn"])))

    bindings = []
    for i, raw in enumerate(controls.get("bindings") or [], 1):
        b = {"input": "", "action": "motor", "port": "A", "speed": 50, "invert": False, **raw}
        component = str(b["input"])
        if not (component in COMPONENTS or (component.startswith("key:") and len(component) > 4)):
            raise ValueError(f"Mapeamento {i}: escolha um componente do controle ou uma tecla")
        if b["action"] not in ACTIONS:
            raise ValueError(f"Mapeamento {i}: ação desconhecida {b['action']!r}")
        port = str(b["port"]).upper()
        if b["action"] == "motor" and port not in PORTS:
            raise ValueError(f"Mapeamento {i}: porta inválida {b['port']!r}")
        bindings.append({"input": component, "action": b["action"], "port": port,
                         "speed": max(1, min(100, int(b["speed"]))), "invert": bool(b["invert"])})

    ports = {}
    for port in PORTS:
        raw = (controls.get("ports") or {}).get(port) or {}
        ports[port] = {"invert": bool(raw.get("invert", False)), "brake": bool(raw.get("brake", False))}
    return {"drive": drive, "bindings": bindings, "ports": ports}


def drive_input(state: dict, drive: dict) -> tuple[float, float, float, float]:
    """(x, y, esquerda, direita) do comando de tração, tudo de -1 a 1."""
    s = state.get
    source = drive["source"]
    if drive["mode"] == "tank":
        left, right = s("left_y", 0.0), s("right_y", 0.0)
        return 0.0, (left + right) / 2, left, right
    if source in ("left", "right"):
        x, y = s(f"{source}_x", 0.0), s(f"{source}_y", 0.0)
    elif source == "dpad":
        x, y = s("right", 0.0) - s("left", 0.0), s("up", 0.0) - s("down", 0.0)
    elif source == "wasd":
        x, y = s("key:d", 0.0) - s("key:a", 0.0), s("key:w", 0.0) - s("key:s", 0.0)
    else:  # setas
        x, y = s("key:right", 0.0) - s("key:left", 0.0), s("key:up", 0.0) - s("key:down", 0.0)
    steering = x * drive["turn"]
    left, right = y + steering, y - steering
    scale = max(1.0, abs(left), abs(right))  # mantém os dois lados proporcionais
    return x, y, left / scale, right / scale


class Mapper:
    def __init__(self, controls: dict, levels: list[int], level: int = 0):
        self.controls = normalize_controls(controls)
        self.levels = levels
        self.level = max(0, min(len(levels) - 1, level))

    # --- nível de velocidade da tração ---------------------------------------------
    @property
    def max_speed(self) -> int:
        return self.levels[self.level]

    def set_level(self, index: int) -> bool:
        index = max(0, min(len(self.levels) - 1, int(index)))
        changed, self.level = index != self.level, index
        return changed

    def change_level(self, step: int) -> bool:
        return self.set_level(self.level + step)

    # --- portas ------------------------------------------------------------------
    @property
    def used_ports(self) -> list[str]:
        c = self.controls
        used = {b["port"] for b in c["bindings"] if b["action"] == "motor"}
        if c["drive"]["enabled"]:
            used |= set(c["drive"]["left"]) | set(c["drive"]["right"])
        return sorted(used)

    @property
    def brake_ports(self) -> set[str]:
        """Portas que ficam travadas ao parar (ex.: garra segurando um objeto)."""
        return {p for p in self.used_ports if self.controls["ports"][p]["brake"]}

    # --- cálculo -------------------------------------------------------------------
    def compute(self, state: dict) -> tuple[dict[str, int], set[str], dict]:
        """Devolve (velocidade por porta, ações seguradas, resumo para a tela)."""
        c = self.controls
        held = {b["action"] for b in c["bindings"]
                if b["action"] != "motor" and abs(state.get(b["input"], 0.0)) >= 0.5}
        totals = {port: 0.0 for port in self.used_ports}

        x = y = left = right = 0.0
        if c["drive"]["enabled"]:
            x, y, left, right = drive_input(state, c["drive"])
            for port in c["drive"]["left"]:
                totals[port] += left * self.max_speed
            for port in c["drive"]["right"]:
                totals[port] += right * self.max_speed

        for b in c["bindings"]:
            if b["action"] == "motor":
                value = state.get(b["input"], 0.0)
                totals[b["port"]] += value * b["speed"] * (-1 if b["invert"] else 1)

        speeds = {}
        for port, total in totals.items():
            speed = 0 if "brake" in held else max(-100, min(100, round(total)))
            speeds[port] = -speed if c["ports"][port]["invert"] else speed

        summary = {"x": x, "y": y, "left": round(left * self.max_speed), "right": round(right * self.max_speed),
                   "left_ports": "".join(c["drive"]["left"]), "right_ports": "".join(c["drive"]["right"])}
        return speeds, held, summary


def describe(speeds: dict[str, int]) -> str:
    """Texto curto para o console: 'B +60 · C +40'."""
    return " · ".join(f"{port} {speed:+d}" if speed else f"{port} 0" for port, speed in speeds.items())


def is_axis(component: str) -> bool:
    return component in AXES
