// Aba Motores: escolher a função de cada porta (A–D), testar e salvar.
//
// Guarda um rascunho local enquanto o usuário edita; só vai para o backend ao salvar.

import { $, el } from '../dom.js';

const PORTS = ['A', 'B', 'C', 'D'];
const ROLES = [
  { id: 'left', label: 'Tração esq.' },
  { id: 'right', label: 'Tração dir.' },
  { id: 'mechanism', label: 'Mecanismo' },
  { id: 'none', label: 'Sem uso' },
];
const SLOT_LABEL = { 1: '1 · Q/E', 2: '2 · Z/C' };
const ROLE_SUMMARY = { left: 'roda do lado esquerdo', right: 'roda do lado direito', none: 'não usada' };

let backend;
let saved = null;   // configuração em uso (vinda do backend)
let draft = null;   // o que está sendo editado
let connected = false;
let testing = null;
let message = { text: '', kind: '' };

const same = (a, b) => JSON.stringify(a) === JSON.stringify(b);
const dirty = () => draft && !same(draft, saved);

export function mountMotors(api) {
  backend = api;
  $('btn-motors-reset').addEventListener('click', () => {
    draft = structuredClone(saved);
    message = { text: '', kind: '' };
    drawAll();
  });
  $('btn-motors-save').addEventListener('click', save);
}

async function save() {
  $('btn-motors-save').disabled = true;
  const result = await backend.set_motors(draft);
  if (result.ok) {
    saved = result.motors;
    draft = structuredClone(saved);
    message = { text: 'Configuração salva e aplicada. Os motores foram parados por segurança.', kind: 'ok' };
  } else {
    message = { text: result.error, kind: 'error' };
  }
  drawAll();
}

function warnings(motors) {
  const roles = Object.values(motors).map((m) => m.role);
  return roles.includes('left') && roles.includes('right')
    ? '' : 'Para dirigir, escolha ao menos um motor de tração esquerda e um de tração direita.';
}

function update(port, changes, redraw = true) {
  draft[port] = { ...draft[port], ...changes };
  message = { text: '', kind: '' };
  if (redraw) drawCard(port);
  drawFooter();
}

function card(port) {
  const m = draft[port];
  const isMech = m.role === 'mechanism';
  const subtitle = isMech ? `${m.name || 'sem nome'} · mecanismo ${m.slot}` : ROLE_SUMMARY[m.role];

  const test = el('button', {
    type: 'button', className: 'ds-btn ds-btn--sm',
    disabled: !connected || testing !== null,
    title: connected ? 'Gira este motor por meio segundo' : 'Conecte a uma central para testar',
  }, testing === port ? 'Girando…' : 'Testar');
  test.addEventListener('click', () => backend.test_motor(port));

  const roles = el('div', { className: 'ds-choice', role: 'group', ariaLabel: `Função da porta ${port}` },
    ...ROLES.map((role) => {
      const button = el('button', { type: 'button' }, role.label);
      button.setAttribute('aria-pressed', String(m.role === role.id));
      button.addEventListener('click', () => update(port, { role: role.id }));
      return button;
    }));

  const fields = [];
  if (isMech) {
    const name = el('input', { className: 'ds-input', value: m.name, maxLength: 24, placeholder: 'Ex.: Garra' });
    name.addEventListener('input', () => update(port, { name: name.value }, false));
    name.addEventListener('change', () => drawCard(port)); // atualiza o subtítulo ao sair do campo
    const slot = el('select', { className: 'ds-input' },
      ...[1, 2].map((n) => el('option', { value: n, selected: m.slot === n }, SLOT_LABEL[n])));
    slot.addEventListener('change', () => update(port, { slot: Number(slot.value) }));
    const speedValue = el('span', {}, `${m.speed}%`);
    const speed = el('input', { type: 'range', className: 'ds-range', min: 10, max: 100, step: 5, value: m.speed });
    speed.addEventListener('input', () => { speedValue.textContent = `${speed.value}%`; update(port, { speed: Number(speed.value) }, false); });
    fields.push(
      el('div', { className: 'ds-form-row' },
        el('label', { className: 'ds-field' }, el('span', { className: 'ds-field__label' }, 'Nome'), name),
        el('label', { className: 'ds-field' }, el('span', { className: 'ds-field__label' }, 'Controle'), slot)),
      el('label', { className: 'ds-field ds-field--inline' },
        el('span', { className: 'ds-field__label' }, 'Velocidade ', speedValue), speed),
    );
  }
  if (m.role !== 'none') {
    const invert = el('input', { type: 'checkbox', checked: m.invert });
    invert.addEventListener('change', () => update(port, { invert: invert.checked }, false));
    const hold = el('input', { type: 'checkbox', checked: m.brake });
    hold.addEventListener('change', () => update(port, { brake: hold.checked }, false));
    fields.push(el('div', { className: 'ds-check-row' },
      el('label', { className: 'ds-check' }, invert, 'Inverter'),
      el('label', { className: 'ds-check', title: 'Trava o motor ao parar (ex.: garra segurando um objeto)' }, hold, 'Segurar ao parar')));
  }

  const classes = ['ds-motor-card'];
  if (m.role === 'none') classes.push('ds-motor-card--off');
  if (testing === port) classes.push('ds-motor-card--testing');
  return el('article', { className: classes.join(' '), id: `motor-card-${port}` },
    el('div', { className: 'ds-motor-card__head' },
      el('span', { className: 'ds-port-badge', ariaHidden: 'true' }, port),
      el('div', {}, el('b', {}, `Porta ${port}`), el('span', { className: 'ds-muted ds-text-sm' }, subtitle)),
      test),
    roles, ...fields);
}

function drawCard(port) {
  $(`motor-card-${port}`)?.replaceWith(card(port));
}

function drawFooter() {
  const changed = dirty();
  $('btn-motors-save').disabled = !changed;
  $('btn-motors-reset').disabled = !changed;
  const box = $('motor-message');
  const warning = warnings(draft);
  if (message.text) {
    box.textContent = message.text;
    box.className = `ds-alert ${message.kind === 'ok' ? 'ds-alert--ok' : 'ds-alert--error'}`;
  } else if (warning) {
    box.textContent = warning;
    box.className = 'ds-alert ds-alert--error';
  } else {
    box.textContent = changed ? 'Alterações ainda não salvas.' : '';
    box.className = 'ds-alert';
  }
}

function drawAll() {
  $('motor-grid').replaceChildren(...PORTS.map(card));
  drawFooter();
}

export function renderMotors({ setup, connection }) {
  const nowConnected = connection.status === 'connected';
  const changed = nowConnected !== connected || setup.testing !== testing;
  connected = nowConnected;
  testing = setup.testing;

  if (!saved || (!dirty() && !same(saved, setup.motors))) {
    saved = setup.motors;
    draft = structuredClone(saved);
    drawAll();
  } else if (changed) {
    // Só o botão Testar depende da conexão: redesenha sem perder o que está sendo editado.
    const active = document.activeElement?.closest('.ds-motor-card')?.id;
    PORTS.forEach((port) => { if (`motor-card-${port}` !== active) drawCard(port); });
  }
}
