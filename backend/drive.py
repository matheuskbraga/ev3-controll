"""Converte o comando (acelerador + direção) na velocidade de cada motor.

Cada porta do EV3 (A–D) tem uma função:
    left       tração do lado esquerdo
    right      tração do lado direito
    mechanism  garra, braço etc., movido por "Mecanismo 1" ou "Mecanismo 2"
    none       sem uso (o app nunca mexe nela)
Um lado pode ter mais de um motor (ex.: robô de 4 rodas).
"""

from .inputs import Command

PORTS = ("A", "B", "C", "D")
ROLES = ("left", "right", "mechanism", "none")
MECH_SLOTS = (1, 2)
MOTOR_DEFAULTS = {"role": "none", "name": "", "invert": False, "speed": 50, "brake": False, "slot": 1}


def normalize_motors(motors: dict) -> dict:
    """Completa e valida a configuração das 4 portas. Lança ValueError se algo for inválido."""
    if not isinstance(motors, dict):
        raise ValueError("Configuração de motores inválida")
    result = {}
    for port in PORTS:
        raw = motors.get(port) or {}
        if not isinstance(raw, dict):
            raise ValueError(f"Configuração inválida para a porta {port}")
        m = {**MOTOR_DEFAULTS, **{k: raw[k] for k in MOTOR_DEFAULTS if k in raw}}
        if m["role"] not in ROLES:
            raise ValueError(f"Função desconhecida na porta {port}: {m['role']!r}")
        try:
            m["speed"] = max(1, min(100, int(m["speed"])))
            m["slot"] = int(m["slot"])
        except (TypeError, ValueError):
            raise ValueError(f"Velocidade ou mecanismo inválido na porta {port}") from None
        if m["slot"] not in MECH_SLOTS:
            raise ValueError(f"Mecanismo inválido na porta {port}: use 1 ou 2")
        m["name"] = str(m["name"]).strip()[:24]
        m["invert"], m["brake"] = bool(m["invert"]), bool(m["brake"])
        result[port] = m
    return result


def motor_warnings(motors: dict) -> list[str]:
    """Avisos (não impedem salvar) sobre configurações que deixam o robô sem andar."""
    roles = [m["role"] for m in motors.values()]
    warnings = []
    if "left" not in roles or "right" not in roles:
        warnings.append("Para dirigir, escolha ao menos um motor de tração esquerda e um de tração direita.")
    return warnings


class Drive:
    """Direção de tanque (dois lados) + até dois mecanismos."""

    def __init__(self, motors: dict, drive: dict, level: int | None = None):
        self.motors = normalize_motors(motors)
        self.levels: list[int] = drive["speed_levels"]
        start = drive["start_level"] if level is None else level
        self.level = max(0, min(len(self.levels) - 1, start))
        self.turn = drive["turn_sensitivity"]

    @property
    def max_speed(self) -> int:
        return self.levels[self.level]

    def set_level(self, index: int) -> bool:
        """Muda o nível de velocidade. Devolve True se mudou."""
        index = max(0, min(len(self.levels) - 1, int(index)))
        changed, self.level = index != self.level, index
        return changed

    def change_level(self, step: int) -> bool:
        return self.set_level(self.level + step)

    def ports(self, role: str, slot: int | None = None) -> list[str]:
        return [p for p, m in self.motors.items()
                if m["role"] == role and (slot is None or m["slot"] == slot)]

    @property
    def used_ports(self) -> list[str]:
        return [p for p, m in self.motors.items() if m["role"] != "none"]

    @property
    def brake_ports(self) -> set[str]:
        """Portas que devem ficar travadas ao parar (ex.: garra segurando um objeto)."""
        return {p for p in self.used_ports if self.motors[p]["brake"]}

    def compute(self, cmd: Command) -> tuple[dict[str, int], dict]:
        """Devolve (velocidade por porta, resumo para a tela).

        Velocidade por porta já com o sentido invertido quando configurado.
        O resumo mostra a intenção (sem a inversão): lados e mecanismos.
        """
        brake = "brake" in cmd.held
        steering = cmd.steering * self.turn
        left, right = cmd.throttle + steering, cmd.throttle - steering
        scale = max(1.0, abs(left), abs(right))  # mantém os dois lados proporcionais
        sides = {"left": 0, "right": 0} if brake else {
            "left": round(left / scale * self.max_speed),
            "right": round(right / scale * self.max_speed),
        }

        speeds, mechanisms = {}, []
        for slot in MECH_SLOTS:
            direction = 0 if brake else (f"mech{slot}_forward" in cmd.held) - (f"mech{slot}_backward" in cmd.held)
            for port in self.ports("mechanism", slot):
                m = self.motors[port]
                value = direction * m["speed"]
                speeds[port] = value
                mechanisms.append({"port": port, "slot": slot, "name": m["name"] or f"Mecanismo {slot}",
                                   "speed": value})
        for side in ("left", "right"):
            for port in self.ports(side):
                speeds[port] = sides[side]

        for port in speeds:
            if self.motors[port]["invert"]:
                speeds[port] = -speeds[port]
        speeds = dict(sorted(speeds.items()))

        summary = {
            side: {"ports": "".join(self.ports(side)), "speed": sides[side]} for side in ("left", "right")
        } | {"mechanisms": mechanisms}
        return speeds, summary


def describe(speeds: dict[str, int]) -> str:
    """Texto curto para o console: 'B +60 · C +40 · A 0'."""
    return " · ".join(f"{port} {speed:+d}" if speed else f"{port} 0" for port, speed in speeds.items())
