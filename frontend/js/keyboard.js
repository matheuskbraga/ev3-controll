// Teclado: manda cada tecla pressionada/solta para o backend, que decide o que ela faz
// (veja "keyboard" no config.json). Usa o código físico da tecla (KeyW, ArrowUp...),
// então funciona igual em qualquer layout de teclado.

export function setupKeyboard(backend, boundKeys) {
  const bound = new Set(boundKeys);

  const handle = (event, down) => {
    if (!bound.has(event.code) || event.ctrlKey || event.altKey || event.metaKey) return;
    event.preventDefault(); // evita rolar a página ou "clicar" no botão em foco com Espaço
    if (event.repeat) return;
    backend.key(event.code, down);
  };

  window.addEventListener('keydown', (e) => handle(e, true));
  window.addEventListener('keyup', (e) => handle(e, false));
  // Janela perdeu o foco: solta tudo para o robô não continuar andando.
  window.addEventListener('blur', () => backend.release_keys());
}
