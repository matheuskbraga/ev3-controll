// Pequenos utilitários de DOM. Texto sempre via textContent (nunca HTML vindo de fora).

export const $ = (id) => document.getElementById(id);

/** Cria um elemento: el('span', { className: 'ds-chip' }, 'texto', outroElemento) */
export function el(tag, props = {}, ...children) {
  const node = Object.assign(document.createElement(tag), props);
  for (const child of children) {
    if (child == null || child === false) continue;
    node.append(child instanceof Node ? child : document.createTextNode(String(child)));
  }
  return node;
}

/** Número no formato brasileiro: 7.9 -> "7,9" */
export const num = (value, digits = 1) => Number(value).toFixed(digits).replace('.', ',');

/** Velocidade com sinal: 60 -> "+60", 0 -> "0" */
export const signed = (value) => (value > 0 ? `+${value}` : String(value));
