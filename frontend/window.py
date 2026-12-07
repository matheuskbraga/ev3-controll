"""Janela principal (esboço 1): barra lateral com as 3 telas, estado da conexão e tema."""

import sys
from pathlib import Path

import customtkinter as ctk

from backend.config import RESOURCES

from . import theme
from .screens.connection import ConnectionScreen
from .screens.monitor import MonitorScreen
from .screens.settings import SettingsScreen

REFRESH_MS = 50
SCREENS = [("connection", "Conexão", ConnectionScreen),
           ("monitor", "Monitoramento", MonitorScreen),
           ("settings", "Configuração", SettingsScreen)]


def work_area() -> tuple[int, int]:
    """Área livre da tela em pixels reais (sem a barra de tarefas)."""
    if sys.platform == "win32":
        import ctypes

        class Rect(ctypes.Structure):
            _fields_ = [("left", ctypes.c_long), ("top", ctypes.c_long), ("right", ctypes.c_long), ("bottom", ctypes.c_long)]

        rect = Rect()
        if ctypes.windll.user32.SystemParametersInfoW(0x30, 0, ctypes.byref(rect), 0):  # SPI_GETWORKAREA
            return rect.right - rect.left, rect.bottom - rect.top
    return 1280, 800


class App(ctk.CTk):
    def __init__(self, controller):
        ctk.set_appearance_mode("dark")
        ctk.set_default_color_theme("blue")
        super().__init__()
        self.controller = controller
        self.log_id = 0
        self._last_status = None
        self.title("EV3 Controller")
        icon = Path(RESOURCES) / "assets" / "icon.ico"
        if icon.exists() and sys.platform == "win32":
            self.iconbitmap(str(icon))
        self._fit_to_screen()

        self.grid_columnconfigure(1, weight=1)
        self.grid_rowconfigure(0, weight=1)
        self._build_sidebar()

        self.content = ctk.CTkFrame(self, fg_color="transparent")
        self.content.grid(row=0, column=1, sticky="nsew", padx=20, pady=16)
        self.content.grid_columnconfigure(0, weight=1)
        self.content.grid_rowconfigure(0, weight=1)
        self.screens = {key: cls(self.content, controller) for key, _, cls in SCREENS}
        self.current = None
        self.show("connection")

        # Teclado: as teclas valem com a janela em foco; ao perder o foco, solta tudo.
        self.bind_all("<KeyPress>", lambda e: controller.key(e.keysym, True), add="+")
        self.bind_all("<KeyRelease>", lambda e: controller.key(e.keysym, False), add="+")
        self.bind("<FocusOut>", lambda e: controller.release_keys() if self.focus_get() is None else None)
        self.after(REFRESH_MS, self._refresh)

    def _fit_to_screen(self) -> None:
        """1280x800 quando cabe; senão, o maior tamanho que cabe (ex.: notebook com escala de 150%).

        geometry() usa pontos lógicos (o CustomTkinter multiplica pela escala do Windows).
        """
        scale = ctk.ScalingTracker.get_window_scaling(self)
        avail_w, avail_h = work_area()
        avail_w, avail_h = avail_w / scale, avail_h / scale
        w, h = int(min(1280, avail_w * 0.96)), int(min(800, avail_h - 50))  # 50: barra de título
        self.geometry(f"{w}x{h}+{int((avail_w - w) / 2)}+{int(max(0, (avail_h - h - 40) / 2))}")
        self.minsize(min(1000, w), min(600, h))

    def _build_sidebar(self) -> None:
        side = ctk.CTkFrame(self, width=220, corner_radius=0, fg_color=theme.SIDEBAR)
        side.grid(row=0, column=0, sticky="nsw")
        side.grid_propagate(False)
        ctk.CTkLabel(side, text="EV3 Controller", font=theme.font(22, "bold")).pack(padx=20, pady=(24, 0), anchor="w")
        ctk.CTkLabel(side, text="Painel de controle", font=theme.font(13), text_color=theme.MUTED).pack(padx=20, anchor="w")
        self.nav = {}
        for i, (key, text, _) in enumerate(SCREENS):
            button = ctk.CTkButton(side, text=text, height=40, anchor="w", font=theme.font(14),
                                   command=lambda k=key: self.show(k))
            button.pack(fill="x", padx=14, pady=(22 if i == 0 else 4, 0))
            self.nav[key] = button

        status = ctk.CTkFrame(side, corner_radius=10, fg_color=theme.CARD)
        status.pack(side="bottom", fill="x", padx=14, pady=16)
        self.status_text = ctk.CTkLabel(status, text="", font=theme.font(14, "bold"))
        self.status_text.pack(anchor="w", padx=12, pady=(10, 0))
        self.status_port = ctk.CTkLabel(status, text="", font=theme.font(12), text_color=theme.MUTED)
        self.status_port.pack(anchor="w", padx=12)
        self.status_battery = ctk.CTkLabel(status, text="", font=theme.font(12), text_color=theme.MUTED)
        self.status_battery.pack(anchor="w", padx=12, pady=(6, 0))
        self.battery_bar = ctk.CTkProgressBar(status, progress_color=theme.OK)
        self.battery_bar.set(0)
        self.battery_bar.pack(fill="x", padx=12, pady=(0, 12))

        self.appearance = ctk.CTkOptionMenu(side, values=["Tema escuro", "Tema claro"], height=32,
                                            command=lambda v: ctk.set_appearance_mode("dark" if v == "Tema escuro" else "light"))
        self.appearance.pack(side="bottom", fill="x", padx=14)
        ctk.CTkLabel(side, text=f"versão {self._version()}", font=theme.font(11), text_color=theme.MUTED).pack(side="bottom", pady=(0, 8))

    @staticmethod
    def _version() -> str:
        from backend import __version__
        return __version__

    def show(self, key: str) -> None:
        if self.current:
            self.screens[self.current].grid_forget()
        self.screens[key].grid(row=0, column=0, sticky="nsew")
        self.current = key
        for k, button in self.nav.items():
            selected = k == key
            button.configure(fg_color=theme.ACCENT if selected else "transparent",
                             text_color="white" if selected else theme.TEXT,
                             hover_color=theme.ACCENT_HOVER if selected else theme.NEUTRAL_HOVER,
                             font=theme.font(14, "bold" if selected else "normal"))

    def _refresh(self) -> None:
        try:
            snap = self.controller.snapshot(self.log_id)
            if snap["log"]:
                self.log_id = snap["log"][-1]["id"]
            self._update_sidebar(snap["connection"])
            self.screens["connection"].update_state(snap)  # sempre: guarda o console e o resultado da busca
            if self.current != "connection":
                self.screens[self.current].update_state(snap)
        finally:
            self.after(REFRESH_MS, self._refresh)

    def _update_sidebar(self, c: dict) -> None:
        key = (c["status"], c["port"], c["name"], c["battery"])
        if key == self._last_status:
            return
        self._last_status = key
        texts = {"connected": ("●  Conectado", theme.OK), "connecting": ("●  Conectando…", theme.WARN),
                 "error": ("●  Sem resposta", theme.DANGER), "disconnected": ("●  Desconectado", theme.MUTED)}
        text, color = texts.get(c["status"], texts["disconnected"])
        self.status_text.configure(text=text, text_color=color)
        self.status_port.configure(text=f"{c['name']} · {c['port']}" if c["name"] else (c["port"] or "nenhuma porta"))
        if c["battery"] is not None:
            self.status_battery.configure(text=f"Bateria {c['battery']:.1f} V".replace(".", ","))
            self.battery_bar.set(max(0.0, min(1.0, (c["battery"] - 6.0) / 2.4)))
        else:
            self.status_battery.configure(text="Bateria —")
            self.battery_bar.set(0)
