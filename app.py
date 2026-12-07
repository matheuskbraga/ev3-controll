"""EV3 Controller: aplicativo desktop para controlar o LEGO EV3 por Bluetooth.

    python app.py            abre o aplicativo
    python app.py --mock     inclui um EV3 simulado na lista de portas (testar sem o robô)
"""

import argparse

from backend.config import load_config
from backend.controller import Controller
from frontend.window import App


def main() -> None:
    parser = argparse.ArgumentParser(description="EV3 Controller")
    parser.add_argument("--mock", action="store_true", help="inclui um EV3 simulado")
    args = parser.parse_args()

    controller = Controller(load_config(), mock=args.mock)
    controller.start()
    try:
        App(controller).mainloop()
    finally:
        controller.stop()  # para os motores e fecha a conexão ao fechar a janela


if __name__ == "__main__":
    main()
