import { act, screen, waitFor, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';

import { goToLink } from '../components/goToLink.ts';
import { openSide } from '../components/openSide.ts';
import { parseRoute } from '../routes.ts';
import { useChartStore } from '../store/chartStore.ts';
import { useIndicatorStore } from '../store/indicatorStore.ts';
import { useUiStore } from '../store/uiStore.ts';
import { useWorkspaceStore } from '../store/workspaceStore.ts';
import { alertsBody, FIRING, PRICE_ALERT } from '../test/alertsBody.ts';
import { NEWS_BODY } from '../test/newsBody.ts';
import { jsonResponse, QUOTES, renderWithQuery, stubApi, SYMBOLS } from '../test/render.tsx';
import { PhoneAlerts } from './PhoneAlerts.tsx';
import { PhoneChartBar } from './PhoneChartBar.tsx';
import { PhonePanel } from './PhonePanel.tsx';
import { startPhoneChart } from './phoneIndicators.ts';

const shown = () => useIndicatorStore.getState().instances.map((i) => i.uid);
const LISTS = {
  watchlists: [
    { name: 'Default', sections: [{ title: 'Mine', symbols: ['AAPL', '^GSPC'] }], revision: 1 },
    { name: 'Other', sections: [{ title: '', symbols: ['^GSPC'] }], revision: 1 },
  ],
};

beforeEach(() => {
  localStorage.setItem('chartlab.phone', '1');
  useUiStore.setState(useUiStore.getInitialState());
  useChartStore.setState(useChartStore.getInitialState());
  useIndicatorStore.setState({ instances: [] });
  stubApi({
    '/api/symbols': { body: SYMBOLS },
    '/api/quotes': { body: QUOTES },
    '/api/watchlists': { body: LISTS },
    '/api/watchlists/holdings': { body: { watchlists: [] } },
  });
});
afterEach(() => {
  vi.unstubAllGlobals();
  localStorage.clear();
});

describe('the phone’s chart (PH3)', () => {
  it('starts as one chart of its own, without what the computer’s layout left there', () => {
    useWorkspaceStore.setState({ grid: '2x2', active: 2 });
    useChartStore.setState({
      symbol: 'NVDA',
      interval: '1W',
      chartType: 'line',
      scaleMode: 'log',
      compare: ['AAPL'],
      spread: true,
    });
    useIndicatorStore.getState().add('ichimoku', {});
    startPhoneChart();
    expect(useWorkspaceStore.getState()).toMatchObject({ grid: '1x1', active: 0 });
    expect(useChartStore.getState()).toMatchObject({
      symbol: 'NVDA', // the last one, as is the interval
      interval: '1W',
      chartType: 'candles',
      scaleMode: 'normal',
      compare: [],
      spread: false,
    });
    expect(shown()).toEqual([]);
  });

  it('turns six indicators on and off, one at a time under the price, and keeps them', async () => {
    const user = userEvent.setup();
    renderWithQuery(<PhoneChartBar className={undefined} />);
    await user.click(screen.getByRole('button', { name: 'Indicators' }));
    const box = (name: RegExp) => screen.getByRole('checkbox', { name });
    expect(screen.getAllByRole('checkbox')).toHaveLength(6);
    for (const name of [/^EMA 20/, /^EMA 50/, /^RSI/]) await user.click(box(name));
    expect(shown()).toEqual(['phone-ema-20', 'phone-ema-50', 'phone-rsi']);
    await user.click(box(/^MACD/)); // in RSI's place
    await user.click(box(/^EMA 50/));
    expect(shown()).toEqual(['phone-ema-20', 'phone-macd']);
    startPhoneChart(); // the next opening
    expect(shown()).toEqual(['phone-ema-20', 'phone-macd']);
  });

  it('shows a span by its range, and says whose chart library it is', async () => {
    renderWithQuery(<PhoneChartBar className={undefined} />);
    await userEvent.click(screen.getByRole('button', { name: '1 year' }));
    expect(useChartStore.getState().range).toBe('1Y');
    expect(screen.getByRole('link', { name: 'Charts by TradingView' })).toBeInTheDocument();
  });

  it('charts a symbol of a watchlist, and closes the list', async () => {
    const user = userEvent.setup();
    act(() => {
      useUiStore.getState().openSidebar('watchlist');
    });
    renderWithQuery(<PhonePanel />);
    const sheet = screen.getByRole('dialog', { name: 'Watchlist' });
    const list = await within(sheet).findByRole('region', { name: 'Mine' });
    await waitFor(() => {
      expect(within(list).getByRole('button', { name: /^AAPL/ })).toHaveTextContent(/%/);
    });
    await user.selectOptions(within(sheet).getByRole('combobox', { name: 'Watchlist' }), 'Other');
    await user.click(within(sheet).getByRole('button', { name: /^SPX/ }));
    expect(useChartStore.getState().symbol).toBe('^GSPC');
    expect(screen.queryByRole('dialog')).not.toBeInTheDocument();
  });

  it('fits the price axis again on another symbol or range, after a finger stretched it', async () => {
    renderWithQuery(<PhoneChartBar className={undefined} />);
    const fits = () => useChartStore.getState().autoScale;
    const stretch = () => {
      act(() => {
        useChartStore.getState().setAutoScale(false);
      });
      expect(fits()).toBe(false);
    };
    stretch();
    act(() => {
      useChartStore.getState().setSymbol('NVDA');
    });
    expect(fits()).toBe(true);
    stretch();
    await userEvent.click(screen.getByRole('button', { name: '1 year' }));
    expect(fits()).toBe(true);
  });

  it('shows a symbol’s headlines to read, asking for nothing the phone may not', async () => {
    const asked: string[] = [];
    stubApi({
      '/api/symbols': { body: SYMBOLS },
      '/api/news': (url) => {
        asked.push(url.pathname);
        return jsonResponse(NEWS_BODY);
      },
    });
    act(() => {
      useUiStore.getState().openSidebar('news');
    });
    renderWithQuery(<PhonePanel />);
    const sheet = screen.getByRole('dialog', { name: 'News' });
    expect(await within(sheet).findByText('After hours')).toBeVisible();
    expect(new Set(asked)).toEqual(new Set(['/api/news']));
    expect(within(sheet).queryByRole('alert')).not.toBeInTheDocument();
    expect(within(sheet).queryByRole('button', { name: /Save|seen/ })).not.toBeInTheDocument();
  });

  it('says that a tab of the computer is not there', () => {
    act(() => {
      useUiStore.getState().openSidebar('strategy');
    });
    renderWithQuery(<PhonePanel />);
    expect(screen.getByRole('dialog')).toHaveTextContent('is not on the phone');
  });
});

describe('the phone’s alerts (PH3)', () => {
  it('are a page of the phone alone, gone to at once: Back is where the link was', () => {
    const went: string[] = [];
    useUiStore.setState({ view: 'today' });
    const stop = useUiStore.subscribe((s) => went.push(s.view));
    openSide('alerts');
    stop();
    expect(went).toEqual(['alerts']);
    expect(parseRoute('#/alerts')?.view).toBe('alerts');
    localStorage.removeItem('chartlab.phone');
    expect(parseRoute('#/alerts')).toBeNull();
  });

  it('leave the chart to a message about a symbol (a follow-up, an alert that rang)', () => {
    goToLink({ symbol: 'NVDA', tab: 'alerts' });
    expect(useUiStore.getState().view).toBe('chart');
    expect(useChartStore.getState().symbol).toBe('NVDA');
    expect(useUiStore.getState().watchlist.floating).toBe(false);
  });

  it('say what rang, the newest first, then the state of each; a tap charts it', async () => {
    const older = { ...FIRING, seq: 1 };
    const newer = { ...FIRING, seq: 2, symbol: 'AAPL', title: 'AAPL crossing up 190' };
    stubApi({
      '/api/symbols': { body: SYMBOLS },
      '/api/alerts': { body: alertsBody(2, [newer, older]) },
    });
    renderWithQuery(<PhoneAlerts className={undefined} />);
    const rang = await screen.findByRole('region', { name: 'What rang' });
    const lines = within(rang).getAllByRole('button');
    expect(lines.map((l) => l.textContent)).toEqual([
      expect.stringContaining('AAPL crossing up 190'),
      expect.stringContaining('MSFT 1D: RSI 14 crosses above 70'),
    ]);
    expect(lines[1]).toHaveTextContent('431.50'); // as the computer's log says it
    expect(screen.getByRole('region', { name: 'Your alerts' })).toHaveTextContent(
      `${PRICE_ALERT.title}Active · only once`,
    );
    expect(screen.getByText('No watcher is set.')).toBeInTheDocument();
    expect(screen.queryByRole('button', { name: /Delete|Pause|Create/ })).not.toBeInTheDocument();
    await userEvent.click(lines[1] as HTMLElement);
    expect(useChartStore.getState().symbol).toBe('MSFT');
    expect(useUiStore.getState().view).toBe('chart');
  });
});
