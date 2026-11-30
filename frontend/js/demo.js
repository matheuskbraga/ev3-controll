// Simulador do backend para abrir a interface no navegador, sem Python e sem robô.
// Imita backend/api.py de forma simplificada.

const KEYS = {
  KeyW: 'forward', ArrowUp: 'forward', KeyS: 'backward', ArrowDown: 'backward',
  KeyA: 'left', ArrowLeft: 'left', KeyD: 'right', ArrowRight: 'right',
  Space: 'brake', KeyH: 'horn',
  KeyE: 'mech1_forward', KeyQ: 'mech1_backward', KeyC: 'mech2_forward', KeyZ: 'mech2_backward',
  Equal: 'speed_up', NumpadAdd: 'speed_up', KeyR: 'speed_up',
  Minus: 'speed_down', NumpadSubtract: 'speed_down', KeyF: 'speed_down',
};

const DEFAULT_MOTORS = {
  A: { role: 'mechanism', name: 'Garra', invert: false, speed: 50, brake: true, slot: 1 },
  B: { role: 'left', name: 'Roda esquerda', invert: false, speed: 50, brake: false, slot: 1 },
  C: { role: 'right', name: 'Roda direita', invert: false, speed: 50, brake: false, slot: 1 },
  D: { role: 'none', name: '', invert: false, speed: 50, brake: false, slot: 2 },
};

export function createDemoBackend() {
  const levels = [30, 50, 75, 100];
  const down = new Set();
  const held = new Set();
  const log = [];
  let motors = structuredClone(DEFAULT_MOTORS);
  let level = 1;
  let logId = 0;
  let status = 'disconnected';
  let port = null;
  let testing = null;

  const now = () => new Date().toTimeString().slice(0, 8) + '.000';
  const addLog = (dir, text, note = '') => log.push({ id: ++logId, time: now(), dir, text, note });
  const names = () => new Set([...down].map((code) => KEYS[code]).concat([...held]));
  const portsOf = (role) => Object.keys(motors).filter((p) => motors[p].role === role).join('');

  return {
    async info() {
      return { version: 'demo', levels, keys: Object.keys(KEYS) };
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
      setTimeout(() => { status = 'connected'; addLog('info', "conectado a 'SIMULADO' · bateria 7,9 V"); }, 500);
    },
    async disconnect() { port = null; status = 'disconnected'; },
    async key(code, isDown) { if (!KEYS[code]) return false; isDown ? down.add(code) : down.delete(code); return true; },
    async release_keys() { down.clear(); held.clear(); },
    async hold(action, isDown) { isDown ? held.add(action) : held.delete(action); },
    async press(action) { addLog('tx', '0d 00 .. 94 01 ..', action); },
    async set_level(i) { level = Math.max(0, Math.min(levels.length - 1, i)); },
    async set_motors(next) {
      motors = structuredClone(next);
      addLog('info', 'configuração de motores aplicada');
      return { ok: true, motors: structuredClone(motors) };
    },
    async test_motor(p) {
      testing = p;
      addLog('tx', `teste do motor ${p}`);
      setTimeout(() => { testing = null; }, 600);
    },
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
      const mechanisms = Object.entries(motors)
        .filter(([, m]) => m.role === 'mechanism')
        .map(([p, m]) => ({
          port: p, slot: m.slot, name: m.name || `Mecanismo ${m.slot}`,
          speed: brake ? 0 : m.speed * (n.has(`mech${m.slot}_forward`) - n.has(`mech${m.slot}_backward`)),
        }));
      return {
        connection: { status, port, name: status === 'connected' ? 'SIMULADO' : '', battery: status === 'connected' ? 7.9 : null, message: '' },
        drive: { left: { ports: portsOf('left'), speed: left }, right: { ports: portsOf('right'), speed: right }, mechanisms },
        setup: { motors: structuredClone(motors), warnings: [], testing },
        brake, level, levels,
        input: { throttle, steering, source: down.size ? 'Teclado' : '' },
        inputs: [{ name: 'Teclado', profile: '' }],
        log: log.filter((e) => e.id > since),
      };
    },
  };
}
