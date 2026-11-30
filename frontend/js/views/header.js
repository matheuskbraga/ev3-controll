// Cabeçalho: selo de conexão, bateria e botão Desconectar.

import { $, num } from '../dom.js';

const STATUS = {
  connected: { pill: 'ds-pill--ok', anim: 'ds-anim-pulse' },
  connecting: { pill: 'ds-pill--busy', anim: 'ds-anim-searching' },
  error: { pill: 'ds-pill--error', anim: 'ds-anim-searching' },
  disconnected: { pill: '', anim: '' },
};

export function mountHeader(backend) {
  $('btn-disconnect').addEventListener('click', () => backend.disconnect());
}

export function renderHeader({ connection: c }) {
  const look = STATUS[c.status] ?? STATUS.disconnected;
  $('status-pill').className = `ds-pill ${look.pill}`;
  $('status-pill').querySelector('.ds-dot').className = `ds-dot ${look.anim}`;

  const texts = {
    connected: `Conectado · ${c.name} · ${c.port}`,
    connecting: `Conectando em ${c.port}…`,
    error: `Sem resposta de ${c.port} · tentando de novo`,
    disconnected: 'Desconectado',
  };
  $('status-text').textContent = texts[c.status] ?? texts.disconnected;

  $('battery').hidden = c.battery == null;
  if (c.battery != null) $('battery').textContent = `bateria ${num(c.battery)} V`;
  $('btn-disconnect').hidden = c.status === 'disconnected';
}
