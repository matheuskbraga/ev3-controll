// Abas Controle / Motores. Só alterna o que está visível; o estado vem do backend.

const TABS = [
  { button: 'tab-btn-control', panel: 'tab-control', name: 'control' },
  { button: 'tab-btn-motors', panel: 'tab-motors', name: 'motors' },
];

export function mountTabs() {
  const select = (tab) => {
    for (const other of TABS) {
      const selected = other === tab;
      document.getElementById(other.button).setAttribute('aria-selected', String(selected));
      document.getElementById(other.panel).hidden = !selected;
    }
    document.body.dataset.tab = tab.name; // o CSS usa para esconder o console na aba Motores
  };

  for (const tab of TABS) {
    const button = document.getElementById(tab.button);
    button.addEventListener('click', () => select(tab));
    // Setas esquerda/direita trocam de aba (padrão de acessibilidade para abas)
    button.addEventListener('keydown', (event) => {
      if (event.key !== 'ArrowLeft' && event.key !== 'ArrowRight') return;
      const next = TABS[(TABS.indexOf(tab) + (event.key === 'ArrowRight' ? 1 : TABS.length - 1)) % TABS.length];
      select(next);
      document.getElementById(next.button).focus();
      event.stopPropagation();
    });
  }
  // index.html#motors abre direto na aba Motores.
  select(TABS.find((tab) => location.hash === `#${tab.name}`) ?? TABS[0]);
}
