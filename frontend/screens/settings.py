"""Tela 3 · Configuração: o que cada parte do controle faz com os motores do EV3.

Edita um rascunho; só vale depois de "Salvar e aplicar" (grava em ev3-settings.json).
"""

import copy
import time

import customtkinter as ctk

from backend.inputs import AXES, COMPONENTS, TRIGGERS, label
from backend.mapping import ACTIONS, DRIVE_SOURCES, PORTS, default_controls

from .. import theme

DETECT_SECONDS = 8
COMPONENT_LABELS = {label(c): c for c in COMPONENTS}
ACTION_LABELS = {text: action for action, text in ACTIONS.items()}
SOURCE_LABELS = {text: source for source, text in DRIVE_SOURCES.items()}


class SettingsScreen(ctk.CTkFrame):
    def __init__(self, master, controller):
        super().__init__(master, fg_color="transparent")
        self.controller = controller
        self.saved = copy.deepcopy(controller.controls)
        self.draft = copy.deepcopy(self.saved)
        self.message = ("", theme.MUTED)
        self.detecting: int | None = None   # índice do mapeamento esperando um componente
        self.detect_base: dict = {}
        self.detect_until = 0.0
        self._last_state: dict = {}
        self._test_state = None

        self.grid_columnconfigure(0, weight=0)   # coluna da tração/portas com largura fixa
        self.grid_columnconfigure(1, weight=1)
        self.grid_rowconfigure(1, weight=1)

        head = ctk.CTkFrame(self, fg_color="transparent")
        head.grid(row=0, column=0, columnspan=2, sticky="ew", pady=(0, 12))
        ctk.CTkLabel(head, text="Configuração", font=theme.font(26, "bold")).pack(side="left")
        ctk.CTkLabel(head, text="o que cada parte do controle faz com os motores", font=theme.font(13),
                     text_color=theme.MUTED).pack(side="right")

        left = ctk.CTkScrollableFrame(self, fg_color="transparent", width=400)
        left.grid(row=1, column=0, sticky="nsew", padx=(0, 12))
        self._build_drive(left)
        self._build_ports(left)

        mapping = theme.card(self)
        mapping.grid(row=1, column=1, sticky="nsew")
        top = ctk.CTkFrame(mapping, fg_color="transparent")
        top.pack(fill="x", padx=16, pady=(12, 0))
        theme.section_title(top, "Mapeamentos").pack(side="left")
        ctk.CTkButton(top, text="+ Adicionar", width=110, height=30, command=self._add_binding).pack(side="right")
        ctk.CTkLabel(mapping, justify="left", anchor="w", font=theme.font(12), text_color=theme.MUTED, wraplength=430,
                     text="Ligue qualquer botão, gatilho, analógico ou tecla a um motor ou a uma ação. "
                          "Analógicos e gatilhos giram o motor proporcionalmente; botões e teclas giram na "
                          "velocidade escolhida enquanto estiverem apertados. Use Detectar e aperte o que quiser."
                     ).pack(fill="x", padx=16, pady=(4, 6))
        self.bindings_box = ctk.CTkScrollableFrame(mapping, fg_color="transparent")
        self.bindings_box.pack(fill="both", expand=True, padx=8, pady=(0, 10))

        bar = ctk.CTkFrame(self, fg_color="transparent")
        bar.grid(row=2, column=0, columnspan=2, sticky="ew", pady=(12, 0))
        self.message_label = ctk.CTkLabel(bar, text="", font=theme.font(13), anchor="w", wraplength=560, justify="left")
        self.message_label.pack(side="left", fill="x", expand=True)
        self.save_btn = ctk.CTkButton(bar, text="Salvar e aplicar", height=40, font=theme.font(14, "bold"), command=self._save)
        self.save_btn.pack(side="right")
        self.undo_btn = ctk.CTkButton(bar, text="Desfazer", height=40, width=110, fg_color=theme.NEUTRAL_BTN,
                                      hover_color=theme.NEUTRAL_HOVER, text_color=theme.TEXT, command=self._undo)
        self.undo_btn.pack(side="right", padx=8)
        ctk.CTkButton(bar, text="Restaurar padrão", height=40, width=150, fg_color=theme.NEUTRAL_BTN,
                      hover_color=theme.NEUTRAL_HOVER, text_color=theme.TEXT, command=self._defaults).pack(side="right")

        self._load_drive()
        self._load_ports()
        self._draw_bindings()
        self._refresh_footer()

    # --- Tração -------------------------------------------------------------------
    def _build_drive(self, parent) -> None:
        box = theme.card(parent)
        box.pack(fill="x")
        theme.section_title(box, "Tração (andar e virar)").pack(anchor="w", padx=16, pady=(12, 4))
        self.drive_on = ctk.BooleanVar()
        ctk.CTkSwitch(box, text="Mover o robô com a tração", variable=self.drive_on, font=theme.font(13),
                      command=self._drive_changed).pack(anchor="w", padx=16, pady=4)

        self.mode = ctk.CTkSegmentedButton(box, values=["Arcade", "Tanque"], command=lambda _: self._drive_changed())
        self.mode.pack(fill="x", padx=16, pady=(6, 2))
        self.mode_hint = ctk.CTkLabel(box, text="", font=theme.font(11), text_color=theme.MUTED, wraplength=360, justify="left")
        self.mode_hint.pack(anchor="w", padx=16)

        line = ctk.CTkFrame(box, fg_color="transparent")
        line.pack(fill="x", padx=16, pady=6)
        ctk.CTkLabel(line, text="Comando", width=80, anchor="w", font=theme.font(13)).pack(side="left")
        self.source = ctk.CTkOptionMenu(line, values=list(SOURCE_LABELS), dynamic_resizing=False,
                                        command=lambda _: self._drive_changed())
        self.source.pack(side="left", fill="x", expand=True)

        self.side_vars = {}
        for side, text in (("left", "Esquerda"), ("right", "Direita")):
            line = ctk.CTkFrame(box, fg_color="transparent")
            line.pack(fill="x", padx=16, pady=3)
            ctk.CTkLabel(line, text=text, width=80, anchor="w", font=theme.font(13)).pack(side="left")
            self.side_vars[side] = {}
            for port in PORTS:
                var = ctk.BooleanVar()
                ctk.CTkCheckBox(line, text=port, variable=var, width=56, checkbox_width=22, checkbox_height=22,
                                command=lambda s=side, p=port: self._side_toggled(s, p)).pack(side="left")
                self.side_vars[side][port] = var

        line = ctk.CTkFrame(box, fg_color="transparent")
        line.pack(fill="x", padx=16, pady=(6, 14))
        ctk.CTkLabel(line, text="Curva", width=80, anchor="w", font=theme.font(13)).pack(side="left")
        self.turn = ctk.CTkSlider(line, from_=0.1, to=1.0, number_of_steps=18, command=lambda _: self._drive_changed())
        self.turn.pack(side="left", fill="x", expand=True)
        self.turn_label = ctk.CTkLabel(line, text="", width=44, font=theme.font(12))
        self.turn_label.pack(side="left")

    def _load_drive(self) -> None:
        d = self.draft["drive"]
        self.drive_on.set(d["enabled"])
        self.mode.set("Tanque" if d["mode"] == "tank" else "Arcade")
        self.source.set(DRIVE_SOURCES[d["source"]])
        for side in ("left", "right"):
            for port, var in self.side_vars[side].items():
                var.set(port in d[side])
        self.turn.set(d["turn"])
        self._drive_changed()

    def _side_toggled(self, side: str, port: str) -> None:
        other = "right" if side == "left" else "left"
        if self.side_vars[side][port].get():
            self.side_vars[other][port].set(False)  # uma porta não pode estar nos dois lados
        self._drive_changed()

    def _drive_changed(self) -> None:
        tank = self.mode.get() == "Tanque"
        self.draft["drive"] = {
            "enabled": self.drive_on.get(),
            "mode": "tank" if tank else "arcade",
            "source": SOURCE_LABELS[self.source.get()],
            "left": [p for p, v in self.side_vars["left"].items() if v.get()],
            "right": [p for p, v in self.side_vars["right"].items() if v.get()],
            "turn": round(self.turn.get(), 2),
        }
        self.source.configure(state="disabled" if tank else "normal")
        self.mode_hint.configure(text="Analógico esq. ↕ move a esquerda; analógico dir. ↕ move a direita."
                                 if tank else "Um comando faz tudo: frente/ré e virar.")
        self.turn_label.configure(text=f"{int(self.turn.get() * 100)}%")
        self._refresh_footer()

    # --- Portas ----------------------------------------------------------------------
    def _build_ports(self, parent) -> None:
        box = theme.card(parent)
        box.pack(fill="x", pady=(12, 0))
        theme.section_title(box, "Portas do EV3").pack(anchor="w", padx=16, pady=(12, 4))
        self.port_vars, self.test_buttons = {}, {}
        for port in PORTS:
            line = ctk.CTkFrame(box, fg_color="transparent")
            line.pack(fill="x", padx=16, pady=3)
            ctk.CTkLabel(line, text=f"Porta {port}", width=64, anchor="w", font=theme.font(13, "bold")).pack(side="left")
            invert, hold = ctk.BooleanVar(), ctk.BooleanVar()
            ctk.CTkCheckBox(line, text="Inverter", variable=invert, width=90, checkbox_width=20, checkbox_height=20,
                            command=self._ports_changed).pack(side="left")
            ctk.CTkCheckBox(line, text="Segurar ao parar", variable=hold, width=140, checkbox_width=20,
                            checkbox_height=20, command=self._ports_changed).pack(side="left")
            test = ctk.CTkButton(line, text="Testar", width=70, height=28, fg_color=theme.NEUTRAL_BTN,
                                 hover_color=theme.NEUTRAL_HOVER, text_color=theme.TEXT,
                                 command=lambda p=port: self.controller.test_motor(p))
            test.pack(side="right")
            self.port_vars[port] = (invert, hold)
            self.test_buttons[port] = test
        ctk.CTkLabel(box, text="Testar gira a porta por meio segundo (com o robô conectado).", font=theme.font(11),
                     text_color=theme.MUTED, wraplength=360, justify="left").pack(anchor="w", padx=16, pady=(4, 12))

    def _load_ports(self) -> None:
        for port, (invert, hold) in self.port_vars.items():
            invert.set(self.draft["ports"][port]["invert"])
            hold.set(self.draft["ports"][port]["brake"])

    def _ports_changed(self) -> None:
        self.draft["ports"] = {port: {"invert": inv.get(), "brake": hold.get()}
                               for port, (inv, hold) in self.port_vars.items()}
        self._refresh_footer()

    # --- Mapeamentos -------------------------------------------------------------------
    def _add_binding(self) -> None:
        used = {b["port"] for b in self.draft["bindings"]} | set(self.draft["drive"]["left"] + self.draft["drive"]["right"])
        free = next((p for p in PORTS if p not in used), "A")
        self.draft["bindings"].append({"input": "rb", "action": "motor", "port": free, "speed": 50, "invert": False})
        self._draw_bindings()
        self._refresh_footer()

    def _draw_bindings(self) -> None:
        for child in self.bindings_box.winfo_children():
            child.destroy()
        if not self.draft["bindings"]:
            ctk.CTkLabel(self.bindings_box, text="Nenhum mapeamento: só a tração move o robô.", font=theme.font(13),
                         text_color=theme.MUTED).pack(anchor="w", padx=8, pady=8)
        for i, b in enumerate(self.draft["bindings"]):
            self._binding_row(i, b)

    def _binding_row(self, i: int, b: dict) -> None:
        row = ctk.CTkFrame(self.bindings_box, fg_color=theme.SIDEBAR, corner_radius=10)
        row.pack(fill="x", padx=4, pady=4)
        line = ctk.CTkFrame(row, fg_color="transparent")
        line.pack(fill="x", padx=10, pady=(8, 4))

        values = list(COMPONENT_LABELS)
        if b["input"].startswith("key:"):
            values = [label(b["input"])] + values
        comp = ctk.CTkOptionMenu(line, values=values, width=172, dynamic_resizing=False,
                                 command=lambda text, i=i: self._set_binding(i, input=COMPONENT_LABELS.get(text, self.draft["bindings"][i]["input"])))
        comp.set(label(b["input"]))
        comp.pack(side="left")
        waiting = self.detecting == i
        ctk.CTkButton(line, text="Aperte algo…" if waiting else "Detectar", width=96, height=28,
                      fg_color=theme.WARN if waiting else theme.NEUTRAL_BTN, hover_color=theme.NEUTRAL_HOVER,
                      text_color=theme.TEXT, command=lambda i=i: self._start_detect(i)).pack(side="left", padx=6)
        ctk.CTkLabel(line, text="→", font=theme.font(16, "bold")).pack(side="left", padx=4)
        action = ctk.CTkOptionMenu(line, values=list(ACTION_LABELS), width=172, dynamic_resizing=False,
                                   command=lambda text, i=i: self._set_binding(i, redraw=True, action=ACTION_LABELS[text]))
        action.set(ACTIONS[b["action"]])
        action.pack(side="left")
        ctk.CTkButton(line, text="✕", width=32, height=28, fg_color=theme.NEUTRAL_BTN, hover_color=theme.DANGER,
                      text_color=theme.TEXT, command=lambda i=i: self._remove_binding(i)).pack(side="right")

        if b["action"] == "motor":
            line = ctk.CTkFrame(row, fg_color="transparent")
            line.pack(fill="x", padx=10, pady=(0, 8))
            ctk.CTkLabel(line, text="Porta", font=theme.font(12)).pack(side="left")
            port = ctk.CTkSegmentedButton(line, values=list(PORTS), width=120,
                                          command=lambda p, i=i: self._set_binding(i, port=p))
            port.set(b["port"])
            port.pack(side="left", padx=(6, 10))
            proportional = b["input"] in AXES or b["input"] in TRIGGERS
            ctk.CTkLabel(line, text="Velocidade máx." if proportional else "Velocidade", font=theme.font(12)).pack(side="left")
            value = ctk.CTkLabel(line, text=f"{b['speed']}%", width=44, font=theme.font(12, "bold"))
            speed = ctk.CTkSlider(line, from_=5, to=100, number_of_steps=19, width=90,
                                  command=lambda v, i=i, lbl=value: (lbl.configure(text=f"{int(v)}%"),
                                                                       self._set_binding(i, speed=int(v))))
            speed.set(b["speed"])
            speed.pack(side="left", padx=6)
            value.pack(side="left")
            inv = ctk.BooleanVar(value=b["invert"])
            ctk.CTkCheckBox(line, text="Inverter", variable=inv, width=80, checkbox_width=20, checkbox_height=20,
                            command=lambda i=i, v=inv: self._set_binding(i, invert=v.get())).pack(side="left", padx=(6, 0))
        else:
            ctk.CTkFrame(row, height=4, fg_color="transparent").pack()

    def _set_binding(self, i: int, redraw: bool = False, **changes) -> None:
        self.draft["bindings"][i].update(changes)
        if redraw or "input" in changes:  # a linha muda (ex.: aparece a porta, "Velocidade máx.")
            self._draw_bindings()
        self._refresh_footer()

    def _remove_binding(self, i: int) -> None:
        del self.draft["bindings"][i]
        self.detecting = None
        self._draw_bindings()
        self._refresh_footer()

    def _start_detect(self, i: int) -> None:
        self.detecting = i
        self.detect_base = dict(self._last_state)
        self.detect_until = time.monotonic() + DETECT_SECONDS
        self._draw_bindings()

    def _detect(self, state: dict) -> None:
        """Pega o primeiro componente que acabou de ser apertado/movido (botões e teclas primeiro)."""
        if time.monotonic() > self.detect_until:
            self.detecting = None
            self._draw_bindings()
            return
        fresh = [k for k, v in state.items() if abs(v) >= 0.6 and abs(self.detect_base.get(k, 0.0)) < 0.3]
        if not fresh:
            return
        fresh.sort(key=lambda k: (k in AXES, k in TRIGGERS))
        i, self.detecting = self.detecting, None
        self._set_binding(i, input=fresh[0])

    # --- Salvar ------------------------------------------------------------------------
    def _dirty(self) -> bool:
        return self.draft != self.saved

    def _warning(self) -> str:
        d = self.draft["drive"]
        if d["enabled"] and (not d["left"] or not d["right"]):
            return "Escolha ao menos um motor para a esquerda e um para a direita, ou desligue a tração."
        if not d["enabled"] and not self.draft["bindings"]:
            return "Nada está configurado: o robô não vai se mexer."
        return ""

    def _refresh_footer(self) -> None:
        dirty = self._dirty()
        self.save_btn.configure(state="normal" if dirty else "disabled")
        self.undo_btn.configure(state="normal" if dirty else "disabled")
        text, color = self.message
        warning = self._warning()
        if not text:
            text, color = (warning, theme.WARN) if warning else (
                ("Alterações ainda não salvas.", theme.MUTED) if dirty else ("", theme.MUTED))
        self.message_label.configure(text=text, text_color=color)
        self.message = ("", theme.MUTED)  # mensagens de salvar valem só até a próxima mudança

    def _save(self) -> None:
        try:
            self.saved = self.controller.set_controls(self.draft)
        except ValueError as exc:
            self.message = (str(exc), theme.DANGER)
        except OSError as exc:
            self.message = (f"Não foi possível gravar a configuração: {exc}", theme.DANGER)
        else:
            self.draft = copy.deepcopy(self.saved)
            self.message = ("Configuração salva e aplicada. Os motores foram parados por segurança.", theme.OK)
        self._refresh_footer()

    def _undo(self) -> None:
        self._reload(self.saved)

    def _defaults(self) -> None:
        self._reload(default_controls())

    def _reload(self, controls: dict) -> None:
        self.draft = copy.deepcopy(controls)
        self.detecting = None
        self._load_drive()
        self._load_ports()
        self._draw_bindings()
        self._refresh_footer()

    # --- atualização periódica ------------------------------------------------------------
    def update_state(self, snap: dict) -> None:
        self._last_state = snap["state"]
        if self.detecting is not None:
            self._detect(snap["state"])
        connected = snap["connection"]["status"] == "connected"
        key = (connected, snap["testing"])
        if key != self._test_state:
            self._test_state = key
            for port, button in self.test_buttons.items():
                button.configure(state="normal" if connected and not snap["testing"] else "disabled",
                                 text="Girando…" if snap["testing"] == port else "Testar")
