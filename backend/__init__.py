"""Backend do EV3 Controller.

    ev3.py         comunicação com a central (bytes, porta serial, busca)
    inputs.py      teclado e controles -> Command
    drive.py       Command -> velocidade de cada motor
    controller.py  junta tudo num loop: conexão, entradas, envio, log
    api.py         métodos que a interface (JavaScript) pode chamar
    config.py      caminhos do app e configuração
"""

__version__ = "1.0.0"
