import { act, screen, waitFor, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';

import type { IndicatorInfo } from '../api/indicators.ts';
import { parseQuotes, parseSymbols, useSymbols } from '../api/market.ts';
import { useUiStore } from '../store/uiStore.ts';
import { alertsBody, PRICE_ALERT } from '../test/alertsBody.ts';
import {
  INDICATORS,
  jsonResponse,
  QUOTES,
  renderWithQuery,
  stubApi,
  SYMBOLS,
} from '../test/render.tsx';
import { pickedAlerts, type EachAlert } from './pickedAlerts.ts';
import { PickedAlertsDialog } from './PickedAlertsDialog.tsx';

const RSI: IndicatorInfo = {
  id: 'rsi',
  version: 1,
  name: 'Relative Strength Index',
  shortName: 'RSI',
  category: 'oscillators',
  categoryLabel: 'Oscillators',
  overlay: false,
  params: [
    {
      name: 'length',
      type: 'int',
      default: 14,
      min: 1,
      max: 500,
      step: 1,
      options: [],
      optionLabels: [],
      label: 'Length',
      activeIf: null,
      display: 'legend',
    } as unknown as IndicatorInfo['params'][number],
  ],
  outputs: [],
  levels: [],
  levelFill: null,
  learnSlug: 'rsi',
  description: '',
  intradayOnly: false,
  higherInterval: true,
};

const quotes = parseQuotes(QUOTES);
const infos = parseSymbols(SYMBOLS);
const lines = (symbols: string[], each: EachAlert) =>
  pickedAlerts(
    symbols,
    each,
    'once',
    [RSI],
    (s) => quotes.find((q) => q.symbol === s),
    (s) => infos.find((i) => i.symbol === s)?.decimals ?? 2,
  );

describe('pickedAlerts (WV3)', () => {
  it('a distance is a level of each symbol’s own price, at its own tick', () => {
    const [aapl, tsla, pound] = lines(['AAPL', 'TSLA', 'GBPUSD=X'], {
      kind: 'distance',
      way: 'down',
      pct: '10',
    });
    expect(aapl).toMatchObject({
      price: 342.56,
      level: 308.3, // 308.304
      body: {
        title: 'AAPL crossing down 308.3',
        rule: { kind: 'price', direction: 'crossing_down', level: 308.3 },
      },
    });
    expect(tsla).toMatchObject({ body: null, why: 'it has no price' });
    expect(pound?.level).toBe(1.17728); // 1.177281, at five digits
  });

  it('leaves out a level at 0 and one inside the tick, each with why', () => {
    const all = lines(['AAPL'], { kind: 'distance', way: 'down', pct: '100' });
    expect(all[0]).toMatchObject({ body: null, why: 'its level is not above 0' });
    const none = lines(['AAPL'], { kind: 'distance', way: 'up', pct: '0.001' });
    expect(none[0]).toMatchObject({ body: null, why: '0.001% is less than its tick' });
  });

  it('one condition is the same rule on every symbol, in words in its title', () => {
    const rsi = (interval: '1W' | null) => ({
      kind: 'indicator' as const,
      id: 'rsi',
      params: { length: 14 },
      output: 'rsi',
      interval,
    });
    const made = lines(['AAPL', 'TSLA'], {
      kind: 'condition',
      left: { ...rsi(null), ago: 1 },
      op: 'lt',
      right: rsi('1W'),
      interval: '1D',
    });
    expect(made.map((l) => l.body?.title)).toEqual([
      'AAPL 1D: RSI 14[1] less than RSI 14 (1W)',
      'TSLA 1D: RSI 14[1] less than RSI 14 (1W)',
    ]);
    expect(made[0]?.body?.rule).toMatchObject({
      indicators: [
        { id: 'rsi', interval: null },
        { id: 'rsi', interval: '1W' },
      ],
      condition: {
        left: { indicator: 0, output: 'rsi', ago: 1 },
        op: 'lt',
        right: { indicator: 1, output: 'rsi', ago: 0 },
      },
    });
  });
});

describe('PickedAlertsDialog (WV3)', () => {
  /** The symbols are loaded before the dialog opens, as in the app. */
  function Shell() {
    return useSymbols().data === undefined ? null : <PickedAlertsDialog />;
  }

  let posted: { alerts: { symbol: string; title: string }[] }[] = [];
  let deleted: string[] = [];

  beforeEach(() => {
    posted = [];
    deleted = [];
    useUiStore.setState(useUiStore.getInitialState());
    const made = (symbol: string, title: string, note: string | null) => ({
      ...PRICE_ALERT,
      id: `made-${symbol.slice(0, 4)}`,
      symbol,
      title,
      note,
    });
    const gone = (url: URL) => {
      deleted.push(url.pathname.split('/').at(-1) ?? '');
      return Promise.resolve(new Response(null, { status: 204 }));
    };
    stubApi({
      '/api/symbols': { body: SYMBOLS },
      '/api/quotes': { body: QUOTES },
      '/api/alerts': { body: alertsBody(0, [], []) },
      '/api/indicators': {
        body: [
          ...INDICATORS,
          // It reads minute bars alone (the daily ones have nothing for it).
          { ...INDICATORS[0], id: 'vwap', name: 'VWAP', short_name: 'VWAP', intraday_only: true },
        ],
      },
      '/api/alerts/made-AAPL': gone,
      '/api/alerts/made-GBPU': gone,
      '/api/alerts/batch': (_url, init) => {
        const body = JSON.parse(init?.body as string) as (typeof posted)[number];
        posted.push(body);
        if (body.alerts.some((a) => a.symbol === '^GSPC'))
          return jsonResponse({ title: 'No', status: 422, detail: '^GSPC: refused' }, 422);
        return jsonResponse(
          {
            alerts: body.alerts.map((a, i) =>
              made(a.symbol, a.title, i === 0 ? 'Already past it' : null),
            ),
          },
          201,
        );
      },
    });
  });

  afterEach(() => {
    vi.unstubAllGlobals();
  });

  const open = async (symbols: string[]) => {
    act(() => {
      useUiStore.getState().openPicked('pickedAlerts', symbols);
    });
    return within(await screen.findByRole('dialog'));
  };

  it('creates a level for each, leaves out one with no price, and Undo deletes them', async () => {
    const user = userEvent.setup();
    renderWithQuery(<Shell />);
    const dialog = await open(['AAPL', 'TSLA', 'GBPUSD=X']);
    expect(dialog.getByRole('button', { name: 'Create 3 alerts' })).toBeEnabled(); // a % move
    await user.selectOptions(dialog.getByLabelText('Alert'), '% from the price now');
    await user.selectOptions(dialog.getByLabelText('Side'), 'Below the price');
    await user.clear(dialog.getByLabelText('Distance'));
    expect(dialog.getByRole('alert')).toHaveTextContent('Enter a % between 0 and 100.');
    await user.type(dialog.getByLabelText('Distance'), '10');
    const levels = within(dialog.getByRole('table', { name: 'Levels' }));
    await waitFor(() => {
      expect(levels.getByRole('row', { name: /^AAPL/ })).toHaveTextContent('AAPL342.56308.30');
    });
    expect(dialog.getByText('Left out: TSLA (it has no price).')).toBeInTheDocument();
    await user.click(dialog.getByRole('button', { name: 'Create 2 alerts' }));
    await waitFor(() => {
      expect(screen.queryByRole('dialog')).toBeNull();
    });
    expect(posted[0]?.alerts.map((a) => a.title)).toEqual([
      'AAPL crossing down 308.3',
      'GBPUSD crossing down 1.17728',
    ]);
    expect(useUiStore.getState().toast?.message).toBe('Created 2 alerts. Silent today: AAPL');
    act(() => {
      useUiStore.getState().toast?.action?.run();
    });
    await waitFor(() => {
      expect(deleted).toEqual(['made-AAPL', 'made-GBPU']);
    });
  });

  it('drops what the new bars cannot read, not to send it unseen', async () => {
    const user = userEvent.setup();
    renderWithQuery(<Shell />);
    const dialog = await open(['AAPL']);
    await user.selectOptions(dialog.getByLabelText('Alert'), 'One condition for all');
    await user.selectOptions(await dialog.findByLabelText('Condition: left interval'), '1W');
    await user.selectOptions(dialog.getByLabelText('Bars'), '1M'); // no longer bars: no menu
    expect(dialog.queryByLabelText('Condition: left interval')).toBeNull();
    await user.selectOptions(dialog.getByLabelText('Bars'), '5m');
    expect(dialog.getByLabelText('Condition: left interval')).toHaveValue('');
    await user.selectOptions(dialog.getByLabelText('Condition: left'), 'ind:vwap:ma');
    await user.selectOptions(dialog.getByLabelText('Bars'), '1D'); // VWAP reads minutes alone
    await user.click(dialog.getByRole('button', { name: 'Create 1 alert' }));
    await waitFor(() => {
      expect(posted).toHaveLength(1);
    });
    expect(posted[0]?.alerts[0]).toMatchObject({
      rule: { interval: '1D', indicators: [{ id: 'rsi', interval: null }] },
    });
  });

  it('keeps the form and says which symbol was refused; more than 100 are not sent', async () => {
    const user = userEvent.setup();
    renderWithQuery(<Shell />);
    const dialog = await open(['AAPL', '^GSPC']);
    await user.click(dialog.getByRole('button', { name: 'Create 2 alerts' }));
    expect(await dialog.findByRole('alert')).toHaveTextContent('^GSPC: refused');
    act(() => {
      useUiStore.getState().openPicked(
        'pickedAlerts',
        Array.from({ length: 101 }, (_, i) => `S${String(i)}`),
      );
    });
    expect(
      await screen.findByText('ChartLab keeps 100 alerts at most: pick fewer symbols.'),
    ).toBeInTheDocument();
    expect(screen.getByRole('button', { name: 'Create 101 alerts' })).toBeDisabled();
    expect(posted).toHaveLength(1);
  });
});
