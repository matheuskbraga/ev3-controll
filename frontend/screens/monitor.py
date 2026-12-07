"""Tela 2 · Monitoramento: o que os controles estão fazendo e o que cada motor está recebendo."""

import customtkinter as ctk

from backend.inputs import label
from backend.mapping import PORTS

from .. import theme
from ..widgets import Joystick, MiniStick, SignedBar

BUTTON_CHIPS = [("a", "A"), ("b", "B"), ("x", "X"), ("y", "Y"), ("lb", "LB"), ("rb", "RB"),
                ("back", "Back"), ("start", "Start"), ("ls", "LS"), ("rs", "RS"),
                ("up", "▲"), ("down", "▼"), ("left", "◀"), ("right", "▶")]


def port_roles(controls: dict) -> dict[str, str]:
    """Texto curto do que move cada porta, conforme a configuração."""
    roles = {port: [] for port in PORTS}
    drive = controls["drive"]
    if drive["enabled"]:
        for port in drive["left"]:
            roles[port].append("tração esquerda")
        for port in drive["right"]:
            roles[port].append("tração direita")
    for b in controls["bindings"]:
        if b["action"] == "motor":
            roles[b["port"]].append(label(b["input"]))
    return {port: ", ".join(items) if items else "sem uso" for port, items in roles.items()}


