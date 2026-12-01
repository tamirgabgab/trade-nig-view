import { fireEvent, screen, waitFor, within } from '@testing-library/react';
import { beforeEach, describe, expect, it } from 'vitest';

import { useChartStore } from '../store/chartStore.ts';
import { useNewsStore } from '../store/newsStore.ts';
import { useReplayStore } from '../store/replayStore.ts';
import { NEWS_BODY, NEWS_STUDY_BODY } from '../test/newsBody.ts';
import { jsonResponse, renderWithQuery, stubApi } from '../test/render.tsx';
import { NewsPanel } from './NewsPanel.tsx';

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
    expect(card).toHaveTextContent('2.1% vs 1.3%');
    const list = await screen.findByRole('region', { name: 'Headlines by bar' });
    const groups = within(list).getAllByRole('region');
    expect(groups.map((g) => g.getAttribute('aria-label'))).toEqual([
      'After the last close',
      'Thu 19 Nov 2026',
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
      await screen.findByRole('heading', { name: 'Headlines of Thu 19 Nov 2026' }),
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
