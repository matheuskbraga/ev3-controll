// Tração: barras dos dois lados, posição do comando, mecanismos, níveis de velocidade,
// buzina e freio. Quais portas são de cada lado vem da aba Motores (state.drive).

import { $, el, num, signed } from '../dom.js';

export function mountDrive(backend, info) {
  $('levels').replaceChildren(...info.levels.map((value, index) => {
    const button = el('button', { type: 'button' }, `${value}%`);
    button.addEventListener('click', () => backend.set_level(index));
    return button;
  }));

  $('btn-horn').addEventListener('click', () => backend.press('horn'));

  // Freio: vale enquanto o botão estiver pressionado (mouse ou toque).
  const brake = $('btn-brake');
  const release = () => backend.hold('brake', false);
  brake.addEventListener('pointerdown', () => backend.hold('brake', true));
  brake.addEventListener('pointerup', release);
  brake.addEventListener('pointerleave', release);
  brake.addEventListener('pointercancel', release);
}

function setSide(side, label, { ports, speed }) {
  $(`label-${side}`).textContent = `${label} · ${ports ? ports.split('').join('+') : '—'}`;
  const meter = $(`meter-${side}`);
  meter.style.setProperty('--value', speed);
  meter.querySelector('.ds-meter__fill').classList.toggle('ds-meter__fill--neg', speed < 0);
  $(`value-${side}`).textContent = ports ? signed(speed) : '—';
}

let lastMechs = '';

function renderMechanisms(mechanisms) {
  const key = JSON.stringify(mechanisms);
  if (key === lastMechs) return;
  lastMechs = key;
  if (!mechanisms.length) {
    $('mech-list').replaceChildren(el('span', { className: 'ds-muted ds-text-sm' }, 'nenhum (configure na aba Motores)'));
    return;
  }
  $('mech-list').replaceChildren(...mechanisms.map((m) => {
    const state = m.speed > 0 ? `▲ ${signed(m.speed)}` : m.speed < 0 ? `▼ ${m.speed}` : 'parado';
    return el('span', {
      className: `ds-mech ${m.speed ? 'ds-mech--active' : ''}`,
      title: `Mecanismo ${m.slot} (${m.slot === 1 ? 'Q/E' : 'Z/C'}) na porta ${m.port}`,
    }, `${m.name} · ${m.port} · ${state}`);
  }));
}

export function renderDrive(state) {
  const { drive, input, level, brake, connection } = state;
  setSide('left', 'Esq', drive.left);
  setSide('right', 'Dir', drive.right);
  renderMechanisms(drive.mechanisms);

  const joystick = $('joystick');
  joystick.style.setProperty('--x', input.steering);
  joystick.style.setProperty('--y', input.throttle);
  const axis = (value) => (value > 0 ? '+' : '') + num(value, 2);
  $('joystick-read').textContent = `acel ${axis(input.throttle)} · dir ${axis(input.steering)}`;
  $('drive-source').textContent = input.source ? `fonte: ${input.source}` : 'parado';

  [...$('levels').children].forEach((button, index) => button.setAttribute('aria-pressed', String(index === level)));
  $('btn-brake').setAttribute('aria-pressed', String(brake));
  $('drive-card').classList.toggle('ds-dimmed', connection.status !== 'connected');
}
