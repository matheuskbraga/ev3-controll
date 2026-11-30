// Entradas: teclado e controles conectados, como etiquetas no cabeçalho.
// A que está dirigindo agora fica destacada.

import { $, el } from '../dom.js';

const ICONS = {
  keyboard: '<rect x="2" y="6" width="20" height="12" rx="2"/><path d="M6 10h.01M10 10h.01M14 10h.01M18 10h.01M7 14h10"/>',
  gamepad: '<path d="M6 8h12a4 4 0 0 1 4 4v1a3 3 0 0 1-5.4 1.8L15 13H9l-1.6 1.8A3 3 0 0 1 2 13v-1a4 4 0 0 1 4-4z"/><path d="M7 11v2M6 12h2M16 11h.01M18 12h.01"/>',
};

function icon(kind) {
  const svg = document.createElementNS('http://www.w3.org/2000/svg', 'svg');
  svg.setAttribute('class', 'ds-icon');
  svg.setAttribute('viewBox', '0 0 24 24');
  svg.setAttribute('fill', 'none');
  svg.setAttribute('stroke', 'currentColor');
  svg.setAttribute('stroke-width', '1.6');
  svg.setAttribute('aria-hidden', 'true');
  svg.innerHTML = ICONS[kind]; // ícones fixos deste arquivo, não vêm de fora
  return svg;
}

let lastKey = '';

export function renderInputs({ inputs, input }) {
  const key = JSON.stringify([inputs, input.source]);
  if (key === lastKey) return; // só redesenha quando algo muda
  lastKey = key;

  $('input-list').replaceChildren(...inputs.map((item) => {
    const active = item.name === input.source;
    return el('span', {
      className: `ds-chip ${active ? 'ds-chip--active' : ''}`,
      title: item.profile ? `Perfil ${item.profile}${active ? ' · em uso' : ''}` : (active ? 'em uso' : ''),
    }, icon(item.profile ? 'gamepad' : 'keyboard'), item.name);
  }));
}
