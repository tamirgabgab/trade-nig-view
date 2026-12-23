import { renderToStaticMarkup } from 'react-dom/server';
import Markdown from 'react-markdown';
import rehypeKatex from 'rehype-katex';
import remarkGfm from 'remark-gfm';
import remarkMath from 'remark-math';

import { parseGlossary, TERMS } from './learnLinks.ts';

// Every learn page, through the drawer's own Markdown pipeline: KaTeX marks a formula it cannot
// parse with `katex-error` instead of throwing, so the test looks for that class.
const PAGES = import.meta.glob<string>('../../../docs/indicators/*.md', {
  query: '?raw',
  import: 'default',
  eager: true,
});

describe('learn pages', () => {
  it('finds the pages', () => {
    expect(Object.keys(PAGES).length).toBeGreaterThan(20);
  });

  it.each(Object.entries(PAGES))('%s: every formula renders with KaTeX', (_, markdown) => {
    const html = renderToStaticMarkup(
      <Markdown remarkPlugins={[remarkGfm, remarkMath]} rehypePlugins={[rehypeKatex]}>
        {markdown}
      </Markdown>,
    );
    const errors = [...html.matchAll(/class="katex-error"[^>]*title="([^"]*)"/g)].map((m) => m[1]);
    expect(errors).toEqual([]);
  });

  // FL1 (ADR 0245): the definition is shown as plain text, so its paragraph holds no TeX.
  it('every label in TERMS has a definition in words in the glossary', () => {
    const entries = parseGlossary(PAGES['../../../docs/indicators/glossary.md'] ?? '');
    const without = Object.entries(TERMS).filter(
      ([, id]) => !/^[^\\]+$/.test(entries.get(id) ?? ''),
    );
    expect(without).toEqual([]);
  });
});
