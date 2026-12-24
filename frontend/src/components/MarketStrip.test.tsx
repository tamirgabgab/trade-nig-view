import { screen, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';

import { useChartStore } from '../store/chartStore.ts';
import { GENERAL_DEFAULTS } from '../store/generalSettings.ts';
import { useSettingsStore } from '../store/settingsStore.ts';
import { useUiStore } from '../store/uiStore.ts';
import { renderWithQuery, stubApi, QUOTES, SYMBOLS } from '../test/render.tsx';
import { MarketStrip } from './MarketStrip.tsx';
import { StripSettings } from './StripSettings.tsx';

beforeEach(() => {
  stubApi({
    '/api/symbols': {
      body: [
        ...SYMBOLS,
        { ...SYMBOLS[1], symbol: 'MS', display: 'MS' },
        { ...SYMBOLS[1], symbol: 'MSFT', display: 'MSFT' },
      ],
    },
    '/api/quotes': { body: QUOTES },
  });
  useUiStore.setState({ ...useUiStore.getInitialState(), view: 'markets' });
  useSettingsStore.setState({
    general: { ...GENERAL_DEFAULTS, strip: { show: true, symbols: ['^GSPC', 'AAPL', 'GONE'] } },
  });
});

it('shows each known symbol’s price and day’s change; a click charts it', async () => {
  renderWithQuery(<MarketStrip />);
  const strip = screen.getByRole('list', { name: 'Market strip' });
  expect(await within(strip).findByText('6,910.39')).toBeVisible();
  expect(
    within(strip)
      .getAllByRole('button')
      .map((b) => b.textContent),
  ).toEqual(['SPX 6,910.39 −3.70%', 'AAPL 342.56 −1.90%']);
  await userEvent.click(within(strip).getByRole('button', { name: /^AAPL/ }));
  expect(useChartStore.getState().symbol).toBe('AAPL');
  expect(useUiStore.getState().view).toBe('chart');
});

it('Settings replaces, removes and adds a symbol, each once', async () => {
  renderWithQuery(<StripSettings />);
  const symbols = () => useSettingsStore.getState().general.strip.symbols;
  const field = (n: number) => screen.getByRole('combobox', { name: `Symbol ${String(n)}` });
  await screen.findByDisplayValue('SPX');
  await userEvent.clear(field(2));
  await userEvent.type(field(2), 'spx'); // already there: refused
  await userEvent.tab();
  expect(symbols()).toEqual(['^GSPC', 'AAPL', 'GONE']);
  expect(field(2)).toHaveValue('AAPL');
  await userEvent.clear(field(3));
  await userEvent.tab();
  expect(symbols()).toEqual(['^GSPC', 'AAPL']);
  await userEvent.clear(field(1));
  await userEvent.keyboard('{Escape}'); // before it closes the dialog
  expect(symbols()).toEqual(['AAPL']);
  // The one empty field, typed letter by letter through another known ticker: it adds one symbol.
  expect(screen.getAllByRole('combobox')).toHaveLength(2);
  await userEvent.type(field(2), 'MSFT');
  expect(symbols()).toEqual(['AAPL', 'MSFT']);
});
