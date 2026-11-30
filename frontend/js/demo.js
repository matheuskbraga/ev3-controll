// Simulador do backend para abrir a interface no navegador, sem Python e sem robô.
// Imita backend/api.py de forma simplificada.

const KEYS = {
  KeyW: 'forward', ArrowUp: 'forward', KeyS: 'backward', ArrowDown: 'backward',
  KeyA: 'left', ArrowLeft: 'left', KeyD: 'right', ArrowRight: 'right',
  Space: 'brake', KeyH: 'horn', KeyE: 'aux_forward', KeyQ: 'aux_backward',
  Equal: 'speed_up', NumpadAdd: 'speed_up', KeyR: 'speed_up',
  Minus: 'speed_down', NumpadSubtract: 'speed_down', KeyF: 'speed_down',
};

export function createDemoBackend() {
  const levels = [30, 50, 75, 100];
  const down = new Set();
  const held = new Set();
  const log = [];
  let level = 1;
  let logId = 0;
  let status = 'disconnected';
  let port = null;

  const now = () => new Date().toTimeString().slice(0, 8) + '.000';
  const addLog = (dir, text, note = '') => log.push({ id: ++logId, time: now(), dir, text, note });
  const names = () => new Set([...down].map((code) => KEYS[code]).concat([...held]));

  return {
    async info() {
      return { version: 'demo', motors: { left: 'B', right: 'C', aux: 'A' }, levels, keys: Object.keys(KEYS) };
    },
    async scan() {
      await new Promise((r) => setTimeout(r, 600));
      return [
        { device: 'mock', kind: 'ok', title: 'EV3 simulado', detail: 'modo demonstração do navegador', selectable: true, recommended: true },
        { device: 'COM4', kind: 'incoming', title: 'COM4', detail: 'porta de entrada — não serve para conectar', selectable: false, recommended: false },
      ];
    },
    async connect(p) {
      port = p; status = 'connecting';
      setTimeout(() => { status = 'connected'; addLog('info', "conectado a 'SIMULADO' · bateria 7.9 V"); }, 500);
    },
    async disconnect() { port = null; status = 'disconnected'; },
    async key(code, isDown) { if (!KEYS[code]) return false; isDown ? down.add(code) : down.delete(code); return true; },
    async release_keys() { down.clear(); held.clear(); },
    async hold(action, isDown) { isDown ? held.add(action) : held.delete(action); },
    async press(action) { addLog('tx', '0d 00 .. 94 01 ..', action); },
    async set_level(i) { level = Math.max(0, Math.min(levels.length - 1, i)); },
    async state(since = 0) {
      const n = names();
      const throttle = n.has('forward') - n.has('backward');
      const steering = n.has('right') - n.has('left');
      const brake = n.has('brake');
      let left = throttle + steering * 0.6;
      let right = throttle - steering * 0.6;
      const scale = Math.max(1, Math.abs(left), Math.abs(right));
      const max = brake ? 0 : levels[level];
      left = Math.round((left / scale) * max);
      right = Math.round((right / scale) * max);
      const aux = brake ? 0 : 50 * (n.has('aux_forward') - n.has('aux_backward'));
      return {
        connection: { status, port, name: status === 'connected' ? 'SIMULADO' : '', battery: status === 'connected' ? 7.9 : null, message: '' },
        motors: { left: { port: 'B', speed: left }, right: { port: 'C', speed: right }, aux: { port: 'A', speed: aux } },
        brake, level, levels,
        input: { throttle, steering, source: down.size ? 'Teclado' : '' },
        inputs: [{ name: 'Teclado', profile: '' }],
        log: log.filter((e) => e.id > since),
      };
    },
  };
}
