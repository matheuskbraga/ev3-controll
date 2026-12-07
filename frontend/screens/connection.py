"""Tela 1 · Conexão: procurar as centrais EV3, escolher a porta, conectar e ver o console."""

import threading

import customtkinter as ctk

from .. import theme

STATUS_TEXT = {
    "connected": ("●  Conectado", theme.OK),
    "connecting": ("●  Conectando…", theme.WARN),
    "error": ("●  Sem resposta · tentando de novo", theme.DANGER),
    "disconnected": ("●  Desconectado", theme.MUTED),
}
ARROWS = {"tx": "→", "rx": "←", "info": "•"}


class ConnectionScreen(ctk.CTkFrame):
    def __init__(self, master, controller):
        super().__init__(master, fg_color="transparent")
        self.controller = controller
        self.ports: list[dict] = []
        self.selected = ctk.StringVar(value="")
        self.scanning = False
        self._scan_result = None
        self._last_status = None

        self.grid_columnconfigure(0, weight=3)
        self.grid_columnconfigure(1, weight=2)
        self.grid_rowconfigure(1, weight=1)

        head = ctk.CTkFrame(self, fg_color="transparent")
        head.grid(row=0, column=0, columnspan=2, sticky="ew", pady=(0, 12))
        ctk.CTkLabel(head, text="Conexão", font=theme.font(26, "bold")).pack(side="left")
        ctk.CTkLabel(head, text="Central EV3 por Bluetooth", font=theme.font(13), text_color=theme.MUTED).pack(side="right")

        # Lista de portas encontradas
        ports = theme.card(self)
        ports.grid(row=1, column=0, sticky="nsew", padx=(0, 12))
        theme.section_title(ports, "Centrais encontradas").pack(anchor="w", padx=16, pady=(14, 6))
        self.port_list = ctk.CTkScrollableFrame(ports, fg_color="transparent")
        self.port_list.pack(fill="both", expand=True, padx=8)
        buttons = ctk.CTkFrame(ports, fg_color="transparent")
        buttons.pack(fill="x", padx=16, pady=14)
        self.scan_btn = ctk.CTkButton(buttons, text="Procurar de novo", height=40, fg_color=theme.NEUTRAL_BTN,
                                      hover_color=theme.NEUTRAL_HOVER, text_color=theme.TEXT, command=self.scan)
        self.scan_btn.pack(side="left", expand=True, fill="x", padx=(0, 6))
        self.connect_btn = ctk.CTkButton(buttons, text="Conectar", height=40, font=theme.font(14, "bold"),
                                         command=self._connect_or_disconnect)
        self.connect_btn.pack(side="left", expand=True, fill="x", padx=(6, 0))

        # Estado da conexão + ajuda
        info = theme.card(self)
        info.grid(row=1, column=1, sticky="nsew")
        theme.section_title(info, "Estado").pack(anchor="w", padx=16, pady=(14, 4))
        self.status_label = ctk.CTkLabel(info, text="", font=theme.font(18, "bold"))
        self.status_label.pack(anchor="w", padx=16)
        self.robot_label = ctk.CTkLabel(info, text="", font=theme.font(13), text_color=theme.MUTED)
        self.robot_label.pack(anchor="w", padx=16)
        self.battery_label = ctk.CTkLabel(info, text="Bateria —", font=theme.font(12), text_color=theme.MUTED)
        self.battery_label.pack(anchor="w", padx=16, pady=(10, 0))
        self.battery_bar = ctk.CTkProgressBar(info, progress_color=theme.OK)
        self.battery_bar.set(0)
        self.battery_bar.pack(fill="x", padx=16, pady=(2, 8))
        self.message = ctk.CTkLabel(info, text="", font=theme.font(12), text_color=theme.DANGER,
                                    wraplength=320, justify="left")
        self.message.pack(anchor="w", padx=16)
        ctk.CTkLabel(info, justify="left", wraplength=330, font=theme.font(12), text_color=theme.MUTED, text=(
            "Primeira vez neste computador?\n"
            "1. No EV3: Settings → Bluetooth ligado e Visibility ligada.\n"
            "2. No Windows: Configurações → Bluetooth → Adicionar dispositivo (código 1234).\n"
            "3. Clique em Procurar de novo e conecte na porta Recomendada.")).pack(side="bottom", anchor="w", padx=16, pady=14)

        # Console
        self.console = ctk.CTkTextbox(self, height=140, font=theme.font(12, family=theme.MONO), corner_radius=12)
        self.console.grid(row=2, column=0, columnspan=2, sticky="ew", pady=(12, 0))
        self.console.insert("end", "Console: bytes enviados (→), respostas (←) e avisos (•)\n")
        self.console.configure(state="disabled")
        self.scan()

    # --- busca de portas (em segundo plano: demora alguns segundos) -----------------
    def scan(self) -> None:
        if self.scanning:
            return
        self.scanning = True
        self.scan_btn.configure(state="disabled", text="Procurando…")
        self._show_message_in_list("Procurando centrais EV3… (alguns segundos)")

        def work():
            try:
                self._scan_result = self.controller.scan()
            except Exception as exc:  # porta ocupada, Bluetooth desligado...
                self._scan_result = exc
        threading.Thread(target=work, daemon=True).start()

    def _show_message_in_list(self, text: str) -> None:
        for child in self.port_list.winfo_children():
            child.destroy()
        ctk.CTkLabel(self.port_list, text=text, font=theme.font(13), text_color=theme.MUTED,
                     wraplength=520, justify="left").pack(anchor="w", padx=8, pady=8)

    def _draw_ports(self) -> None:
        if isinstance(self._scan_result, Exception) or not self._scan_result:
            reason = f": {self._scan_result}" if isinstance(self._scan_result, Exception) else ""
            self._show_message_in_list("Nenhuma porta encontrada" + reason +
                                       ". Pareie o EV3 no Bluetooth do Windows e procure de novo.")
            self.ports = []
            return
        self.ports = self._scan_result
        if not any(p["device"] == self.selected.get() and p["selectable"] for p in self.ports):
            best = next((p for p in self.ports if p["recommended"]), None) or next((p for p in self.ports if p["selectable"]), None)
            self.selected.set(best["device"] if best else "")
        for child in self.port_list.winfo_children():
            child.destroy()
        for port in self.ports:
            row = ctk.CTkFrame(self.port_list, fg_color=theme.SIDEBAR, corner_radius=10)
            row.pack(fill="x", padx=6, pady=4)
            radio = ctk.CTkRadioButton(row, text=port["title"], variable=self.selected, value=port["device"],
                                       font=theme.font(14, "bold"), state="normal" if port["selectable"] else "disabled")
            radio.pack(anchor="w", padx=12, pady=(10, 0))
            detail = port["detail"] + ("   ★ Recomendada" if port["recommended"] else "")
            ctk.CTkLabel(row, text=detail, font=theme.font(12), text_color=theme.MUTED, anchor="w",
                         justify="left", wraplength=350).pack(anchor="w", padx=42, pady=(0, 8))

    def _connect_or_disconnect(self) -> None:
        if self.controller.port:
            self.controller.disconnect()
        elif self.selected.get():
            self.controller.connect(self.selected.get())

    # --- atualização periódica --------------------------------------------------------
    def update_state(self, snap: dict) -> None:
        if self.scanning and self._scan_result is not None:
            self.scanning = False
            self.scan_btn.configure(state="normal", text="Procurar de novo")
            self._draw_ports()
            self._scan_result = None

        c = snap["connection"]
        key = (c["status"], c["port"], c["name"], c["battery"], c["message"])
        if key != self._last_status:
            self._last_status = key
            text, color = STATUS_TEXT.get(c["status"], STATUS_TEXT["disconnected"])
            self.status_label.configure(text=text, text_color=color)
            self.robot_label.configure(text=f"{c['name'] or 'EV3'} · {c['port']}" if c["port"] else "Nenhuma porta escolhida")
            if c["battery"] is not None:
                self.battery_label.configure(text=f"Bateria {c['battery']:.1f} V".replace(".", ","))
                self.battery_bar.set(max(0.0, min(1.0, (c["battery"] - 6.0) / 2.4)))  # ~6,0 V vazia, ~8,4 V cheia
            else:
                self.battery_label.configure(text="Bateria —")
                self.battery_bar.set(0)
            self.message.configure(text=c["message"] if c["status"] in ("error", "connecting") else "")
            self.connect_btn.configure(
                text="Desconectar" if c["port"] else "Conectar",
                fg_color=theme.DANGER if c["port"] else theme.ACCENT,
                hover_color=theme.DANGER_HOVER if c["port"] else theme.ACCENT_HOVER)

        if snap["log"]:
            self.console.configure(state="normal")
            for e in snap["log"]:
                note = f"   {e['note']}" if e["note"] else ""
                self.console.insert("end", f"{e['time']}  {ARROWS.get(e['dir'], '•')}  {e['text']}{note}\n")
            lines = int(self.console.index("end-1c").split(".")[0])
            if lines > 400:
                self.console.delete("1.0", f"{lines - 400}.0")
            self.console.see("end")
            self.console.configure(state="disabled")
