import { shades } from '../components/gainColors.ts';
import css from './tokens.css?raw';

// V6-1..V6-4: WCAG AA contrast of the text tokens in every theme × accent the app offers.
// A tiny resolver for this file's own syntax: hex, rgb(r g b / a%), var(), color-mix(in srgb, …).

const THEMES = ['dark', 'light', 'midnight', 'graphite', 'amber', 'paper', 'contrast', 'black'];
const ACCENTS = ['theme', 'blue', 'purple', 'teal', 'amber'];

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

function tokens(
  theme: string,
  accent: string,
  more: Record<string, string> = {},
): Map<string, string> {
  const attrs: Record<string, string> = { theme, accent, ...more };
  // `[data-x='y']` needs that value, a bare `[data-x]` (e.g. data-reduced) any value.
  const matches = (sel: string): boolean =>
    sel === ':root' ||
    [...sel.matchAll(/\[data-([\w-]+)(?:='([\w-]+)')?\]/g)].every(([, k = '', v]) =>
      v === undefined ? k in attrs : attrs[k] === v,
    );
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

// Colour-vision separation (G0), as the dataviz validator measures it: Euclidean distance in OKLab
// (×100) under the Machado, Oliveira and Fernandes (2009) simulation at severity 1.0.
const MACHADO = {
  protan: [
    [0.152286, 1.052583, -0.204868],
    [0.114503, 0.786281, 0.099216],
    [-0.003882, -0.048116, 1.051998],
  ],
  deutan: [
    [0.367322, 0.860646, -0.227968],
    [0.280085, 0.672501, 0.047413],
    [-0.01182, 0.04294, 0.968881],
  ],
};

function oklab(c: Rgba, kind?: keyof typeof MACHADO): number[] {
  const lin = [0, 1, 2]
    .map((i) => (c[i] ?? 0) / 255)
    .map((x) => (x <= 0.04045 ? x / 12.92 : ((x + 0.055) / 1.055) ** 2.4));
  const [r = 0, g = 0, b = 0] = kind
    ? MACHADO[kind].map((row) =>
        Math.min(
          1,
          Math.max(
            0,
            row.reduce((s, m, i) => s + m * (lin[i] ?? 0), 0),
          ),
        ),
      )
    : lin;
  const l = Math.cbrt(0.4122214708 * r + 0.5363325363 * g + 0.0514459929 * b);
  const m = Math.cbrt(0.2119034982 * r + 0.6806995451 * g + 0.1073969566 * b);
  const s = Math.cbrt(0.0883024619 * r + 0.2817188376 * g + 0.6299787005 * b);
  return [
    0.2104542553 * l + 0.793617785 * m - 0.0040720468 * s,
    1.9779984951 * l - 2.428592205 * m + 0.4505937099 * s,
    0.0259040371 * l + 0.7827717662 * m - 0.808675766 * s,
  ];
}

const deltaE = (a: Rgba, b: Rgba, kind?: keyof typeof MACHADO): number => {
  const [p, q] = [oklab(a, kind), oklab(b, kind)];
  return 100 * Math.hypot(...p.map((x, i) => x - (q[i] ?? 0)));
};

const SECTORS = Array.from({ length: 12 }, (_, i) => `--color-sector-${String(i + 1)}`);

const SERIES = Array.from({ length: 12 }, (_, i) => `--color-series-${String(i + 1)}`);

const SURFACES = ['--color-bg', '--color-surface', '--color-surface-raised', '--color-hover'];
// A selected row's soft accent replaces the hover colour, so it lies on the other three.
const PANELS = SURFACES.slice(0, 3);

describe.each(THEMES.flatMap((t) => ACCENTS.map((a) => [t, a])))('%s theme, %s accent', (t, a) => {
  const vars = tokens(t, a);
  const c = (name: string) => color(`var(${name})`, vars);
  const grounds = () => [
    ...SURFACES.map((s) => [s, c(s)] as const),
    ...PANELS.map((s) => [`accent-soft on ${s}`, over(c('--color-accent-soft'), c(s))] as const),
    // A form field's translucent fill on every panel (G0).
    ...PANELS.map((s) => [`field on ${s}`, over(c('--color-field'), c(s))] as const),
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

  it('every sector colour keeps 3:1 on every panel surface', () => {
    for (const sector of SECTORS)
      for (const s of PANELS)
        expect(contrast(c(sector), c(s)), `${sector} on ${s}`).toBeGreaterThanOrEqual(3);
  });

  it('the sector colours and the plot text keep their contrast on the quadrant tints (G4)', () => {
    for (const q of ['leading', 'weakening', 'lagging', 'improving']) {
      const tint = c(`--color-quadrant-${q}`);
      for (const sector of SECTORS)
        expect(contrast(c(sector), tint), `${sector} on ${q}`).toBeGreaterThanOrEqual(3);
      for (const text of ['--color-text-muted', '--color-text-strong', '--color-accent-text'])
        expect(contrast(c(text), tint), `${text} on ${q}`).toBeGreaterThanOrEqual(4.5);
    }
  });

  it('text keeps 4.5:1 on the strongest cell of a diverging scale (returns, correlation, map)', () => {
    for (const hue of ['--color-up', '--color-down', '--color-corr-pos', '--color-corr-neg']) {
      const cell = color(`color-mix(in srgb, var(${hue}) 45%, var(--color-bg))`, vars);
      for (const text of ['--color-text', '--color-text-strong'])
        expect(contrast(c(text), cell), `${text} on ${hue} 45%`).toBeGreaterThanOrEqual(4.5);
    }
  });

  it('neighbouring sector colours stay apart, with full and with red-green colour vision', () => {
    for (const [i, sector] of SECTORS.slice(1).entries()) {
      const [a, b] = [c(SECTORS[i] ?? ''), c(sector)];
      expect(deltaE(a, b), `${sector} normal`).toBeGreaterThanOrEqual(15);
      const cvd = Math.min(deltaE(a, b, 'protan'), deltaE(a, b, 'deutan'));
      expect(cvd, `${sector} protan/deutan`).toBeGreaterThanOrEqual(8);
    }
  });

  it('any two of the twelve series colours stay apart, red-green too, and the new ones show (MX3b)', () => {
    for (const [i, one] of SERIES.entries()) {
      for (const two of SERIES.slice(i + 1)) {
        const [a, b] = [c(one), c(two)];
        expect(deltaE(a, b), `${one} ${two} normal`).toBeGreaterThanOrEqual(12);
        const cvd = Math.min(deltaE(a, b, 'protan'), deltaE(a, b, 'deutan'));
        // Under 8, so no mark of these is told by its colour alone.
        expect(cvd, `${one} ${two} protan/deutan`).toBeGreaterThanOrEqual(5);
      }
      if (i < 4) continue; // 3 and 4 are under 3:1 on white, by their own note
      for (const s of PANELS)
        expect(contrast(c(one), c(s)), `${one} on ${s}`).toBeGreaterThanOrEqual(3);
    }
  });

  it('text on the accent and danger buttons keeps 4.5:1, at rest and on hover', () => {
    for (const bg of ['--color-accent', '--color-accent-hover'])
      expect(contrast(c('--color-on-accent'), c(bg)), bg).toBeGreaterThanOrEqual(4.5);
    for (const bg of ['--color-danger', '--color-danger-hover'])
      expect(contrast(c('--color-on-danger'), c(bg)), bg).toBeGreaterThanOrEqual(4.5);
  });
});

// DEF3 (ADR 0123): the other gain/loss pairs, and the correlation pair they bring, in every theme.
const PNL_PAIRS = ['reverse', 'blue_orange'];

describe.each(THEMES.flatMap((t) => PNL_PAIRS.map((p) => [t, p])))('%s theme, %s gains', (t, p) => {
  // App moves correlation to purple/teal under blue/orange gains.
  const vars = tokens(t, 'blue', {
    pnl: p,
    correlation: p === 'blue_orange' ? 'purple_teal' : 'blue_orange',
  });
  const c = (name: string) => color(`var(${name})`, vars);

  it('the gain and loss text keeps 4.5:1 on every surface and on a selected row', () => {
    const grounds = [
      ...SURFACES.map((s) => [s, c(s)] as const),
      ...PANELS.map((s) => [`accent-soft on ${s}`, over(c('--color-accent-soft'), c(s))] as const),
    ];
    for (const text of ['--color-up-text', '--color-down-text'])
      for (const [name, ground] of grounds)
        expect(contrast(c(text), ground), `${text} on ${name}`).toBeGreaterThanOrEqual(4.5);
  });

  it('text keeps 4.5:1 on a diverging cell and on a Strong heatmap tile (60%)', () => {
    for (const hue of ['--color-up', '--color-down', '--color-corr-pos', '--color-corr-neg']) {
      const cell = color(`color-mix(in srgb, var(${hue}) 45%, var(--color-bg))`, vars);
      for (const text of ['--color-text', '--color-text-strong'])
        expect(contrast(c(text), cell), `${text} on ${hue} 45%`).toBeGreaterThanOrEqual(4.5);
    }
    for (const hue of ['--color-up', '--color-down']) {
      const tile = color(`color-mix(in srgb, var(${hue}) 60%, var(--color-surface))`, vars);
      expect(contrast(c('--color-text-strong'), tile), `tile ${hue}`).toBeGreaterThanOrEqual(4.5);
    }
  });

  it('gains and losses stay apart from each other and from the correlation pair, red-green too', () => {
    const [up, down] = [c('--color-up'), c('--color-down')];
    expect(Math.min(deltaE(up, down, 'protan'), deltaE(up, down, 'deutan'))).toBeGreaterThan(8);
    if (p === 'blue_orange')
      for (const corr of ['--color-corr-pos', '--color-corr-neg'])
        for (const hue of [up, down]) expect(deltaE(c(corr), hue), corr).toBeGreaterThanOrEqual(15);
  });
});

// ER3: High contrast's text, and its accent, gain and loss text in every pair, at 7:1 (WCAG AAA)
// on every panel.
it.each(ACCENTS.flatMap((a) => ['green_red', ...PNL_PAIRS].map((p) => [a, p])))(
  'High contrast keeps its text at 7:1 (%s accent, %s gains)',
  (a, p) => {
    const vars = tokens('contrast', a, { pnl: p });
    for (const text of [
      '--color-text',
      '--color-text-muted',
      '--color-accent-text',
      '--color-up-text',
      '--color-down-text',
    ])
      for (const s of PANELS)
        expect(contrast(c0(text, vars), c0(s, vars)), `${text} on ${s}`).toBeGreaterThanOrEqual(7);
  },
);

it("the theme's own accent is amber on Amber terminal, terracotta on Paper, and blue elsewhere", () => {
  const own = (t: string) => c0('--color-accent', tokens(t, 'theme'));
  expect(own('amber')).toEqual(c0('--color-accent', tokens('amber', 'amber')));
  expect(own('paper')).toEqual([181, 83, 42, 1]);
  for (const t of THEMES.filter((x) => x !== 'amber' && x !== 'paper'))
    expect(own(t), t).toEqual(c0('--color-accent', tokens(t, 'blue')));
});

it('the default heatmap tile (40%) keeps the text readable in every theme', () => {
  for (const t of THEMES) {
    const vars = tokens(t, 'blue');
    for (const hue of ['--color-up', '--color-down']) {
      const tile = color(`color-mix(in srgb, var(${hue}) 40%, var(--color-surface))`, vars);
      const text = color('var(--color-text-strong)', vars);
      expect(contrast(text, tile), `${t} ${hue}`).toBeGreaterThanOrEqual(4.5);
    }
  }
});

// TY9 (ADR 0208): the breakeven map's diverging scale, as the dataviz validator checks a ramp.
it('each arm of the breakeven map steps away from the grey in lightness, and the poles stay apart', () => {
  for (const t of THEMES) {
    const vars = tokens(t, 'blue');
    const zero = color('var(--color-map-zero)', vars);
    const light = (pole: string) =>
      [0, 25, 50, 75, 100].map(
        (pct) =>
          oklab(
            color(`color-mix(in srgb, var(${pole}) ${String(pct)}%, var(--color-map-zero))`, vars),
          )[0] ?? 0,
      );
    for (const pole of ['--color-map-a', '--color-map-b']) {
      const steps = light(pole);
      const gaps = steps.slice(1).map((l, i) => l - (steps[i] ?? 0));
      const sign = Math.sign(gaps[0] ?? 0);
      for (const gap of gaps) expect(gap * sign, `${t} ${pole}`).toBeGreaterThanOrEqual(0.06);
      expect(deltaE(c0(pole, vars), zero), `${t} ${pole} from grey`).toBeGreaterThanOrEqual(15);
    }
    const [a, b] = [c0('--color-map-a', vars), c0('--color-map-b', vars)];
    expect(deltaE(a, b), `${t} normal`).toBeGreaterThanOrEqual(15);
    for (const kind of ['protan', 'deutan'] as const)
      expect(deltaE(a, b, kind), `${t} ${kind}`).toBeGreaterThanOrEqual(8);
  }
});

function c0(name: string, vars: Map<string, string>): Rgba {
  return color(`var(${name})`, vars);
}

// QW1 (ADR 0248): any colour picked in My colors is readable on every theme, measured with this
// file's own contrast and not the module's.
// The build's CSS writes a token shorter, and that is what the app reads: '#fff', '#2962ff2e'.
const built = (value: string) =>
  value
    .replace(
      /^rgb\((\d+) (\d+) (\d+) \/ (\d+)%\)$/,
      (_, ...v: string[]) =>
        `#${[...v.slice(0, 3).map(Number), Math.round(Number(v[3]) * 2.55)]
          .map((n) => n.toString(16).padStart(2, '0'))
          .join('')}`,
    )
    .replace(/^#(.)\1(.)\2(.)\3$/, '#$1$2$3');
const PICKS = ['#000000', '#ffffff', '#ffff00', '#000080', '#ff00ff', '#7f7f7f', '#089981'];
describe.each(THEMES.flatMap((t) => PICKS.map((p) => [t, p])))(
  '%s theme, %s picked',
  (t, picked) => {
    const vars = tokens(t, 'theme');
    const raw = (name: string): string => {
      const v = (vars.get(name) ?? '').trim();
      const ref = /^var\((--[\w-]+)\)$/.exec(v)?.[1];
      return ref === undefined ? v : raw(ref);
    };
    const min = t === 'contrast' ? 7 : 4.5;
    const { text, fill } = shades(picked, (name) => built(raw(name)), min);
    const c = (name: string) => c0(name, vars);

    it('as text it passes on every surface and on a selected row', () => {
      const grounds = [
        ...SURFACES.map(c),
        ...PANELS.map((s) => over(c('--color-accent-soft'), c(s))),
      ];
      for (const g of grounds) expect(contrast(color(text, vars), g)).toBeGreaterThanOrEqual(min);
    });

    it('behind a number it leaves the number readable', () => {
      for (const [share, on, words] of [
        [45, '--color-bg', '--color-text'],
        [55, '--color-surface', '--color-text'],
        [60, '--color-surface', '--color-text-strong'],
      ] as const) {
        const cell = color(`color-mix(in srgb, ${fill} ${String(share)}%, var(${on}))`, vars);
        expect(contrast(c(words), cell), `${words} on ${String(share)}%`).toBeGreaterThanOrEqual(
          4.45,
        );
      }
    });
  },
);

it('a picked colour that already reads well is left as it is', () => {
  const vars = tokens('dark', 'theme');
  expect(shades('#61beae', (n) => vars.get(n) ?? '').text).toBe('#61beae');
});
