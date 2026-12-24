/**
 * Settings › Appearance › My colors (QW1, ADR 0248): the two picked colours made readable on the
 * theme on screen. As text a colour moves toward white or black, at its own hue, until it passes
 * the contrast on every surface; behind a number it moves toward the background until the number
 * passes. The chart's own colours (`--color-up`, `--color-down`) are never touched.
 */
type Rgb = readonly [number, number, number];

const WHITE: Rgb = [255, 255, 255];
const BLACK: Rgb = [0, 0, 0];

/** '#rrggbb' or 'rgb(r g b / a%)', as styles/tokens.css writes them, or the build's shorter
 *  '#rgb' and '#rrggbbaa'; null for anything else. */
function parse(css: string): { rgb: Rgb; alpha: number } | null {
  const short = css
    .trim()
    .replace(/^#([0-9a-f]{3,4})$/i, (_, d: string) => `#${d.replace(/./g, '$&$&')}`);
  const hex = /^#([0-9a-f]{6})([0-9a-f]{2})?$/i.exec(short);
  if (hex !== null) {
    const n = parseInt(hex[1] ?? '', 16);
    return { rgb: [n >> 16, (n >> 8) & 255, n & 255], alpha: parseInt(hex[2] ?? 'ff', 16) / 255 };
  }
  const rgb = /^rgb\((\d+) (\d+) (\d+) \/ (\d+)%\)$/.exec(css.trim());
  if (rgb === null) return null;
  const [, r, g, b, a] = rgb.map(Number);
  return { rgb: [r ?? 0, g ?? 0, b ?? 0], alpha: (a ?? 0) / 100 };
}

const mix = (a: Rgb, b: Rgb, share: number): Rgb => [
  a[0] * share + b[0] * (1 - share),
  a[1] * share + b[1] * (1 - share),
  a[2] * share + b[2] * (1 - share),
];

const linear = (v: number) => (v <= 0.04045 ? v / 12.92 : ((v + 0.055) / 1.055) ** 2.4);

/** WCAG 2's contrast ratio, 1 to 21. */
function contrast(a: Rgb, b: Rgb): number {
  const light = ([r, g, x]: Rgb) =>
    0.2126 * linear(r / 255) + 0.7152 * linear(g / 255) + 0.0722 * linear(x / 255) + 0.05;
  const [p, q] = [light(a), light(b)];
  return Math.max(p, q) / Math.min(p, q);
}

const hexOf = (c: Rgb) => `#${c.map((v) => v.toString(16).padStart(2, '0')).join('')}`;

/** The first of `from` moved to `to` in 50 steps that passes; `to` itself when none before it. */
function moved(from: Rgb, to: Rgb, passes: (c: Rgb) => boolean): Rgb {
  for (let i = 50; i > 0; i--) {
    const [r, g, b] = mix(from, to, i / 50);
    const c: Rgb = [Math.round(r), Math.round(g), Math.round(b)]; // as it is written
    if (passes(c)) return c;
  }
  return to;
}

/** The surfaces a gain or a loss is written on, and those a selected row's soft accent covers. */
const PANELS = ['--color-bg', '--color-surface', '--color-surface-raised'];
const TOKENS = [
  ...PANELS,
  '--color-hover',
  '--color-accent-soft',
  '--color-text',
  '--color-text-strong',
];

/** A picked colour on the theme `read` gives the tokens of: its text and its tint. */
export function shades(
  picked: string,
  read: (token: string) => string,
  min = 4.5,
): { text: string; fill: string } {
  const at = (token: string) => parse(read(token)) ?? { rgb: BLACK, alpha: 1 };
  const color = parse(picked)?.rgb ?? BLACK;
  // Never judged against a colour that could not be read: shown as it was picked.
  if (TOKENS.some((t) => parse(read(t)) === null)) return { text: picked, fill: picked };
  const panels = PANELS.map((t) => at(t).rgb);
  const soft = at('--color-accent-soft');
  const grounds = [
    ...panels,
    at('--color-hover').rgb,
    ...panels.map((p) => mix(soft.rgb, p, soft.alpha)),
  ];
  const [bg = BLACK, surface = BLACK] = panels;
  const words = at('--color-text').rgb;
  const strong = at('--color-text-strong').rgb;
  const end = contrast(WHITE, bg) > contrast(BLACK, bg) ? WHITE : BLACK;
  return {
    text: hexOf(moved(color, end, (c) => grounds.every((g) => contrast(c, g) >= min))),
    // The strongest tints: 55% under plain text (Monthly returns), 60% under strong (a Strong tile).
    fill: hexOf(
      moved(color, bg, (c) =>
        [bg, surface].every(
          (g) => contrast(words, mix(c, g, 0.55)) >= 4.5 && contrast(strong, mix(c, g, 0.6)) >= 4.5,
        ),
      ),
    ),
  };
}

const SIDES = [
  ['gain', 'up'],
  ['loss', 'down'],
] as const;

/** Write My colors on `root` over its theme's tokens; null (a pair, or the theme's own) clears. */
export function applyGainColors(
  root: HTMLElement,
  picked: Record<'gain' | 'loss', string | null>,
): void {
  for (const [side, dir] of SIDES)
    for (const name of [`--color-${dir}-text`, `--color-${dir}-flash`, `--color-${side}-fill`])
      root.style.removeProperty(name);
  for (const [side, dir] of SIDES) {
    const color = picked[side];
    if (color === null) continue;
    const { text, fill } = shades(
      color,
      reader(root),
      root.dataset['theme'] === 'contrast' ? 7 : 4.5,
    );
    root.style.setProperty(`--color-${dir}-text`, text);
    root.style.setProperty(`--color-${dir}-flash`, `${fill}52`); // 32%, as the theme's own
    root.style.setProperty(`--color-${side}-fill`, fill);
  }
}

const reader = (root: HTMLElement) => {
  const style = getComputedStyle(root);
  return (token: string) => style.getPropertyValue(token);
};

/** OKLab (Ottosson 2020), whose straight-line distance is close to a seen difference. */
function oklab([r, g, b]: Rgb): Rgb {
  const [x, y, z] = [linear(r / 255), linear(g / 255), linear(b / 255)];
  const l = Math.cbrt(0.4122214708 * x + 0.5363325363 * y + 0.0514459929 * z);
  const m = Math.cbrt(0.2119034982 * x + 0.6806995451 * y + 0.1073969566 * z);
  const s = Math.cbrt(0.0883024619 * x + 0.2817188376 * y + 0.6299787005 * z);
  return [
    0.2104542553 * l + 0.793617785 * m - 0.0040720468 * s,
    1.9779984951 * l - 2.428592205 * m + 0.4505937099 * s,
    0.0259040371 * l + 0.7827717662 * m - 0.808675766 * s,
  ];
}

/** Two colours too close to tell apart at a glance (under 0.15 in OKLab, as the tokens' tests). */
function close(a: string, b: string): boolean {
  const [p, q] = [parse(a), parse(b)];
  if (p === null || q === null) return false;
  const [u, v] = [oklab(p.rgb), oklab(q.rgb)];
  return Math.hypot(u[0] - v[0], u[1] - v[1], u[2] - v[2]) < 0.15;
}

/** What to say of the colours as `root` shows them now: too alike, or like the correlation's. */
export function gainColorNotes(root: HTMLElement): { alike: boolean; correlation: boolean } {
  const read = reader(root);
  const corr = ['--color-corr-pos', '--color-corr-neg'].map(read);
  return {
    alike: close(read('--color-up-text'), read('--color-down-text')),
    correlation: ['--color-gain-fill', '--color-loss-fill'].some((t) =>
      corr.some((c) => close(read(t), c)),
    ),
  };
}
