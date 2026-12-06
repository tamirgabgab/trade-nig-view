import { fireEvent, screen, waitFor, within } from '@testing-library/react';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';

import { useChartStore } from '../store/chartStore.ts';
import { useNewsStore } from '../store/newsStore.ts';
import { useReplayStore } from '../store/replayStore.ts';
import { useSettingsStore } from '../store/settingsStore.ts';
import { NEWS_BODY, NEWS_STUDY_BODY } from '../test/newsBody.ts';
import { jsonResponse, renderWithQuery, stubApi, SYMBOLS } from '../test/render.tsx';
import { NewsPanel } from './NewsPanel.tsx';
import { NEWS_DEFAULTS } from './newsView.ts';

/** The query strings each endpoint was asked with. */
function serve(news: unknown = NEWS_BODY) {
  const asked: { news: URLSearchParams[]; study: URLSearchParams[] } = { news: [], study: [] };
  stubApi({
    '/api/news': (url) => {
      asked.news.push(url.searchParams);
      return jsonResponse(news);
    },
    '/api/news/study': (url) => {
      asked.study.push(url.searchParams);
      return jsonResponse(NEWS_STUDY_BODY);
    },
  });
  return asked;
}

beforeEach(() => {
  useChartStore.setState({ symbol: 'AAPL', interval: '1D' });
  useReplayStore.setState({ mode: 'off', symbol: null, cursor: null });
  useNewsStore.setState({ pick: null });
});

describe('NewsPanel', () => {
  it('opens on the event study verdict, then the headlines by bar, newest first', async () => {
    serve();
    renderWithQuery(<NewsPanel />);
    const card = await screen.findByRole('region', { name: 'Headline' });
    expect(card).toHaveTextContent('Bigger moves');
    expect(card).toHaveTextContent('2.10% vs 1.30%');
    const list = await screen.findByRole('region', { name: 'Headlines by bar' });
    const groups = within(list).getAllByRole('region');
    expect(groups.map((g) => g.getAttribute('aria-label'))).toEqual([
      'After the last close',
      '19/11/2026',
    ]);
    expect(groups[1]).toHaveTextContent('2 · ×4.50 usual');
    expect(groups[1]).toHaveTextContent('Unusual');
    const link = within(groups[1] as HTMLElement).getByRole('link', { name: 'Apple guides up' });
    expect(link).toHaveAttribute('href', 'https://www.benzinga.com/2');
    expect(link).toHaveAttribute('target', '_blank');
    expect(link).toHaveAttribute('rel', 'noopener noreferrer');
  });

  it("shows the bar a click on the chart picked, until 'Show the latest'", async () => {
    const asked = serve();
    useNewsStore.setState({ pick: { symbol: 'AAPL', interval: '1D', time: '2026-11-19' } });
    renderWithQuery(<NewsPanel />);
    expect(
      await screen.findByRole('heading', { name: 'Headlines of 19/11/2026' }),
    ).toBeInTheDocument();
    expect(asked.news[0]?.get('at')).toBe(String(Date.parse('2026-11-19T00:00:00Z') / 1000));
    fireEvent.click(screen.getByRole('button', { name: 'Show the latest' }));
    expect(await screen.findByRole('heading', { name: 'Latest headlines' })).toBeInTheDocument();
    expect(useNewsStore.getState().pick).toBeNull();
  });

  it("ignores another symbol's pick", async () => {
    serve();
    useNewsStore.setState({ pick: { symbol: 'TSLA', interval: '1D', time: '2026-11-19' } });
    renderWithQuery(<NewsPanel />);
    expect(await screen.findByRole('heading', { name: 'Latest headlines' })).toBeInTheDocument();
  });

  it('asks for what came out by the replay cursor; the study only for closed days', async () => {
    const asked = serve();
    const cursor = Date.parse('2026-03-02T15:00:00Z') / 1000;
    useChartStore.setState({ interval: '1h' });
    useReplayStore.setState({ mode: 'on', symbol: 'AAPL', cursor });
    renderWithQuery(<NewsPanel />);
    await waitFor(() => {
      expect(asked.news[0]?.get('origin')).toBe(String(cursor));
    });
    // An intraday cursor's day has not closed: the study stops at the day before.
    expect(asked.study[0]?.get('origin')).toBe(
      String(Date.parse('2026-03-02T00:00:00Z') / 1000 - 1),
    );
  });

  it('has no headlines on a seconds chart, and asks for the extended hours only with them', async () => {
    const asked = serve();
    useChartStore.setState({ interval: '5s' });
    renderWithQuery(<NewsPanel />);
    expect(
      await screen.findByText('Headlines are counted on bars of 1m or longer.'),
    ).toBeInTheDocument();
    await screen.findByRole('region', { name: 'Headline' }); // the study still shows
    expect(asked.news).toEqual([]);
    expect(asked.study[0]?.get('extended')).toBeNull();
  });

  it('says why a symbol has no news', async () => {
    serve({ ...NEWS_BODY, symbol: 'TEVA.TA', offered: false, since: null, bars: [], unusual: [] });
    renderWithQuery(<NewsPanel />);
    expect(
      await screen.findByText(
        'No news for TEVA.TA: headlines come from Alpaca, for US stocks and ETFs.',
      ),
    ).toBeInTheDocument();
  });
});

