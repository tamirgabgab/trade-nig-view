/// <reference types="node" />
import { readdirSync, readFileSync } from 'node:fs';
import { join } from 'node:path';

import { describe, expect, it } from 'vitest';

// UX10 (ADR 0112): text sizes come from the type roles in tokens.css, so Settings › Text size
// scales them all and nothing is smaller than the caption; the weights are 400, 500 and 600.
// Read from disk: the tests run with CSS left empty (vite.config.ts), tokens.css aside.
const SRC = join(import.meta.dirname, '..');
const sheets = Object.fromEntries(
  readdirSync(SRC, { recursive: true, encoding: 'utf8' })
    .filter((file) => file.endsWith('.css'))
    .map((file) => [file, readFileSync(join(SRC, file), 'utf8')]),
);

const declarations = (property: string) =>
  Object.entries(sheets).flatMap(([file, css]) =>
    [
      ...css.replace(/\/\*[\s\S]*?\*\//g, '').matchAll(new RegExp(`${property}:\\s*([^;]+);`, 'g')),
    ].map(([, value = '']) => `${file}: ${value.trim()}`),
  );

describe('type roles (UX10)', () => {
  it('every font size is a role, or relative to one', () => {
    const literal = declarations('font-size').filter(
      (d) => !/: (var\(--text-[a-z]+\)|[\d.]+em|inherit)$/.test(d),
    );
    expect(literal).toEqual([]);
  });

  it('every weight is 400, 500 or 600', () => {
    const other = declarations('font-weight').filter((d) => !/: (400|500|600|inherit)$/.test(d));
    expect(other).toEqual([]);
  });

  it('the roles run 11 to 24 px', () => {
    const css = sheets[join('styles', 'tokens.css')] ?? '';
    const sizes = [...css.matchAll(/--text-[a-z]+: calc\((\d+)px/g)].map(([, px]) => Number(px));
    expect(sizes).toEqual([11, 12, 13, 14, 16, 20, 24]);
  });
});
