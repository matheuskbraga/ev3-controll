"""Ponte com a interface: cada método aqui pode ser chamado pelo JavaScript
como ``await window.pywebview.api.<método>(...)``.

Só valida os dados que chegam da interface e repassa ao Controller.
"""

from . import __version__
from .controller import Controller
from .inputs import ACTIONS


class Api:
    def __init__(self, controller: Controller):
        self._controller = controller  # "_" para o pywebview não expor este objeto ao JS

    def info(self) -> dict:
        c = self._controller.config
        keys = sorted({code for codes in c["keyboard"].values() for code in codes})
        return {"version": __version__, "levels": c["drive"]["speed_levels"], "keys": keys}

    def state(self, since: int = 0) -> dict:
        return self._controller.snapshot(int(since or 0))

    def scan(self) -> list[dict]:
        return self._controller.scan()

    def connect(self, port: str) -> None:
        if isinstance(port, str) and port:
            self._controller.connect(port)

    def disconnect(self) -> None:
        self._controller.disconnect()

    def key(self, code: str, down: bool) -> bool:
        """Tecla pressionada/solta na janela. Devolve True se ela tem função (para o JS evitar rolar a página)."""
        return isinstance(code, str) and self._controller.key(code, bool(down))

    def release_keys(self) -> None:
        """A janela perdeu o foco: solta tudo para o robô não seguir andando."""
        self._controller.release_keys()

    def hold(self, action: str, down: bool) -> None:
        if action in ACTIONS:
            self._controller.hold(action, bool(down))

    def press(self, action: str) -> None:
        if action in ACTIONS:
            self._controller.press(action)

    def set_level(self, index: int) -> None:
        self._controller.set_level(int(index))

    def set_motors(self, motors: dict) -> dict:
        """Aba Motores: valida, aplica e grava. Devolve {"ok", "motors"} ou {"ok": False, "error"}."""
        try:
            return {"ok": True, "motors": self._controller.set_motors(motors)}
        except ValueError as exc:
            return {"ok": False, "error": str(exc)}
        except OSError as exc:
            return {"ok": False, "error": f"Não foi possível gravar a configuração: {exc}"}

    def test_motor(self, port: str) -> None:
        """Gira a porta por meio segundo, para descobrir qual motor é qual."""
        if isinstance(port, str):
            self._controller.test_motor(port.upper())
