# EV3 Controller

Aplicativo desktop (Windows, funciona **offline**) para controlar um robô LEGO EV3 por
**controle de Xbox, PS4 ou SNES USB** (e pelo teclado, se você configurar), via Bluetooth.
Nada precisa ser instalado no robô: o app envia *direct commands*, o bytecode que o firmware
original do EV3 executa.

```
 Controle / teclado ─► componentes (left_x, a, rt, key:w...) ─► mapeamento ─► bytes ─► Bluetooth ─► EV3 ─► motores
```

## Usar

**Instalar:** execute `EV3-Controller-Instalador-<versão>.exe` (Windows 10 ou 11, 64 bits). Não
precisa de Python, internet nem senha de administrador.

Pareie o EV3 no Bluetooth do Windows uma vez por computador: no EV3, **Settings → Bluetooth**
ligado e *Visibility* ligada; no Windows, **Configurações → Bluetooth → Adicionar dispositivo**
(código `1234`). O app tem três telas, na barra lateral:

| Tela | Para quê |
|---|---|
| **Conexão** | Procura as portas, marca a central EV3 como *Recomendada* e conecta (reconecta sozinho se cair). Mostra bateria e o console de bytes. |
| **Monitoramento** | Tração (barras dos dois lados e posição do comando), velocidade máxima, o que cada motor recebe, botões Buzina e PARAR, e cada controle conectado com analógicos, gatilhos e botões acendendo ao vivo. |
| **Configuração** | O que cada parte do controle faz com os motores (abaixo). |

### Configuração padrão

O robô **só anda com o analógico esquerdo**, nos motores **B** (esquerda) e **C** (direita).
Nenhum outro botão, gatilho ou tecla faz nada até você configurar.

### Personalizar

- **Tração:** liga/desliga; modo *Arcade* (um comando faz frente/ré e curva: analógico
  esquerdo ou direito, direcional, W A S D ou setas) ou *Tanque* (analógico esquerdo ↕ move a
  esquerda, o direito ↕ move a direita); quais portas são de cada lado (pode ser mais de uma,
  para robôs de 4 rodas); quanto o robô vira.
- **Mapeamentos:** ligue qualquer componente a uma ação. Clique em **Detectar** e aperte o
  botão, gatilho, analógico ou tecla que quiser.
  - *Girar motor* numa porta: analógicos e gatilhos giram **proporcionalmente**; botões e teclas
    giram na velocidade escolhida enquanto estiverem apertados. Use dois botões (um com
    *Inverter*) para abrir e fechar uma garra.
  - *Freio* (enquanto segura), *Buzina*, *Mais velocidade*, *Menos velocidade*.
- **Portas:** *Inverter* (motor montado ao contrário), *Segurar ao parar* (trava o motor, útil
  para a garra não soltar o objeto) e **Testar** (gira a porta por meio segundo).

**Salvar e aplicar** para os motores por segurança e passa a valer na hora. A configuração fica
em `ev3-settings.json` (ao lado do `.exe`) e volta na próxima vez que o app abrir.
**Restaurar padrão** volta ao analógico esquerdo em B e C.

O teclado vale com a janela em foco; ao sair dela, as teclas são soltas. Os controles valem sempre.

## Desenvolver

```powershell
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt

python app.py --mock          # abre o app com um EV3 simulado na lista (testar sem robô)
pytest                        # testes
python build.py --atalho      # gera o .exe em dist/ e cria o atalho na área de trabalho
python build.py --instalador  # gera o instalador em dist/ (requer o Inno Setup 6)
```

## Estrutura

```
app.py                   ponto de entrada: cria o Controller e abre a janela
config.json              níveis de velocidade, configuração padrão dos controles e perfis de controle
build.py                 gera o executável (PyInstaller), o atalho e o instalador
installer.iss            definição do instalador (Inno Setup)
backend/
  ev3.py                 protocolo do EV3, porta serial Bluetooth, busca de centrais
  inputs.py              controles (pygame, thread própria) e teclado -> componentes com nome
  mapping.py             componentes -> velocidade de cada porta (tração, mapeamentos, portas)
  controller.py          loop de 30 Hz: conexão/reconexão, entradas, envio, console
  config.py              caminhos do app, leitura e gravação da configuração
frontend/                interface em CustomTkinter (esboço 1)
  window.py              janela, barra lateral e atualização a cada 50 ms
  screens/connection.py  Tela 1 · Conexão
  screens/monitor.py     Tela 2 · Monitoramento
  screens/settings.py    Tela 3 · Configuração
  widgets.py, theme.py   desenhos ao vivo (barras, joystick) e cores
  esboco-*.png           os 3 esboços de interface
tests/                   testes do protocolo, entradas, mapeamento e controller
assets/icon.ico          ícone do app
```

**Regra de ouro:** a interface não tem lógica. Ela chama métodos do `Controller` (`connect`,
`set_controls`, `test_motor`...) e desenha o que `Controller.snapshot()` devolve. Toda a
comunicação com o robô acontece numa única thread (`controller.py`).

## Como estender

- **Controle com botões trocados ou novo modelo:** edite/adicione um perfil em `gamepads` no
  `config.json`. Cada perfil diz em que índice do pygame está cada componente (`axes`,
  `triggers`, `buttons`, `dpad`); `match` é parte do nome do controle. A tela de Monitoramento
  mostra ao vivo se cada botão acende no lugar certo.
- **Nova ação** (ex.: tocar uma música): adicione em `ACTIONS` (`backend/mapping.py`) e trate-a
  em `Controller.tick`. Ela aparece sozinha na lista da tela de Configuração.
- **Novo comando do EV3** (ex.: ler um sensor): crie a função do opcode em `backend/ev3.py`
  e um método na classe `EV3`.
- **Novo dado na tela:** inclua em `Controller.snapshot()` e leia no `update_state` da tela.

Ordem da configuração: `config.json` interno → `config.json` ao lado do `.exe` (ajustes
manuais) → `ev3-settings.json` (gravado pela tela Configuração). Configurações de versões
anteriores à 1.2 (funções das portas, teclas) são ignoradas e o padrão volta a valer.

## Licença

Código sob a [licença MIT](LICENSE): pode ser usado, copiado, modificado e distribuído
livremente, inclusive para fins comerciais, desde que o aviso de copyright seja mantido.
LEGO e MINDSTORMS são marcas da LEGO Group, que não patrocina nem endossa este projeto.
