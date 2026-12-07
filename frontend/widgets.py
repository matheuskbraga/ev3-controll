"""Desenhos ao vivo feitos em tk.Canvas: barra com sinal, joystick e analógico pequeno.

Cada widget só redesenha quando o valor muda (a tela é atualizada ~20 vezes por segundo).
"""

import tkinter as tk

from . import theme


class _CanvasWidget(tk.Canvas):
    def __init__(self, master, width, height, bg_pair=theme.CARD):
        super().__init__(master, width=width, height=height, highlightthickness=0, bg=theme.pick(bg_pair))
        self.bg_pair = bg_pair
        self._last = None

    def _changed(self, key) -> bool:
        key = (key, theme.pick(self.bg_pair))  # trocar o tema também redesenha
        if key == self._last:
            return False
        self._last = key
        self.configure(bg=theme.pick(self.bg_pair))
        self.delete("all")
        return True


class SignedBar(_CanvasWidget):
    """Barra de velocidade -100..100 com zero no meio (vertical ou horizontal)."""

    def __init__(self, master, length=220, thickness=22, vertical=True, **kw):
        w, h = (thickness, length) if vertical else (length, thickness)
        super().__init__(master, w, h, **kw)
        self.vertical, self.length, self.thickness = vertical, length, thickness

    def set(self, value: int, enabled: bool = True) -> None:
        if not self._changed((value, enabled)):
            return
        t, n = self.thickness, self.length
        track = theme.pick(theme.TRACK)
        fill = theme.pick(theme.ACCENT if value >= 0 else theme.WARN)
        half = n / 2
        size = abs(value) / 100 * half
        if self.vertical:
            self.create_rectangle(0, 0, t, n, fill=track, outline="")
            if enabled and size:
                top, bottom = (half - size, half) if value > 0 else (half, half + size)
                self.create_rectangle(0, top, t, bottom, fill=fill, outline="")
            self.create_line(0, half, t, half, fill=theme.pick(theme.TEXT))
        else:
            self.create_rectangle(0, 0, n, t, fill=track, outline="")
            if enabled and size:
                left, right = (half, half + size) if value > 0 else (half - size, half)
                self.create_rectangle(left, 0, right, t, fill=fill, outline="")
            self.create_line(half, 0, half, t, fill=theme.pick(theme.TEXT))


class Joystick(_CanvasWidget):
    """Posição do comando (x, y de -1 a 1), como no esboço: quadro, cruz, anel e ponto."""

    def __init__(self, master, size=220, **kw):
        super().__init__(master, size, size, **kw)
        self.size = size

    def set(self, x: float, y: float, active: bool = True) -> None:
        if not self._changed((round(x, 2), round(y, 2), active)):
            return
        s, m = self.size, self.size / 2
        grid = theme.pick(theme.GRID)
        self.create_rectangle(1, 1, s - 1, s - 1, outline=grid)
        self.create_line(m, 2, m, s - 2, fill=grid)
        self.create_line(2, m, s - 2, m, fill=grid)
        self.create_oval(m * 0.6, m * 0.6, s - m * 0.6, s - m * 0.6, outline=grid, dash=(3, 3))
        px, py = m + x * (m - 12), m - y * (m - 12)
        color = theme.pick(theme.ACCENT if active else theme.GRID)
        self.create_oval(px - 10, py - 10, px + 10, py + 10, fill=color, outline="")


class MiniStick(_CanvasWidget):
    """Analógico pequeno para a lista de controles conectados."""

    def __init__(self, master, size=64, **kw):
        super().__init__(master, size, size, **kw)
        self.size = size

    def set(self, x: float, y: float) -> None:
        if not self._changed((round(x, 2), round(y, 2))):
            return
        s, m = self.size, self.size / 2
        self.create_oval(2, 2, s - 2, s - 2, outline=theme.pick(theme.GRID), width=2)
        moving = abs(x) > 0.01 or abs(y) > 0.01
        px, py = m + x * (m - 9), m - y * (m - 9)
        color = theme.pick(theme.ACCENT if moving else theme.GRID)
        self.create_oval(px - 7, py - 7, px + 7, py + 7, fill=color, outline="")
