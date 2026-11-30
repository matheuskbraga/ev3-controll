// Console: bytes enviados (→), respostas (←) e avisos (•) vindos do backend.

import { $, el } from '../dom.js';

const MAX_LINES = 40; // o console mostra só as últimas linhas
const ARROWS = { tx: '→', rx: '←', info: '•' };

export function appendLog(entries) {
  if (!entries.length) return;
  const box = $('console-lines');

  for (const entry of entries) {
    box.append(el('div', {
      className: `ds-console__line ds-anim-enter ${entry.dir === 'info' ? 'ds-console__line--info' : ''}`,
    },
    el('span', { className: 'ds-console__time' }, entry.time),
    `  ${ARROWS[entry.dir] ?? '•'} ${entry.text}   `,
    entry.note && el('span', { className: 'ds-console__note' }, entry.note)));
  }
  while (box.children.length > MAX_LINES) box.firstElementChild.remove();
}
