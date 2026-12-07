"""Cores, fontes e pequenos utilitários visuais (tema do esboço 1: CustomTkinter "blue").

Cores em pares (claro, escuro): o CustomTkinter escolhe conforme o tema ativo.
Para o tk.Canvas, que não entende pares, use pick().
"""

import customtkinter as ctk

FONT = "Segoe UI"
MONO = "Consolas"

CARD = ("#fafafa", "#2b2b2b")          # fundo dos cartões
SIDEBAR = ("#dcdcdc", "#212121")
TRACK = ("#cfcfcf", "#3d3d3d")         # trilho das barras
GRID = ("#b8b8b8", "#4a4a4a")          # linhas do joystick
MUTED = ("gray40", "gray60")           # textos secundários
ACCENT = ("#1f6aa5", "#1f6aa5")        # azul do tema
ACCENT_HOVER = ("#144870", "#144870")
OK = ("#1e7d4f", "#2fa572")            # conectado / ativo
WARN = ("#b7791f", "#e0a030")
DANGER = ("#c0392b", "#c0392b")
DANGER_HOVER = ("#a93226", "#a93226")
NEUTRAL_BTN = ("#c9c9c9", "#3a3a3a")
NEUTRAL_HOVER = ("#b5b5b5", "#4a4a4a")
TEXT = ("#1a1a1a", "#ececec")


def font(size: int, weight: str = "normal", family: str = FONT) -> ctk.CTkFont:
    return ctk.CTkFont(family=family, size=size, weight=weight)


def pick(pair: tuple[str, str]) -> str:
    """Escolhe a cor do par conforme o tema ativo (para tk.Canvas)."""
    return pair[1] if ctk.get_appearance_mode() == "Dark" else pair[0]


def card(parent, **kwargs) -> ctk.CTkFrame:
    return ctk.CTkFrame(parent, fg_color=CARD, corner_radius=12, **kwargs)


def section_title(parent, text: str) -> ctk.CTkLabel:
    """Rótulo pequeno em caixa alta no topo de um cartão ("TRAÇÃO", "MOTORES"...)."""
    return ctk.CTkLabel(parent, text=text.upper(), font=font(12, "bold"), text_color=MUTED)


def signed(value: int) -> str:
    return f"+{value}" if value > 0 else str(value)
