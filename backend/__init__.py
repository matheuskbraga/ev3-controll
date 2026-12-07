"""Backend do EV3 Controller.

    ev3.py         comunicação com a central (bytes, porta serial, busca)
    inputs.py      controles e teclado -> componentes com nome (left_x, a, rt, key:w...)
    mapping.py     componentes -> velocidade de cada motor, conforme a configuração
    controller.py  junta tudo num loop: conexão, entradas, envio, log
    config.py      caminhos do app e configuração
"""

__version__ = "1.2.0"
