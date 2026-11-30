import css from './tokens.css?raw';

// V6-1..V6-4: WCAG AA contrast of the text tokens in every theme × accent the app offers.
// A tiny resolver for this file's own syntax: hex, rgb(r g b / a%), var(), color-mix(in srgb, …).

const THEMES = ['dark', 'light', 'midnight', 'graphite', 'amber', 'paper'];
const ACCENTS = ['blue', 'purple', 'teal', 'amber'];

type Rgba = [number, number, number, number];

const blocks = [
  ...css
    .replace(/\/\*[\s\S]*?\*\//g, '')
    .replace(/@media[^{]*\{(?:[^{}]*\{[^}]*\})*[^}]*\}/g, '')
    .matchAll(/([^{}]+)\{([^}]*)\}/g),
].map(([, selectors = '', body = '']) => ({
  selectors: selectors.split(',').map((s) => s.trim()),
  decls: [...body.matchAll(/(--[\w-]+):\s*([^;]+);/g)].map(([, k = '', v = '']) => [k, v] as const),
}));

function tokens(theme: string, accent: string): Map<string, string> {
  const attrs: Record<string, string> = { theme, accent };
  const matches = (sel: string): boolean =>
    sel === ':root' ||
    [...sel.matchAll(/\[data-(\w+)='(\w+)'\]/g)].every(([, k = '', v]) => attrs[k] === v);
  const out = new Map<string, string>();
  for (const b of blocks)
    if (b.selectors.some(matches)) for (const [k, v] of b.decls) out.set(k, v);
  return out;
}

function color(value: string, vars: Map<string, string>): Rgba {
  const v = value.trim();
  const ref = /^var\((--[\w-]+)\)$/.exec(v);
  if (ref) return color(vars.get(ref[1] ?? '') ?? '', vars);
  const hex = /^#([0-9a-f]{6})$/i.exec(v);
  if (hex) {
    const n = parseInt(hex[1] ?? '', 16);
    return [n >> 16, (n >> 8) & 255, n & 255, 1];
  }
  const rgb = /^rgb\((\d+) (\d+) (\d+) \/ (\d+)%\)$/.exec(v);
  if (rgb) return [Number(rgb[1]), Number(rgb[2]), Number(rgb[3]), Number(rgb[4]) / 100];
  const mix = /^color-mix\(in srgb, (.+) (\d+)%, (.+)\)$/.exec(v);
  if (mix) {
    const [a, p, b] = [color(mix[1] ?? '', vars), Number(mix[2]) / 100, color(mix[3] ?? '', vars)];
    return [0, 1, 2].map((i) => (a[i] ?? 0) * p + (b[i] ?? 0) * (1 - p)).concat(1) as Rgba;
  }
  throw new Error(`cannot resolve ${v}`);
}

const over = (top: Rgba, under: Rgba): Rgba =>
  [0, 1, 2].map((i) => (top[i] ?? 0) * top[3] + (under[i] ?? 0) * (1 - top[3])).concat(1) as Rgba;

function contrast(a: Rgba, b: Rgba): number {
  const lum = (c: Rgba) =>
    [0, 1, 2]
      .map((i) => (c[i] ?? 0) / 255)
      .map((x) => (x <= 0.03928 ? x / 12.92 : ((x + 0.055) / 1.055) ** 2.4))
      .reduce((s, x, i) => s + x * ([0.2126, 0.7152, 0.0722][i] ?? 0), 0);
  const [hi, lo] = [lum(a), lum(b)].sort((x, y) => y - x);
  return ((hi ?? 0) + 0.05) / ((lo ?? 0) + 0.05);
}

const SURFACES = ['--color-bg', '--color-surface', '--color-surface-raised', '--color-hover'];
// A selected row's soft accent replaces the hover colour, so it lies on the other three.
const PANELS = SURFACES.slice(0, 3);

describe.each(THEMES.flatMap((t) => ACCENTS.map((a) => [t, a])))('%s theme, %s accent', (t, a) => {
  const vars = tokens(t, a);
  const c = (name: string) => color(`var(${name})`, vars);
  const grounds = () => [
    ...SURFACES.map((s) => [s, c(s)] as const),
    ...PANELS.map((s) => [`accent-soft on ${s}`, over(c('--color-accent-soft'), c(s))] as const),
  ];

  it.each([
    '--color-text',
    '--color-text-muted',
    '--color-accent-text',
    '--color-up-text',
    '--color-down-text',
  ])('%s keeps 4.5:1 on every surface', (text) => {
    for (const [name, ground] of grounds())
      expect(contrast(c(text), ground), `${text} on ${name}`).toBeGreaterThanOrEqual(4.5);
  });

  it('the focus ring keeps 3:1 on every surface', () => {
    for (const s of SURFACES)
      expect(contrast(c('--color-focus'), c(s)), s).toBeGreaterThanOrEqual(3);
  });

  it('text on the accent and danger buttons keeps 4.5:1, at rest and on hover', () => {
    for (const bg of ['--color-accent', '--color-accent-hover'])
      expect(contrast(c('--color-on-accent'), c(bg)), bg).toBeGreaterThanOrEqual(4.5);
    for (const bg of ['--color-danger', '--color-danger-hover'])
      expect(contrast(c('--color-on-danger'), c(bg)), bg).toBeGreaterThanOrEqual(4.5);
  });
});
