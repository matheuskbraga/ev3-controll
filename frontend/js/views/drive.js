// Tração: barras dos motores, posição do comando, níveis de velocidade, buzina e freio.

import { $, el, num, signed } from '../dom.js';

export function mountDrive(backend, info) {
  const { motors, levels } = info;
  $('label-left').textContent = `Esq · ${motors.left}`;
  $('label-right').textContent = `Dir · ${motors.right}`;
  $('aux-label').textContent = `Motor auxiliar · ${motors.aux}`;

  $('levels').replaceChildren(...levels.map((value, index) => {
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

function setMeter(side, speed) {
  const meter = $(`meter-${side}`);
  meter.style.setProperty('--value', speed);
  meter.querySelector('.ds-meter__fill').classList.toggle('ds-meter__fill--neg', speed < 0);
  $(`value-${side}`).textContent = signed(speed);
}

export function renderDrive(state) {
  const { motors, input, level, brake, connection } = state;
  setMeter('left', motors.left.speed);
  setMeter('right', motors.right.speed);

  const joystick = $('joystick');
  joystick.style.setProperty('--x', input.steering);
  joystick.style.setProperty('--y', input.throttle);
  const axis = (value) => (value > 0 ? '+' : '') + num(value, 2);
  $('joystick-read').textContent = `acel ${axis(input.throttle)} · dir ${axis(input.steering)}`;
  $('drive-source').textContent = input.source ? `fonte: ${input.source}` : 'parado';

  const aux = motors.aux.speed;
  $('aux-value').textContent = aux ? `${signed(aux)} · ${aux > 0 ? 'para frente' : 'para trás'}` : '0 · parado';

  [...$('levels').children].forEach((button, index) => button.setAttribute('aria-pressed', String(index === level)));
  $('btn-brake').setAttribute('aria-pressed', String(brake));
  $('drive-card').classList.toggle('ds-dimmed', connection.status !== 'connected');
}
