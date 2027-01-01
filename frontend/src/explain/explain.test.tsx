/** Where a number comes from (WV8): each step the page builds makes its number again from the parts
 *  it shows, and the window's way through them. */
import { act, fireEvent, render, screen, waitFor, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';

import type { Fact } from '../api/explain.ts';
import { withLivePrice } from '../api/live.ts';
import { parseQuotes, parseSymbols } from '../api/market.ts';
import { setAmountsHidden } from '../components/formatNumber.ts';
import { dayFacts, holdingTotal, sumFact, type HoldingRow } from '../portfolio/holdingRows.tsx';
import { closeExplain, useExplainStore } from '../store/explainStore.ts';
import { useUiStore } from '../store/uiStore.ts';
import { jsonResponse, QUOTES, renderWithQuery, stubApi, SYMBOLS } from '../test/render.tsx';
import { Explained } from './Explained.tsx';
import { ExplainLayer } from './ExplainLayer.tsx';
import { copyOf, factText, rowsOf } from './explainView.ts';
import { quoteFacts } from './quoteFacts.ts';

/** The number a fact's parts make, by hand. */
function again({ how, parts = [] }: Fact): number {
  const [first = NaN, ...rest] = parts.map((p) => p.value);
  if (how === 'sum') return rest.reduce((s, v) => s + v, first);
  if (how === 'difference') return rest.reduce((s, v) => s - v, first);
  if (how === 'percent') return (100 * first) / (rest[0] ?? NaN);
  throw new Error(`The page builds no ${String(how)}`);
}
function check(fact: Fact): void {
  if (fact.how) expect(fact.value).toBeCloseTo(again(fact), 9);
  else expect(fact.source ?? fact.ask, fact.label).toBeTruthy();
  fact.parts?.forEach(check);
}

const APPLE = parseSymbols(SYMBOLS).find((s) => s.symbol === 'AAPL');
const [QUOTE] = parseQuotes([
  { ...QUOTES[1], previous: 349.21, previous_time: '2026-11-19', source: 'yahoo' },
]);
if (APPLE === undefined || QUOTE === undefined) throw new Error('no AAPL');

describe('a quote taken apart', () => {
  it('is its close, the one before it, and their change', () => {
    const { last, change, percent } = quoteFacts(APPLE, QUOTE, 'UTC');
    for (const fact of [last, change]) check(fact as Fact);
    expect(last).toMatchObject({ value: 342.56, source: 'Yahoo', day: '2026-11-20' });
    expect(change?.parts?.[1]).toMatchObject({ value: 349.21, day: '2026-11-19' });
    expect(percent?.value).toBe(QUOTE.changePct);
    expect(factText(change as Fact)).toBe('−6.65');
  });

  it('is a live trade against the close it is of, and says when', () => {
    const at = Date.parse('2026-11-21T15:00:00Z') / 1000;
    const tick = { symbol: 'AAPL', time: at, price: 350, regular: true, day: '2026-11-21' };
    const live = withLivePrice(QUOTE, tick, at);
    const { last, change, percent } = quoteFacts(APPLE, live, 'UTC');
    for (const fact of [last, change, percent]) check(fact as Fact);
    expect(last?.label).toBe('Last trade');
    expect(last?.source).toMatch(/^IEX, live, at 15:00:00 /);
    expect(change?.parts?.[1]).toMatchObject({ value: 342.56, day: '2026-11-20' });
    const coin = quoteFacts({ ...APPLE, type: 'crypto' }, live, 'UTC');
    expect(coin.last?.source).toMatch(/^Alpaca crypto, live, at /);
  });

  it('is no close while today’s session is open', () => {
    vi.useFakeTimers({ toFake: ['Date'], now: Date.parse('2026-11-20T15:00:00Z') });
    expect(quoteFacts(APPLE, QUOTE, 'UTC').last).toMatchObject({
      label: 'Last price',
      source: 'Yahoo, the session so far',
    });
    vi.setSystemTime(Date.parse('2026-11-20T21:30:00Z'));
    expect(quoteFacts(APPLE, QUOTE, 'UTC').last?.label).toBe('Last close');
    vi.useRealTimers();
  });

  it('says what is old and why', () => {
    vi.useFakeTimers({ toFake: ['Date'], now: Date.parse('2026-11-22T12:00:00') });
    expect(quoteFacts(APPLE, QUOTE, 'UTC').last?.mark).toBeUndefined();
    expect(quoteFacts(APPLE, { ...QUOTE, stale: true }, 'UTC').last?.mark).toMatch(
      /refresh failed/,
    );
    vi.setSystemTime(Date.parse('2026-12-22T12:00:00'));
    expect(quoteFacts(APPLE, QUOTE, 'UTC').last?.mark).toBe('Old: there is no newer close');
    vi.useRealTimers();
  });
});

const row = (symbol: string, value: number, gain: number | null): HoldingRow =>
  ({
    account_id: 1,
    symbol,
    account: 'Bank',
    value,
    gain,
    cost_ils: value - (gain ?? 0),
    weight: value / 100,
    day: { amount: value / 50, base: value },
  }) as HoldingRow;
const ROWS = [row('AAPL', 6000, 1000), row('LOST', 1000, null), row('TEVA.TA', 3000, -500)];

describe('a total of the holdings taken apart', () => {
  it('is the sum of its rows, each asked of the backend when it is opened', () => {
    const value = sumFact('Value', 'value', ROWS, (r) => r.value);
    check(value);
    expect(value.value).toBe(10_000);
    expect(value.parts?.[0]).toMatchObject({
      label: 'AAPL, Bank',
      ask: { number: 'value', account_id: 1, symbol: 'AAPL' },
    });
    const day = dayFacts('Day’s change', ROWS);
    check(day.of);
    check(day.percent);
    expect(day.percent.value).toBeCloseTo(2, 12);
  });

  it('is on each total of the table', async () => {
    const total = holdingTotal(ROWS);
    renderWithQuery(
      <>
        <ExplainLayer />
        {Object.entries(total).map(([column, cell]) => (
          <p key={column} data-testid={column}>
            {cell}
          </p>
        ))}
      </>,
    );
    for (const column of Object.keys(total)) {
      for (const at of screen.getByTestId(column).querySelectorAll('[data-explained]')) {
        fireEvent.click(at, { altKey: true });
        const shown = useExplainStore.getState().shown;
        check(shown?.of as Fact);
        const result = (await screen.findByRole('dialog')).querySelector('[data-result]');
        expect(result, column).toHaveTextContent(at.textContent);
      }
    }
  });
});

const many: Fact = {
  label: 'Many',
  value: 36,
  kind: 'money',
  currency: 'ILS',
  how: 'sum',
  parts: [1, 2, 3, 4, 5, 6, 7, 8].map((n) => ({
    label: `Row ${String(n)}`,
    value: n,
    kind: 'money',
    currency: 'ILS',
    source: 'Your ledger',
    day: '2026-11-20',
  })),
};

it('shows a long sum’s largest rows and one for the rest, which still make it', () => {
  const { rows, rest } = rowsOf(many, false);
  expect(rows.map((r) => r.value)).toEqual([8, 7, 6, 5, 4]);
  expect(rest).toMatchObject({ label: 'The other 3 rows', value: 6 });
  expect(rowsOf(many, true)).toEqual({ rows: many.parts, rest: null });
  const returns = many.parts?.map((p): Fact => ({ ...p, kind: 'percent' }));
  const chain = rowsOf({ ...many, how: 'chain', ...(returns && { parts: returns }) }, false);
  expect(chain.rest?.value).toBeCloseTo((1.01 * 1.02 * 1.03 - 1) * 100, 12);
});

it('copies the step at full precision, every row of it', () => {
  const third: Fact = { label: 'Third', value: 1 / 3, kind: 'rate', source: 'Bank of Israel' };
  const text = copyOf({
    ...many,
    parts: [...(many.parts ?? []), third],
    notes: ['LOST: no price'],
  });
  const lines = text.split('\n').map((l) => l.split('\t'));
  expect(lines).toHaveLength(1 + 1 + 1 + 9 + 1);
  expect(lines.at(-2)).toEqual(['Third', '0.33333333333333', '', 'Bank of Israel', '', '']);
  expect(lines[3]).toEqual(['Row 1', '1', 'ILS', 'Your ledger', '2026-11-20', '']);
});

describe('the window', () => {
  const WORTH: Fact = {
    label: 'Value of AAPL',
    value: 200,
    kind: 'money',
    currency: 'ILS',
    how: 'product',
    parts: [
      {
        label: 'Units',
        value: 2,
        kind: 'quantity',
        source: 'Your ledger',
        day: '2026-01-05',
        link: { to: 'day', id: '2026-01-05' },
      },
      { label: 'Close', value: 100, kind: 'price', currency: 'ILS', provider: 'yahoo' },
    ],
  };
  const total = sumFact('Value', 'value', [row('AAPL', 200, 0)], (r) => r.value);

  function show(value = 200) {
    const asked: string[] = [];
    const clicked = vi.fn();
    stubApi({
      '/api/ledger/explain': (url) => {
        asked.push(url.search);
        return jsonResponse(WORTH);
      },
    });
    const { client } = renderWithQuery(
      <>
        <button type="button" onClick={clicked}>
          Row{' '}
          <Explained of={{ number: 'value', account_id: 1, symbol: 'AAPL' }} value={value}>
            ₪200.00
          </Explained>
        </button>
        <Explained of={total} value={200}>
          the total
        </Explained>
        <Explained of={{ number: 'price' }} value={null}>
          —
        </Explained>
        <ExplainLayer />
      </>,
    );
    return { asked, clicked, client, number: screen.getByText('₪200.00') };
  }

  afterEach(() => {
    act(() => {
      closeExplain();
      useExplainStore.setState({ mode: false });
    });
    setAmountsHidden(false);
  });

  it('opens with Alt and a click, not with a click, and what the number is in does not hear it', async () => {
    const { asked, clicked, number } = show();
    fireEvent.click(number);
    expect(clicked).toHaveBeenCalledOnce();
    expect(screen.queryByRole('dialog')).toBeNull();
    fireEvent.click(number, { altKey: true });
    expect(clicked).toHaveBeenCalledOnce();
    const box = await screen.findByRole('dialog', { name: 'Where Value of AAPL comes from' });
    expect(asked).toEqual(['?number=value&account_id=1&symbol=AAPL']);
    expect(box.querySelector('[data-result]')).toHaveTextContent('₪200.00');
    expect(within(box).getByText('= Units × Close')).toBeVisible();
    expect(within(box).getByText('Yahoo')).toBeVisible();
    await userEvent.click(within(box).getByRole('button', { name: 'Open the page of 05/01/2026' }));
    expect(useUiStore.getState()).toMatchObject({ view: 'day' });
    expect(screen.queryByRole('dialog')).toBeNull();
  });

  it('steps into a part and back, and Esc closes it', async () => {
    show();
    fireEvent.click(screen.getByText('the total'), { altKey: true });
    await userEvent.click(await screen.findByRole('button', { name: /AAPL, Bank/ }));
    expect(await screen.findByText('= Units × Close')).toBeVisible();
    await userEvent.click(screen.getByRole('button', { name: 'Back' }));
    expect(screen.getByRole('button', { name: /AAPL, Bank/ })).toBeVisible();
    expect(screen.queryByRole('button', { name: 'Back' })).toBeNull();
    await userEvent.keyboard('{Escape}');
    expect(screen.queryByRole('dialog')).toBeNull();
  });

  it('reads the page again when the page’s number is older than the explanation’s', async () => {
    const { client, number } = show(150);
    const again = vi.spyOn(client, 'invalidateQueries');
    fireEvent.click(number, { altKey: true });
    await waitFor(() => {
      expect(again).toHaveBeenCalledWith({ queryKey: ['ledger', 'overview'] });
    });
    // Net worth's rows are of two of them: read again together, or they would not add up (WV9).
    expect(again).toHaveBeenCalledWith({ queryKey: ['ledger', 'performance'] });
    expect(again).toHaveBeenCalledWith({ queryKey: ['ledger', 'if-sold'] });
    expect(again).toHaveBeenCalledWith({ queryKey: ['ledger', 'tax-year'] });
  });

  it('Explain mode makes each number a button; Esc closes the window, then the mode', async () => {
    const { number } = show();
    await userEvent.keyboard('{Alt>}w{/Alt}');
    expect(screen.getByRole('status')).toHaveTextContent('Explain mode');
    expect(document.documentElement).toHaveAttribute('data-explain');
    expect(screen.getByText('—')).not.toHaveAttribute('role');
    act(() => {
      number.focus();
    });
    // Ctrl+Space picks the row it is in (WV3).
    await userEvent.keyboard('{Control>} {/Control}');
    expect(screen.queryByRole('dialog')).toBeNull();
    await userEvent.keyboard('{Enter}');
    await screen.findByRole('dialog');
    await userEvent.keyboard('{Escape}');
    expect(screen.queryByRole('dialog')).toBeNull();
    expect(number).toHaveFocus();
    await userEvent.keyboard('{Escape}');
    expect(screen.queryByRole('status')).toBeNull();
    expect(number).not.toHaveAttribute('role');
    expect(screen.getByRole('button', { name: /Row/ })).toHaveFocus(); // what the number is in
    expect(document.documentElement).not.toHaveAttribute('data-explain');
  });

  it('one Esc closes one thing: a dialog over the numbers first, then the mode, then the rest', () => {
    const heard = vi.fn();
    show();
    render(
      <>
        <div role="dialog">
          <input aria-label="in a dialog" onKeyDown={heard} />
        </div>
        <div role="alertdialog">
          <input aria-label="in a question" onKeyDown={heard} />
        </div>
        <input aria-label="in the page" onKeyDown={heard} />
      </>,
    );
    act(() => {
      useExplainStore.setState({ mode: true });
    });
    fireEvent.keyDown(screen.getByLabelText('in a dialog'), { key: 'Escape' });
    fireEvent.keyDown(screen.getByLabelText('in a question'), { key: 'Escape' });
    expect(heard).toHaveBeenCalledTimes(2);
    expect(useExplainStore.getState().mode).toBe(true);
    fireEvent.keyDown(screen.getByLabelText('in the page'), { key: 'Escape' });
    expect(heard).toHaveBeenCalledTimes(2); // the mode's alone
    expect(useExplainStore.getState().mode).toBe(false);
    fireEvent.keyDown(screen.getByLabelText('in the page'), { key: 'Escape' });
    expect(heard).toHaveBeenCalledTimes(3);
  });

  it('closes when its page shows another day or symbol, and under a dialog', () => {
    const { number } = show();
    for (const leave of [
      () => {
        useUiStore.getState().openPage('symbol', 'TSLA');
      },
      () => {
        useUiStore.getState().openModal('palette');
      },
    ]) {
      act(() => {
        useUiStore.setState({ view: 'symbol', pageTabs: { symbol: 'AAPL' }, modal: null });
      });
      fireEvent.click(number, { altKey: true });
      expect(useExplainStore.getState().shown).not.toBeNull();
      act(leave);
      expect(useExplainStore.getState().shown).toBeNull();
    }
    useUiStore.setState(useUiStore.getInitialState());
  });

  it('marks the numbers while Alt is held, not for AltGr, and stops when the window is left', () => {
    show();
    const root = document.documentElement;
    fireEvent.keyDown(document.body, { key: 'Alt', altKey: true });
    expect(root).toHaveAttribute('data-explain');
    fireEvent.keyUp(document.body, { key: 'Alt' });
    expect(root).not.toHaveAttribute('data-explain');
    fireEvent.keyDown(document.body, { key: 'AltGraph', altKey: true, ctrlKey: true });
    expect(root).not.toHaveAttribute('data-explain');
    fireEvent.keyDown(document.body, { key: 'Alt', altKey: true });
    fireEvent.blur(window);
    expect(root).not.toHaveAttribute('data-explain');
  });

  it('hides the amounts too, and copies none of them', async () => {
    const { number } = show();
    setAmountsHidden(true);
    fireEvent.click(number, { altKey: true });
    const box = await screen.findByRole('dialog');
    await within(box).findByText('= Units × Close');
    expect(box).not.toHaveTextContent('200');
    expect(box).toHaveTextContent('₪100.00'); // the market's price
    expect(within(box).getByRole('button', { name: 'Copy' })).toBeDisabled();
  });
});