/** NEWS_BODY with DT8's fields: tags, days, moves and the newest headline seen before. */
const DT8_BODY = {
  ...NEWS_BODY,
  bars: NEWS_BODY.bars.map((b) => ({
    ...b,
    headlines: b.headlines.map((h) => ({
      ...h,
      tags: h.id === 1 ? ['earnings', 'analyst'] : [],
      day: h.id === 3 ? '2025-11-21' : '2025-11-19',
    })),
  })),
  moves: [
    { day: '2025-11-19', move: -4.25, state: 'closed', age_s: null },
    { day: '2025-11-21', move: 1.5, state: 'live', age_s: 30 },
  ],
  seen: 1_763_575_000, // between 'Apple beats' and 'Apple guides up'
};

describe('NewsPanel before the trade (DT8)', () => {
  let posted: { path: string; body: unknown }[];

  beforeEach(() => {
    vi.useFakeTimers({ toFake: ['Date'] });
    vi.setSystemTime(new Date('2025-11-21T12:00:00Z'));
    useSettingsStore.setState({ news: { ...NEWS_DEFAULTS, tags: ['earnings'] } });
    posted = [];
    const keep = (url: URL, init?: RequestInit) => {
      posted.push({
        path: url.pathname,
        body: JSON.parse((init?.body as string | undefined) ?? 'null'),
      });
      return jsonResponse({ symbol: 'AAPL', time: 0 });
    };
    stubApi({
      '/api/news': () => jsonResponse(DT8_BODY),
      '/api/news/study': () => jsonResponse(NEWS_STUDY_BODY),
      '/api/news/seen': keep,
      '/api/symbols': { body: SYMBOLS },
      '/api/earnings/AAPL': (url, init) =>
        init?.method === 'PUT' ? keep(url, init) : jsonResponse({ symbol: 'AAPL', report: null }),
    });
  });

  afterEach(() => {
    vi.useRealTimers();
    useSettingsStore.setState({ news: NEWS_DEFAULTS });
  });

  const item = (name: string) => screen.getByRole('link', { name }).closest('li') as HTMLElement;

  it('marks what is new since the tab last opened, then stores the newest as seen', async () => {
    renderWithQuery(<NewsPanel />);
    await screen.findByRole('link', { name: 'Apple beats' });
    expect(within(item('After hours')).getByText('New')).toBeInTheDocument();
    expect(within(item('Apple guides up')).getByText('New')).toBeInTheDocument();
    expect(within(item('Apple beats')).queryByText('New')).toBeNull();
    await waitFor(() => {
      expect(posted).toContainEqual({
        path: '/api/news/seen',
        body: { symbol: 'AAPL', time: 1_763_690_000 },
      });
    });
    // The marks stay while the tab is open, until Mark all seen.
    fireEvent.click(screen.getByRole('button', { name: 'Mark all seen (2 new)' }));
    expect(screen.queryByText('New')).toBeNull();
  });

  it('shows each headline its day’s move, MOVING and only the tags chosen', async () => {
    renderWithQuery(<NewsPanel />);
    await screen.findByRole('link', { name: 'Apple beats' });
    const beats = item('Apple beats');
    expect(beats).toHaveTextContent('−4.25% from yesterday’s close');
    expect(within(beats).getByText('MOVING')).toBeInTheDocument();
    expect(within(beats).getByText('earnings')).toBeInTheDocument();
    expect(within(beats).queryByText('analyst')).toBeNull(); // hidden in Settings
    const late = item('After hours');
    expect(late).toHaveTextContent('+1.50% from yesterday’s close, 30 s old');
    expect(within(late).queryByText('MOVING')).toBeNull(); // under 3 %
  });

  it('a replay marks nothing new and stores nothing', async () => {
    useReplayStore.setState({ mode: 'on', symbol: 'AAPL', cursor: '2025-11-20' });
    renderWithQuery(<NewsPanel />);
    await screen.findByRole('link', { name: 'Apple beats' });
    expect(screen.queryByText('New')).toBeNull();
    expect(posted.filter((p) => p.path === '/api/news/seen')).toEqual([]);
  });

  it('saves a stock’s next earnings date and when in the day', async () => {
    renderWithQuery(<NewsPanel />);
    const form = await screen.findByRole('form', { name: 'Next earnings' });
    const date = within(form).getByRole('textbox', { name: 'Next earnings' });
    fireEvent.change(date, { target: { value: '29/01/2026' } });
    fireEvent.blur(date);
    fireEvent.change(within(form).getByRole('combobox', { name: 'When' }), {
      target: { value: 'after_close' },
    });
    fireEvent.click(within(form).getByRole('button', { name: 'Save date' }));
    await waitFor(() => {
      expect(posted).toContainEqual({
        path: '/api/earnings/AAPL',
        body: { date: '2026-01-29', when: 'after_close' },
      });
    });
  });
});
