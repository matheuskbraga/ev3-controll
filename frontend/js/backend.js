// Conexão com o backend Python.
//
// No aplicativo desktop, o pywebview injeta `window.pywebview.api`, com os métodos de
// backend/api.py. Aberto direto no navegador (para mexer só na interface), usa um
// simulador com a mesma API.

import { createDemoBackend } from './demo.js';

export function getBackend() {
  return new Promise((resolve) => {
    if (window.pywebview?.api) {
      resolve(window.pywebview.api);
      return;
    }
    const timer = setTimeout(() => resolve(createDemoBackend()), 1500);
    window.addEventListener('pywebviewready', () => {
      clearTimeout(timer);
      resolve(window.pywebview.api);
    }, { once: true });
  });
}
