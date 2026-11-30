// Ponto de entrada da interface: conecta ao backend, monta as partes da tela e
// atualiza tudo a cada ~50 ms com o estado vindo do Python.

import { getBackend } from './backend.js';
import { $ } from './dom.js';
import { setupKeyboard } from './keyboard.js';
import { appendLog } from './views/console.js';
import { mountDrive, renderDrive } from './views/drive.js';
import { mountHeader, renderHeader } from './views/header.js';
import { renderInputs } from './views/inputs.js';
import { mountMotors, renderMotors } from './views/motors.js';
import { mountPorts, renderPorts } from './views/ports.js';
import { mountTabs } from './views/tabs.js';

const REFRESH_MS = 50;

async function start() {
  const backend = await getBackend();
  const info = await backend.info();
  $('app-version').textContent = `versão ${info.version}`;

  mountTabs();
  mountHeader(backend);
  mountPorts(backend);
  mountDrive(backend, info);
  mountMotors(backend);
  setupKeyboard(backend, info.keys);

  let lastLogId = 0;
  const refresh = async () => {
    try {
      const state = await backend.state(lastLogId);
      renderHeader(state);
      renderPorts(state);
      renderInputs(state);
      renderDrive(state);
      renderMotors(state);
      appendLog(state.log);
      if (state.log.length) lastLogId = state.log[state.log.length - 1].id;
    } catch (error) {
      console.error(error);
    }
    setTimeout(refresh, REFRESH_MS);
  };
  refresh();
}

start();
