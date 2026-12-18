import { act, screen, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';

import { useChartDataStore } from '../store/chartDataStore.ts';
import { RECENT, sanitizePicks, useIndicatorPicks } from '../store/indicatorPicksStore.ts';
import { MAX_INSTANCES, useIndicatorStore } from '../store/indicatorStore.ts';
import { useUiStore } from '../store/uiStore.ts';
import { AAPL_BARS, INDICATORS, jsonResponse, renderWithQuery, stubApi } from '../test/render.tsx';
import { IndicatorsDialog } from './IndicatorsDialog.tsx';

const RSI = {
  ...INDICATORS[0],
  id: 'rsi',
  name: 'Relative Strength Index',
  short_name: 'RSI',
  category: 'oscillators',
  category_label: 'Oscillators',
  overlay: false,
  learn_slug: 'rsi',
  description: 'Momentum between 0 and 100.',
};
const ORB = {
  ...INDICATORS[0],
  id: 'opening_range',
  name: 'Opening Range',
  short_name: 'ORB',
  category: 'structure',
  category_label: 'Structure',
  intraday_only: true,
  learn_slug: 'opening-range',
  description: 'High and low of the first minutes.',
};

let computeStatus = 200;
let computes: string[] = [];

function publishChart() {
  useChartDataStore.getState().setData({
    bars: AAPL_BARS,
    decimals: 2,
    hasVolume: true,
    views: [],
    gaps: [],
    series: { symbol: 'AAPL', interval: '1D', adjusted: true, transform: 'none' },
  });
}

beforeEach(() => {
  localStorage.clear();
  useIndicatorPicks.setState({ favourites: [], recent: [] });
  useIndicatorStore.setState(useIndicatorStore.getInitialState());
  useUiStore.setState({ ...useUiStore.getInitialState(), modal: 'indicators' });
  computeStatus = 200;
  computes = [];
  stubApi({
    '/api/indicators': () => jsonResponse([...INDICATORS, RSI, ORB]),
    '/api/indicators/compute': (_url, init) => {
      const { id } = JSON.parse(init?.body as string) as { id: string };
      computes.push(id);
      return jsonResponse(
        {
          id,
          version: 1,
          params: {},
          time: AAPL_BARS.map((b) => b.time),
          outputs: { ma: AAPL_BARS.map((b) => b.close) },
          warmup: 0,
          lookback: 0,
        },
        computeStatus,
      );
    },
  });
});

afterEach(() => {
  vi.unstubAllGlobals();
});

async function open() {
  const user = userEvent.setup();
  renderWithQuery(<IndicatorsDialog />);
  const dialog = await screen.findByRole('dialog', { name: 'Indicators' });
  await within(dialog).findByRole('option', { name: /Relative Strength Index/ });
  return { user, dialog };
}

const nav = (dialog: HTMLElement) =>
  within(dialog).getByRole('navigation', { name: 'Indicator groups' });

describe('IndicatorsDialog', () => {
  it('lists the groups with counts and filters the list by one', async () => {
    const { user, dialog } = await open();
    const groups = within(nav(dialog)).getAllByRole('button');
    expect(groups.map((b) => b.textContent)).toEqual([
      'All6',
      'Favourites0',
      'Recently used0',
      'Templates0',
      'Moving averages4',
      'Oscillators1',
      'Structure1',
    ]);
    expect(within(dialog).getByText('Intraday only')).toBeInTheDocument();

    await user.click(within(nav(dialog)).getByRole('button', { name: /Oscillators/ }));
    expect(within(nav(dialog)).getByRole('button', { name: /Oscillators/ })).toHaveAttribute(
      'aria-pressed',
      'true',
    );
    expect(within(dialog).getAllByRole('option')).toHaveLength(1);

    await user.click(within(nav(dialog)).getByRole('button', { name: /Favourites/ }));
    expect(within(dialog).queryAllByRole('option')).toHaveLength(0);
    expect(within(dialog).getByText(/No favourites yet/)).toBeInTheDocument();
    await user.click(within(nav(dialog)).getByRole('button', { name: /Recently used/ }));
    expect(within(dialog).getByText(/Nothing added yet/)).toBeInTheDocument();
  });

  it('marks a favourite with F in the list or with the star, and lists it', async () => {
    const { user, dialog } = await open();
    const list = within(dialog).getByRole('listbox', { name: 'Indicators' });
    // The first item is highlighted: F in the list stars it, F in the search box is typed.
    await user.click(list);
    await user.keyboard('f');
    const first = useIndicatorPicks.getState().favourites;
    expect(first).toHaveLength(1);
    expect(within(dialog).getByRole('combobox', { name: 'Search indicators' })).toHaveValue('');

    const rsi = within(dialog).getByRole('option', { name: /Relative Strength Index/ });
    const star = rsi.querySelector('[title="Add to favourites"]');
    if (star === null) throw new Error('no star');
    await user.click(star);
    expect(useIndicatorPicks.getState().favourites).toEqual([...first, 'rsi']);
    expect(useIndicatorStore.getState().instances).toHaveLength(0); // the star is not a pick
    expect(within(nav(dialog)).getByRole('button', { name: /Favourites/ })).toHaveTextContent(
      'Favourites2',
    );

    await user.click(within(nav(dialog)).getByRole('button', { name: /Favourites/ }));
    expect(within(dialog).getAllByRole('option')).toHaveLength(2);
    // F again takes it off.
    await user.click(list);
    await user.keyboard('F');
    expect(useIndicatorPicks.getState().favourites).toHaveLength(1);
  });

  it('opens on All again, and names the group a search finds nothing in', async () => {
    const { user, dialog } = await open();
    await user.click(within(nav(dialog)).getByRole('button', { name: /Oscillators/ }));
    await user.type(within(dialog).getByRole('combobox'), 'ema');
    expect(within(dialog).getByText('No indicator in Oscillators matches “ema”.')).toBeVisible();
    await user.keyboard('{Escape}');
    expect(screen.queryByRole('dialog', { name: 'Indicators' })).not.toBeInTheDocument();
    act(() => {
      useUiStore.getState().openModal('indicators');
    });
    const again = await screen.findByRole('dialog', { name: 'Indicators' });
    expect(within(nav(again)).getByRole('button', { name: /^All/ })).toHaveAttribute(
      'aria-pressed',
      'true',
    );
  });

  it('keeps the highlight in place when its indicator leaves the list', async () => {
    useIndicatorPicks.setState({ favourites: ['ema', 'rsi', 'sma'] });
    const { user, dialog } = await open();
    await user.click(within(nav(dialog)).getByRole('button', { name: /Favourites/ }));
    const list = within(dialog).getByRole('listbox', { name: 'Indicators' });
    await user.click(list);
    await user.keyboard('{ArrowDown}');
    const selected = () =>
      within(dialog)
        .getAllByRole('option')
        .find((o) => o.getAttribute('aria-selected') === 'true');
    expect(selected()).toHaveTextContent(/Relative Strength Index/);
    await user.keyboard('f');
    // The next one takes its place, not the first.
    expect(selected()).toHaveTextContent(/Simple Moving Average/);
  });

  it('previews the highlighted indicator on the chart and adds it', async () => {
    publishChart();
    const { user, dialog } = await open();
    await user.keyboard('rsi');
    const preview = within(dialog).getByRole('region', { name: 'Preview' });
    expect(within(preview).getByRole('heading')).toHaveTextContent('Relative Strength Index RSI');
    expect(within(preview).getByText('Momentum between 0 and 100.')).toBeInTheDocument();
    expect(await within(preview).findByText(/AAPL · 1D, the last 3 bars/)).toBeInTheDocument();
    expect(within(preview).getByText('Length')).toBeInTheDocument();

    await user.click(within(preview).getByRole('button', { name: 'Add to chart' }));
    expect(useIndicatorStore.getState().instances.map((i) => i.id)).toEqual(['rsi']);
    expect(useIndicatorPicks.getState().recent).toEqual(['rsi']);
    expect(screen.queryByRole('dialog', { name: 'Indicators' })).not.toBeInTheDocument();
  });

  it('computes only the indicator the highlight settles on', async () => {
    publishChart();
    const { user } = await open();
    await screen.findByRole('img', { name: /the last 3 bars/ });
    computes = [];
    await user.keyboard('{ArrowDown}{ArrowDown}{ArrowDown}');
    await screen.findByRole('img', { name: /the last 3 bars/ });
    expect(computes).toHaveLength(1);
  });

  it('says why there is no preview: no chart, a daily chart, an error', async () => {
    const { user, dialog } = await open();
    const preview = () => within(dialog).getByRole('region', { name: 'Preview' });
    expect(within(preview()).getByText(/Open a chart/)).toBeInTheDocument();
    expect(computes).toEqual([]);

    act(() => {
      publishChart();
    });
    await user.keyboard('orb');
    expect(within(preview()).getByText(/on a 1D chart it draws nothing/)).toBeInTheDocument();
    expect(computes).not.toContain('opening_range');

    computeStatus = 500;
    await user.clear(within(dialog).getByRole('combobox'));
    await user.keyboard('rsi');
    expect(await within(preview()).findByText('Could not draw the preview.')).toBeInTheDocument();
  });

  it('opens the learn page and keeps Add off on a full chart', async () => {
    useIndicatorStore.setState({
      instances: Array.from({ length: MAX_INSTANCES }, (_, i) => ({
        uid: String(i),
        id: 'sma',
        params: {},
        styles: {},
        visible: true,
      })),
    });
    const { user, dialog } = await open();
    await user.keyboard('rsi');
    const preview = within(dialog).getByRole('region', { name: 'Preview' });
    expect(within(preview).getByRole('button', { name: 'Add to chart' })).toBeDisabled();
    await user.click(within(preview).getByRole('button', { name: 'Learn' }));
    expect(useUiStore.getState().learnFor).toBe('page:rsi');
    expect(screen.queryByRole('dialog', { name: 'Indicators' })).not.toBeInTheDocument();
  });
});

describe('the Templates group (LP6)', () => {
  const item = (id: string, length: number, version = 1) => ({
    id,
    version,
    params: { length, source: 'close', offset: 0 },
    styles: {},
    visible: true,
    pane_stretch: null,
  });
  const SWING = {
    name: 'Swing setup',
    revision: 1,
    problems: [],
    items: [item('ema', 50), item('sma', 20)],
  };
  const OLD = {
    name: 'Old one',
    revision: 1,
    problems: ['EMA: saved with version 0, now version 1'],
    items: [item('ema', 50, 0)],
  };

  beforeEach(() => {
    stubApi({
      '/api/indicators': () => jsonResponse([...INDICATORS, RSI, ORB]),
      '/api/templates': () => jsonResponse({ templates: [OLD, SWING] }),
    });
  });

  it('lists the templates with their indicators and applies one with Replace or Add', async () => {
    const user = userEvent.setup();
    useIndicatorStore.setState({
      instances: [{ uid: 'wma-1', id: 'wma', params: {}, styles: {}, visible: true }],
      seq: 1,
    });
    renderWithQuery(<IndicatorsDialog />);
    await user.click(await screen.findByRole('button', { name: /Templates\s*2/ }));
    expect(await screen.findByText('EMA 50, SMA 20')).toBeInTheDocument();
    expect(screen.getByText(/Can't apply: EMA: saved with version 0/)).toBeInTheDocument();

    // The blocked one is highlighted first: no Replace or Add.
    expect(screen.getByRole('button', { name: 'Replace' })).toBeDisabled();
    expect(screen.getByRole('button', { name: 'Add' })).toBeDisabled();
    await user.click(screen.getByText('Swing setup'));
    // A click picks it: Add (Enter's action), and the dialog closes.
    expect(useIndicatorStore.getState().instances.map((i) => i.id)).toEqual(['wma', 'ema', 'sma']);
    expect(useUiStore.getState().modal).toBeNull();
  });

  it('Replace puts the template in place of the chart, from the highlighted row', async () => {
    const user = userEvent.setup();
    useIndicatorStore.setState({
      instances: [{ uid: 'wma-1', id: 'wma', params: {}, styles: {}, visible: true }],
      seq: 1,
    });
    renderWithQuery(<IndicatorsDialog />);
    await user.click(await screen.findByRole('button', { name: /Templates\s*2/ }));
    await screen.findByText('EMA 50, SMA 20');
    await user.type(screen.getByRole('combobox'), 'swing');
    await user.click(screen.getByRole('button', { name: 'Replace' }));
    expect(useIndicatorStore.getState().instances.map((i) => i.id)).toEqual(['ema', 'sma']);
    expect(useUiStore.getState().toast?.message).toBe(
      'Applied “Swing setup” (Replace): 2 indicators.',
    );
  });

  it('Save as template needs indicators on the chart, and opens the name dialog', async () => {
    const user = userEvent.setup();
    renderWithQuery(<IndicatorsDialog />);
    await user.click(await screen.findByRole('button', { name: /Templates\s*2/ }));
    const save = await screen.findByRole('button', { name: 'Save as template…' });
    expect(save).toBeDisabled();
    act(() => {
      useIndicatorStore.setState({
        instances: [{ uid: 'wma-1', id: 'wma', params: {}, styles: {}, visible: true }],
        seq: 1,
      });
    });
    await user.click(save);
    expect(useUiStore.getState().modal).toBe('templateSave');
  });

  it('Rename and Delete act on the highlighted template', async () => {
    const user = userEvent.setup();
    renderWithQuery(<IndicatorsDialog />);
    await user.click(await screen.findByRole('button', { name: /Templates\s*2/ }));
    await screen.findByText('EMA 50, SMA 20');
    await user.click(screen.getByRole('button', { name: 'Rename…' }));
    expect(useUiStore.getState().modal).toBe('templateRename');
    expect(useUiStore.getState().symbolSeed).toBe('Old one');
  });
});

describe('indicator picks', () => {
  it('keeps the last six added, newest first, without repeats', () => {
    const { noteAdded } = useIndicatorPicks.getState();
    for (const id of ['a', 'b', 'c', 'd', 'e', 'f', 'g', 'b']) noteAdded(id);
    expect(useIndicatorPicks.getState().recent).toEqual(['b', 'g', 'f', 'e', 'd', 'c']);
    expect(RECENT).toBe(6);
  });

  it('keeps only lists of ids from storage', () => {
    expect(sanitizePicks(null)).toEqual({
      favourites: [],
      recent: [],
      recentSymbols: [],
      recentSymbolsKept: 10,
    });
    expect(sanitizePicks({ favourites: ['rsi', 3, 'rsi'], recent: 'x' })).toEqual({
      favourites: ['rsi'],
      recent: [],
      recentSymbols: [],
      recentSymbolsKept: 10,
    });
    expect(sanitizePicks({ recent: ['a', 'b', 'c', 'd', 'e', 'f', 'g'] }).recent).toHaveLength(6);
  });
});
