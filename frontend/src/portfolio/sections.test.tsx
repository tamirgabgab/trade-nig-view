import { readdirSync, readFileSync } from 'node:fs';

import { act, render, screen } from '@testing-library/react';
import { useRef } from 'react';

import { useUiStore } from '../store/uiStore.ts';
import { PORTFOLIO_SECTIONS } from './sections.ts';
import { useSectionGo } from './useSectionGo.ts';

describe('the sections Ctrl+K goes to (WV3)', () => {
  it('are all on the Portfolio, with a heading', () => {
    const source = readdirSync('src/portfolio')
      .filter((f) => f.endsWith('.tsx') && !f.endsWith('.test.tsx'))
      .map((f) => readFileSync(`src/portfolio/${f}`, 'utf8'))
      .join('\n');
    const missing = PORTFOLIO_SECTIONS.map(([, name]) => name).filter((name) => {
      const quoted = name.replaceAll(/[.*+?^${}()|[\]\\]/g, '\\$&');
      return !new RegExp(
        `<section [^>]*aria-label="${quoted}"[^>]*>\\s*(<div [^>]*>\\s*)?<h2`,
      ).test(source);
    });
    expect(missing).toEqual([]);
  });

  it('is gone to once it is drawn, and only once', async () => {
    useUiStore.setState(useUiStore.getInitialState());
    function Page({ drawn }: { drawn: boolean }) {
      const page = useRef<HTMLDivElement>(null);
      useSectionGo(page);
      return (
        <div ref={page}>
          {drawn && (
            <section aria-label="Theses">
              <h2>Why you hold them</h2>
            </section>
          )}
        </div>
      );
    }
    const { rerender } = render(<Page drawn={false} />);
    act(() => {
      useUiStore.getState().openRow({ place: 'portfolio', id: 'Theses', tab: 'holdings' });
    });
    expect(useUiStore.getState()).toMatchObject({
      view: 'portfolio',
      pageTabs: { portfolio: 'holdings' },
      rowGo: { id: 'Theses' },
    });
    rerender(<Page drawn />);
    await vi.waitFor(() => {
      expect(screen.getByRole('heading')).toHaveFocus();
    });
    expect(useUiStore.getState().rowGo).toBeNull();
  });
});
