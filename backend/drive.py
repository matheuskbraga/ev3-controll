"""Converte o comando (acelerador + direção) na velocidade de cada motor."""

from .inputs import Command


class Drive:
    """Direção de tanque: um motor de cada lado, mais um motor auxiliar opcional."""

    def __init__(self, motors: dict, drive: dict):
        self.motors = motors
        self.levels: list[int] = drive["speed_levels"]
        self.level = max(0, min(len(self.levels) - 1, drive["start_level"]))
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

    def speeds(self, cmd: Command) -> dict[str, int]:
        """Ex.: {"B": 60, "C": 40, "A": 0}. Com freio, tudo zero."""
        m = self.motors
        if "brake" in cmd.held:
            return {m["left"]: 0, m["right"]: 0, m["aux"]: 0}
        steering = cmd.steering * self.turn
        left, right = cmd.throttle + steering, cmd.throttle - steering
        scale = max(1.0, abs(left), abs(right))  # mantém os dois lados proporcionais
        aux = m["aux_speed"] * (("aux_forward" in cmd.held) - ("aux_backward" in cmd.held))
        return {
            m["left"]: round(left / scale * self.max_speed) * (-1 if m["invert_left"] else 1),
            m["right"]: round(right / scale * self.max_speed) * (-1 if m["invert_right"] else 1),
            m["aux"]: aux,
        }


def describe(speeds: dict[str, int]) -> str:
    """Texto curto para o console: 'B +60 · C +40 · A 0'."""
    return " · ".join(f"{port} {speed:+d}" if speed else f"{port} 0" for port, speed in speeds.items())
