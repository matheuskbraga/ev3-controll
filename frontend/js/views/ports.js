// Escolha da central: lista as portas, indica as do EV3 e deixa o usuário escolher.

import { $, el } from '../dom.js';

let backend;
let ports = [];
let selected = null;
let scanning = false;

export function mountPorts(api) {
  backend = api;
  $('btn-scan').addEventListener('click', scan);
  $('btn-connect').addEventListener('click', () => selected && backend.connect(selected));
  scan();
}

export async function scan() {
  if (scanning) return;
  scanning = true;
  $('btn-scan').disabled = true;
  $('port-list').replaceChildren(
    el('div', { className: 'ds-empty' },
      el('span', { className: 'ds-dot ds-anim-searching' }),
      'Procurando centrais EV3… (alguns segundos)'),
  );
  try {
    ports = await backend.scan();
  } catch (error) {
    ports = [];
    console.error(error);
  }
  scanning = false;
  $('btn-scan').disabled = false;
  if (!ports.some((p) => p.device === selected && p.selectable)) {
    selected = (ports.find((p) => p.recommended) ?? ports.find((p) => p.selectable))?.device ?? null;
  }
  drawList();
}

function drawList() {
  if (!ports.length) {
    $('port-list').replaceChildren(el('div', { className: 'ds-empty' },
      'Nenhuma porta encontrada. Pareie o EV3 no Bluetooth do Windows e procure de novo.'));
    return;
  }
  $('port-list').replaceChildren(...ports.map((port) => {
    const input = el('input', {
      type: 'radio', name: 'porta', value: port.device,
      checked: port.device === selected, disabled: !port.selectable,
    });
    input.addEventListener('change', () => { selected = port.device; });
    return el('label', { className: 'ds-port' }, input,
      el('span', { className: 'ds-port__body' },
        el('span', { className: 'ds-port__title' }, port.title),
        el('span', { className: 'ds-port__meta' }, port.detail),
        port.recommended && el('span', { className: 'ds-port__hint' }, 'Recomendada')));
  }));
}

export function renderPorts({ connection: c }) {
  const button = $('btn-connect');
  const busy = c.status === 'connecting' && c.port === selected;
  const already = c.status === 'connected' && c.port === selected;
  button.disabled = !selected || busy || already || scanning;
  button.textContent = busy ? 'Conectando…' : already ? 'Conectado' : 'Conectar';

  const message = $('connection-message');
  message.textContent = c.status === 'error' || c.status === 'connecting' ? c.message : '';
  message.className = `ds-alert ${c.status === 'error' ? 'ds-alert--error' : ''}`;
}