class DeviceRow(ctk.CTkFrame):
    """Um controle conectado: analógicos, gatilhos e botões acendendo ao vivo."""

    def __init__(self, master, name: str, profile: str):
        super().__init__(master, fg_color=theme.SIDEBAR, corner_radius=10)
        title = ctk.CTkFrame(self, fg_color="transparent")
        title.pack(side="left", padx=(12, 6), pady=8)
        ctk.CTkLabel(title, text=name, width=180, font=theme.font(13, "bold"), anchor="w", wraplength=180).pack(anchor="w")
        ctk.CTkLabel(title, text=f"perfil {profile}", font=theme.font(11), text_color=theme.MUTED).pack(anchor="w")

        self.sticks = []
        for text in ("L", "R"):
            box = ctk.CTkFrame(self, fg_color="transparent")
            box.pack(side="left", padx=4)
            stick = MiniStick(box, 56, bg_pair=theme.SIDEBAR)
            stick.pack()
            ctk.CTkLabel(box, text=text, font=theme.font(11), text_color=theme.MUTED).pack()
            self.sticks.append(stick)

        triggers = ctk.CTkFrame(self, fg_color="transparent")
        triggers.pack(side="left", padx=10)
        self.triggers = {}
        for name_, text in (("lt", "LT"), ("rt", "RT")):
            line = ctk.CTkFrame(triggers, fg_color="transparent")
            line.pack(anchor="w", pady=2)
            ctk.CTkLabel(line, text=text, width=24, font=theme.font(11), text_color=theme.MUTED).pack(side="left")
            bar = ctk.CTkProgressBar(line, width=80, height=10)
            bar.set(0)
            bar.pack(side="left", padx=4)
            self.triggers[name_] = bar

        chips = ctk.CTkFrame(self, fg_color="transparent")
        chips.pack(side="left", fill="x", expand=True, padx=(6, 12))
        self.chips = {}
        for i, (name_, text) in enumerate(BUTTON_CHIPS):
            chip = ctk.CTkLabel(chips, text=text, width=46, height=24, corner_radius=6, font=theme.font(11, "bold"),
                                fg_color=theme.NEUTRAL_BTN, text_color=theme.MUTED)
            chip.grid(row=i // 7, column=i % 7, padx=2, pady=2)
            self.chips[name_] = chip
        self._last = {}

    def set(self, state: dict) -> None:
        g = state.get
        self.sticks[0].set(g("left_x", 0.0), g("left_y", 0.0))
        self.sticks[1].set(g("right_x", 0.0), g("right_y", 0.0))
        for name, bar in self.triggers.items():
            value = round(g(name, 0.0), 2)
            if self._last.get(name) != value:
                self._last[name] = value
                bar.set(value)
        for name, chip in self.chips.items():
            on = g(name, 0.0) >= 0.5
            if self._last.get(name) != on:
                self._last[name] = on
                chip.configure(fg_color=theme.ACCENT if on else theme.NEUTRAL_BTN,
                               text_color="white" if on else theme.MUTED)


class MonitorScreen(ctk.CTkFrame):
    def __init__(self, master, controller):
        super().__init__(master, fg_color="transparent")
        self.controller = controller
        self._device_names = None
        self._roles = None
        self._labels = {}

        self.grid_columnconfigure(0, weight=3)
        self.grid_columnconfigure(1, weight=2)
        self.grid_rowconfigure(1, weight=1)

        head = ctk.CTkFrame(self, fg_color="transparent")
        head.grid(row=0, column=0, columnspan=2, sticky="ew", pady=(0, 12))
        ctk.CTkLabel(head, text="Monitoramento", font=theme.font(26, "bold")).pack(side="left")
        self.source = ctk.CTkLabel(head, text="", font=theme.font(13), text_color=theme.MUTED)
        self.source.pack(side="right")

        # Tração: barras dos dois lados e joystick, como no esboço
        drive = theme.card(self)
        drive.grid(row=1, column=0, sticky="nsew", padx=(0, 12))
        theme.section_title(drive, "Tração").pack(anchor="w", padx=16, pady=(14, 0))
        row = ctk.CTkFrame(drive, fg_color="transparent")
        row.pack(expand=True)
        self.sides = {}
        for side in ("left", None, "right"):
            if side is None:
                self.joystick = Joystick(row, 220)
                self.joystick.pack(side="left", padx=28)
                continue
            col = ctk.CTkFrame(row, fg_color="transparent")
            col.pack(side="left")
            title = ctk.CTkLabel(col, text="", font=theme.font(12), text_color=theme.MUTED)
            title.pack()
            bar = SignedBar(col, length=220, thickness=22)
            bar.pack(pady=6)
            value = ctk.CTkLabel(col, text="0", font=theme.font(28, "bold"))
            value.pack()
            self.sides[side] = (title, bar, value)

        right = ctk.CTkFrame(self, fg_color="transparent")
        right.grid(row=1, column=1, sticky="nsew")
        speed = theme.card(right)
        speed.pack(fill="x")
        theme.section_title(speed, "Velocidade máxima da tração").pack(anchor="w", padx=16, pady=(12, 6))
        levels = controller.mapper.levels
        self.level_values = [f"{v}%" for v in levels]
        self.levels = ctk.CTkSegmentedButton(speed, values=self.level_values, height=36, font=theme.font(14),
                                             command=lambda v: controller.set_level(self.level_values.index(v)))
        self.levels.pack(fill="x", padx=16, pady=(0, 14))

        motors = theme.card(right)
        motors.pack(fill="x", pady=12)
        theme.section_title(motors, "Motores").pack(anchor="w", padx=16, pady=(12, 4))
        self.motor_rows = {}
        for port in PORTS:
            line = ctk.CTkFrame(motors, fg_color="transparent")
            line.pack(fill="x", padx=16, pady=3)
            ctk.CTkLabel(line, text=port, width=22, font=theme.font(15, "bold")).pack(side="left")
            role = ctk.CTkLabel(line, text="", font=theme.font(12), text_color=theme.MUTED, anchor="w", width=150)
            role.pack(side="left", padx=6)
            value = ctk.CTkLabel(line, text="—", width=40, font=theme.font(13, "bold"), anchor="e")
            value.pack(side="right")
            bar = SignedBar(line, length=110, thickness=12, vertical=False)
            bar.pack(side="right", padx=8)
            self.motor_rows[port] = (role, bar, value)
        ctk.CTkFrame(motors, height=8, fg_color="transparent").pack()

        actions = ctk.CTkFrame(right, fg_color="transparent")
        actions.pack(fill="x")
        ctk.CTkButton(actions, text="Buzina", height=48, font=theme.font(15, "bold"), fg_color=theme.NEUTRAL_BTN,
                      hover_color=theme.NEUTRAL_HOVER, text_color=theme.TEXT,
                      command=lambda: controller.press("horn")).pack(side="left", expand=True, fill="x", padx=(0, 6))
        stop = ctk.CTkButton(actions, text="PARAR (segure)", height=48, font=theme.font(15, "bold"),
                             fg_color=theme.DANGER, hover_color=theme.DANGER_HOVER)
        stop.pack(side="left", expand=True, fill="x", padx=(6, 0))
        stop.bind("<ButtonPress-1>", lambda e: controller.hold("brake", True))
        stop.bind("<ButtonRelease-1>", lambda e: controller.hold("brake", False))

        # Controles conectados, com cada componente ao vivo
        self.devices_card = theme.card(self)
        self.devices_card.grid(row=2, column=0, columnspan=2, sticky="ew", pady=(12, 0))
        theme.section_title(self.devices_card, "Controles conectados").pack(anchor="w", padx=16, pady=(12, 4))
        self.devices_box = ctk.CTkFrame(self.devices_card, fg_color="transparent")
        self.devices_box.pack(fill="x", padx=12, pady=(0, 12))
        self.keys_label = ctk.CTkLabel(self.devices_card, text="", font=theme.font(12), text_color=theme.MUTED)
        self.device_rows: dict[str, DeviceRow] = {}

    def _set(self, widget, **kw) -> None:
        """configure() só quando algo muda (evita redesenhar 20 vezes por segundo)."""
        key = id(widget)
        if self._labels.get(key) != kw:
            self._labels[key] = kw
            widget.configure(**kw)

    def update_state(self, snap: dict) -> None:
        controls = self.controller.controls
        drive, speeds = snap["drive"], snap["speeds"]
        connected = snap["connection"]["status"] == "connected"

        for side, name in (("left", "Esq"), ("right", "Dir")):
            title, bar, value = self.sides[side]
            ports = drive[f"{side}_ports"] if controls["drive"]["enabled"] else ""
            self._set(title, text=f"{name} · {'+'.join(ports) or '—'}")
            bar.set(drive[side], enabled=bool(ports))
            self._set(value, text=theme.signed(drive[side]) if ports else "—")
        self.joystick.set(drive["x"], drive["y"], active=controls["drive"]["enabled"])
        self.levels.set(self.level_values[snap["level"]])

        roles = port_roles(controls)
        for port, (role, bar, value) in self.motor_rows.items():
            self._set(role, text=roles[port])
            used = port in speeds
            bar.set(speeds.get(port, 0), enabled=used)
            self._set(value, text=theme.signed(speeds[port]) if used else "—")

        devices = snap["devices"]
        pads = [d for d in devices if d["profile"]]
        names = [d["name"] for d in pads]
        if names != self._device_names:  # controle conectado/desconectado: refaz as linhas
            self._device_names = names
            for row in self.device_rows.values():
                row.destroy()
            self.device_rows = {}
            for child in self.devices_box.winfo_children():
                child.destroy()
            if not pads:
                ctk.CTkLabel(self.devices_box, font=theme.font(13), text_color=theme.MUTED, text=(
                    "Nenhum controle conectado. Ligue um controle de Xbox, PS4 ou SNES: ele aparece aqui sozinho.")
                             ).pack(anchor="w", padx=4)
            for i, pad in enumerate(pads):
                row = DeviceRow(self.devices_box, pad["name"], pad["profile"])
                row.pack(fill="x", pady=3)
                self.device_rows[f"{i}:{pad['name']}"] = row
        for i, pad in enumerate(pads):
            self.device_rows[f"{i}:{pad['name']}"].set(pad["state"])

        keys = [label(k) for k in devices[0]["state"]] if devices else []
        if keys:
            self._set(self.keys_label, text="Teclado: " + ", ".join(keys))
            if not self.keys_label.winfo_ismapped():
                self.keys_label.pack(anchor="w", padx=16, pady=(0, 10))
        elif self.keys_label.winfo_ismapped():
            self.keys_label.pack_forget()

        active = [d["name"] for d in devices if any(abs(v) > 0.05 for v in d["state"].values())]
        status = "fonte: " + ", ".join(active) if active else ("aguardando comandos" if connected else "robô desconectado")
        self._set(self.source, text=status)
