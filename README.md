# EV3 Controller

Aplicativo desktop (Windows, funciona **offline**) para controlar um robô LEGO EV3 pelo
**teclado** ou por **controle de Xbox, PS4 ou SNES USB**, via Bluetooth. Nada precisa ser
instalado no robô: o app envia *direct commands*, o bytecode que o firmware original do EV3 executa.

```
 Controle / teclado ─► backend Python ─► bytes (direct commands) ─► Bluetooth ─► EV3 ─► motores
                            ▲  │
          cliques, teclas   │  ▼  estado (motores, conexão, console)
                        interface (janela desktop)
```

## Usar

**Versão instalada:** abra o atalho **EV3 Controller** na área de trabalho. Para levar a outro
computador, copie a pasta `dist/EV3 Controller` inteira; ela não precisa de Python nem de internet.

1. Pareie o EV3 no Bluetooth do Windows (uma vez por computador): no EV3, **Settings → Bluetooth**
   ligado e *Visibility* ligada; no Windows, **Configurações → Bluetooth → Adicionar dispositivo**
   (código `1234`).
2. Abra o app. Ele procura as portas sozinho e marca a central EV3 como **Recomendada**.
   Escolha a porta e clique em **Conectar**. O robô bipa.
3. Na aba **Motores**, diga o que está ligado em cada porta (veja abaixo). O padrão é
   B = roda esquerda, C = roda direita, A = garra.
4. Volte à aba **Controle** e dirija com WASD/setas ou com o controle.

| Ação | Teclado | Xbox | PS4 | SNES |
|---|---|---|---|---|
| Mover | WASD / setas | analógico esq. / D-pad | analógico esq. / D-pad | D-pad |
| Frente / ré | W / S | RT / LT | R2 / L2 | — |
| Freio (segurar) | Espaço | B | ○ | B |
| Buzina | H | A | ✕ | A |
| Velocidade − / + | `-` `+` (ou F / R) | X / Y | □ / △ | Y / X |
| Mecanismo 1 ◄ / ► | Q / E | LB / RB | L1 / R1 | L / R |
| Mecanismo 2 ◄ / ► | Z / C | Back / Start | Share / Options | Select / Start |

O teclado vale com a janela em foco (ao sair dela, o robô para). Os controles valem sempre.

### Aba Motores

Para cada porta (A–D), escolha a função:

| Função | Para quê |
|---|---|
| **Tração esq.** / **Tração dir.** | Rodas. Um lado pode ter mais de um motor (robô de 4 rodas) |
| **Mecanismo** | Garra, braço, elevador... Dê um nome e escolha o controle: Mecanismo 1 (Q/E) ou 2 (Z/C), e a velocidade |
| **Sem uso** | O app nunca mexe nessa porta |

- **Testar** gira o motor por meio segundo, para descobrir qual motor está em cada porta.
- **Inverter** troca o sentido (motor montado ao contrário).
- **Segurar ao parar** trava o motor quando para, útil para a garra não soltar o objeto.

**Salvar e aplicar** para os motores por segurança e passa a valer na hora. A configuração fica
gravada em `ev3-settings.json` (ao lado do `.exe`) e volta na próxima vez que abrir o app.

## Desenvolver

```powershell
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt

python app.py --mock     # abre o app com um EV3 simulado na lista (testar sem robô)
python app.py --debug    # com ferramentas de desenvolvedor na janela
pytest                   # testes
python build.py --atalho # gera o .exe em dist/ e cria o atalho na área de trabalho
```

Para mexer só no visual, sirva a pasta `frontend` (`python -m http.server -d frontend`) e abra no
navegador: sem o Python por trás, a interface usa um simulador próprio (`frontend/js/demo.js`).

## Estrutura

```
app.py                   ponto de entrada: abre a janela desktop
config.json              motores, velocidades, teclas e perfis de controle
build.py                 gera o executável (PyInstaller) e o atalho
backend/
  ev3.py                 protocolo do EV3, porta serial Bluetooth, busca de centrais
  inputs.py              teclado + controles (pygame em thread própria) -> Command
  drive.py               função de cada porta (tração/mecanismo) e Command -> velocidade de cada motor
  controller.py          loop de 30 Hz: conexão/reconexão, entradas, envio, console
  api.py                 métodos que a interface chama (window.pywebview.api)
  config.py              caminhos do app e leitura da configuração
frontend/
  index.html             a tela
  js/main.js             liga tudo e atualiza a tela a cada 50 ms
  js/backend.js          conexão com o Python (ou simulador, no navegador)
  js/keyboard.js         envia teclas ao backend
  js/views/              uma parte da tela por arquivo: tabs, header, ports, inputs, drive, motors, console
  design-system/         tokens, fontes locais, animações e componentes (veja o README de lá)
tests/                   testes do protocolo, entradas, direção e controller
assets/icon.ico          ícone do app
```

**Regra de ouro:** toda a lógica fica no Python; a interface só mostra o estado e repassa
cliques e teclas. Toda a comunicação com o robô acontece numa única thread (`controller.py`).

## Como estender

- **Novo controle ou botões trocados:** adicione/edite um perfil em `gamepads` no `config.json`
  (`match` = parte do nome do controle). O último perfil é usado para controles desconhecidos.
- **Nova ação** (ex.: tocar uma música): crie o nome em `HOLD_ACTIONS` ou `PRESS_ACTIONS`
  (`backend/inputs.py`), trate-o em `Controller.tick` e associe teclas/botões no `config.json`.
- **Novo comando do EV3** (ex.: ler um sensor): crie a função do opcode em `backend/ev3.py`
  e um método na classe `EV3`.
- **Nova parte da tela:** crie `frontend/js/views/<nome>.js` com `mount…`/`render…`, chame em
  `main.js` e use só classes do design system.
- **Novo dado na tela:** inclua em `Controller.snapshot()`; ele chega em `render…(state)`.

Ordem da configuração: `config.json` interno → `config.json` ao lado do `.exe` (ajustes
manuais) → `ev3-settings.json` (gravado pela aba Motores). Configurações da versão 1.0 são
convertidas automaticamente.

## Licença

Código sob a [licença MIT](LICENSE): pode ser usado, copiado, modificado e distribuído
livremente, inclusive para fins comerciais, desde que o aviso de copyright seja mantido.

As fontes em `frontend/design-system/fonts/` (Space Grotesk, IBM Plex Sans e IBM Plex Mono)
têm licença própria, a [SIL Open Font License 1.1](https://openfontlicense.org).
LEGO e MINDSTORMS são marcas da LEGO Group, que não patrocina nem endossa este projeto.

