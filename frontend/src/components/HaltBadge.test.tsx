import { screen } from '@testing-library/react';

import type { Halt } from '../api/halts.ts';
import { renderWithQuery, stubApi } from '../test/render.tsx';
import { HaltBadge } from './HaltBadge.tsx';
import { haltText } from './haltText.ts';

// 2026-11-24 15:03:27 UTC, 10:03:27 in New York; resumed five minutes later.
const START = 1_795_532_607;
const halt = (over: Partial<Halt> = {}): Halt => ({
  symbol: 'AAPL',
  kind: 'halt',
  reason: 'News pending',
  start: START,
  end: null,
  ...over,
});
const NY = 'America/New_York';

describe('haltText', () => {
  it('says what halted the symbol, since when, and how late the statuses come', () => {
    expect(haltText(halt(), 900, NY)).toEqual([
      'Halted',
      'Halted (News pending) since 10:03:27 UTC-5; the statuses come 15 min late',
    ]);
    expect(haltText(halt({ kind: 'luld', reason: '' }), 0, 'UTC')).toEqual([
      'LULD pause',
      'LULD pause since 15:03:27 UTC+0',
    ]);
  });

  it('says when it resumed', () => {
    expect(haltText(halt({ kind: 'luld', end: START + 300 }), 0, NY)).toEqual([
      'Resumed',
      'Resumed at 10:08:27 UTC-5 after a LULD pause (News pending) from 10:03:27 UTC-5',
    ]);
  });
});

describe('HaltBadge', () => {
  const body = {
    state: 'live',
    detail: '',
    delay_s: 900,
    halts: [halt()],
  };

  it('shows the label in a row and the whole line in the legend', async () => {
    stubApi({ '/api/halts': { body } });
    const { unmount } = renderWithQuery(<HaltBadge symbol="AAPL" />);
    const row = await screen.findByTitle(/^Halted \(News pending\) since/);
    expect(row).toHaveTextContent(/^Halted: Halted \(News pending\) since/); // the rest is hidden
    unmount();
    renderWithQuery(<HaltBadge symbol="AAPL" full />);
    expect(await screen.findByTitle(/^Halted/)).toHaveTextContent(/^Halted \(News pending\) since/);
  });

  it('shows nothing for a symbol that trades', async () => {
    stubApi({ '/api/halts': { body } });
    renderWithQuery(
      <>
        <HaltBadge symbol="AAPL" />
        <HaltBadge symbol="MSFT" />
      </>,
    );
    await screen.findByTitle(/^Halted/); // the halts came: AAPL's badge, and MSFT none
    expect(screen.getAllByTitle(/./)).toHaveLength(1);
  });
});
