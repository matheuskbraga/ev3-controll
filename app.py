"""EV3 Controller: aplicativo desktop para controlar o LEGO EV3 por Bluetooth.

    python app.py            abre o aplicativo
    python app.py --mock     inclui um EV3 simulado na lista de portas (testar sem o robô)
    python app.py --debug    abre com as ferramentas de desenvolvedor da interface
"""

import argparse

import webview

from backend.api import Api
from backend.config import FRONTEND, load_config
from backend.controller import Controller


def main() -> None:
    parser = argparse.ArgumentParser(description="EV3 Controller")
    parser.add_argument("--mock", action="store_true", help="inclui um EV3 simulado")
    parser.add_argument("--debug", action="store_true", help="ferramentas de desenvolvedor")
    args = parser.parse_args()

    controller = Controller(load_config(), mock=args.mock)
    controller.start()
    webview.create_window(
        "EV3 Controller",
        url=str(FRONTEND / "index.html"),
        js_api=Api(controller),
        width=1280,
        height=820,
        min_size=(1024, 640),  # abaixo disso a tela única ficaria apertada
        background_color="#F3F1EC",
    )
    try:
        # http_server: serve a pasta frontend localmente (sem internet) para os módulos JS.
        webview.start(http_server=True, debug=args.debug)
    finally:
        controller.stop()  # para os motores e fecha a conexão ao fechar a janela


if __name__ == "__main__":
    main()
