# Design system — "Bancada"

Visual técnico e claro, como papel de projeto. CSS puro, sem dependências.

| Arquivo | Conteúdo |
|---|---|
| `tokens.css` | Cores, fontes, tamanhos, espaçamentos e durações. **Toda medida da interface vem daqui.** |
| `fonts.css` + `fonts/` | Fontes locais (o app funciona offline) |
| `motion.css` | Animações; param quando o Windows pede menos movimento |
| `components.css` | Componentes, em 9 seções numeradas no topo do arquivo |

```html
<link rel="stylesheet" href="design-system/tokens.css">
<link rel="stylesheet" href="design-system/motion.css">
<link rel="stylesheet" href="design-system/components.css">
```

## Regras

1. Nunca escreva cor, fonte, tamanho ou duração direto no HTML/JS: use as variáveis
   (`var(--color-accent)`, `var(--dur-fast)`...) ou uma classe `ds-*`.
2. O que mostra o robô em tempo real (motores, joystick) usa `--dur-fast` (120 ms).
3. Estado sempre por cor **e** texto. Alvo de clique mínimo de 44 px (`--touch`).
4. **Tela única:** a página nunca rola. Tudo cabe na janela; medidores e joystick se ajustam à
   altura disponível, e janelas baixas (< 720 px) ficam mais compactas.
5. Precisa de algo novo? Crie a classe em `components.css`, na seção certa.

## Identidade

| | |
|---|---|
| Títulos e números | Space Grotesk 700 |
| Texto e botões | IBM Plex Sans 400/600 |
| Dados técnicos | IBM Plex Mono 400/500 |
| Papel `#F3F1EC` · Grafite `#16191D` | fundo e texto, com grade de 24 px / 120 px |
| Laranja `#C2410C` | destaque e ações principais |
| Verde `#15803D` | conectado |
| Movimento | curva `(.2, .8, .2, 1)`, sem quique: 80 / 120 / 200 / 320 ms |

## Componentes

| Seção | Classes |
|---|---|
| Layout | `ds-page` (tela única), `ds-main`, `ds-stack`, `ds-overflow`, `ds-cluster`, `ds-section-head`, `ds-footer` |
| Texto | `ds-title`, `ds-eyebrow`, `ds-muted`, `ds-text-sm`, `ds-kbd` |
| Cartão | `ds-card`, `ds-topbar`, `ds-brand`, `ds-logo` |
| Botões | `ds-btn` (`--primary`, `--ghost`), `ds-actions`, `ds-segmented` |
| Estado | `ds-pill` (`--ok`, `--busy`, `--error`), `ds-dot`, `ds-chip` (`--active`), `ds-readout`, `ds-alert` (`--error`), `ds-empty`, `ds-dimmed` |
| Listas | `ds-port` (+ `__body`, `__title`, `__meta`, `__hint`), `ds-icon` |
| Tração | `ds-drive`, `ds-motor`, `ds-meter` (valor em `--value`, de -100 a 100), `ds-joystick` (`--x`/`--y`, de -1 a 1), `ds-toolbar`, `ds-field` (`--grow`) |
| Console | `ds-console` (+ `__head`, `__lines`, `__line`, `__time`, `__note`) |
| Abas e formulários | `ds-tabs`, `ds-setup`, `ds-motor-grid`, `ds-motor-card` (`--off`, `--testing`), `ds-port-badge`, `ds-choice`, `ds-form-row`, `ds-input`, `ds-range`, `ds-check`, `ds-check-row`, `ds-field--inline`, `ds-btn--sm`, `ds-savebar`, `ds-alert--ok` |
| Mecanismos | `ds-mechs`, `ds-mech` (`--active`) |
| Animação | `ds-anim-pulse` (conectado), `ds-anim-searching` (procurando), `ds-anim-enter` (linha nova) |

## Licença das fontes

Space Grotesk, IBM Plex Sans e IBM Plex Mono são distribuídas sob a
[SIL Open Font License 1.1](https://openfontlicense.org).
