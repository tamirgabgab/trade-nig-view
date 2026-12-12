import { fireEvent, screen } from '@testing-library/react';

import type { SizeRequest } from '../api/tradeSize.ts';
import { useChartDataStore } from '../store/chartDataStore.ts';
import { useChartStore } from '../store/chartStore.ts';
import { useSetupRun } from '../store/setupRunStore.ts';
import { renderWithQuery } from '../test/render.tsx';
import { RecordDecision } from './RecordDecision.tsx';

const REQUEST = {
  symbol: 'AAPL',
  entry: 100,
  stop: 97.5,
  target: 105,
  immediate: true,
  model: false,
  account_id: null,
  edge: null,
} as unknown as SizeRequest;
const ODDS = { p: 0.43, why: null, origin_time: '2026-11-19', beats_constant: true,
               brier: 0.21, brier_constant: 0.23 }; // prettier-ignore

let posted: Record<string, unknown>[] = [];

beforeEach(() => {
  posted = [];
  useChartStore.setState({ symbol: 'AAPL', interval: '1D', adjusted: true });
  useChartDataStore.setState({ data: { bars: [{ time: '2026-11-19' }], decimals: 2 } } as never);
  useSetupRun.setState({ odds: {}, setup: null });
  vi.stubGlobal(
    'fetch',
    vi.fn((url: string, init?: RequestInit) => {
      if (url === '/api/journal/tags') {
        const tags = [{ id: 3, group: 'setup', name: 'Pullback', uses: 0 }];
        return Promise.resolve(new Response(JSON.stringify(tags)));
      }
      const body = JSON.parse(init?.body as string) as Record<string, unknown>;
      posted.push(body);
      return Promise.resolve(
        new Response(
          JSON.stringify({ time: 1, symbol: 'AAPL', entered: body['entered'], confidence: 60 }),
          { headers: { 'Content-Type': 'application/json' } },
        ),
      );
    }),
  );
});

afterEach(() => {
  vi.unstubAllGlobals();
});

const view = (replay = false) =>
  renderWithQuery(
    <RecordDecision drawingId="p" request={REQUEST} h={20} replay={replay} stale={false} />,
  );

it('asks for the user’s probability before it records', () => {
  view();
  const entered = screen.getByRole('button', { name: 'Record as entered' });
  expect(entered).toBeDisabled();
  fireEvent.change(screen.getByLabelText(/Your P\(target before stop\)/), {
    target: { value: '100' },
  });
  expect(entered).toBeDisabled();
  fireEvent.change(screen.getByLabelText(/Your P\(target before stop\)/), {
    target: { value: '60' },
  });
  expect(entered).toBeEnabled();
});

it('freezes no DT11 of a drawing whose entry is an older bar (DT16, DT-D4)', () => {
  useSetupRun.setState({
    odds: {
      p: { symbol: 'AAPL', interval: '1D', entry: 100, stop: 97.5, target: 105, h: 20,
           bar: '2026-11-19', closesAt: 0, nextClosesAt: 1, odds: { ...ODDS, origin_time: '2026-11-18' } }, // prettier-ignore
    },
  });
  view();
  expect(
    screen.getByText(/none \(the drawing's entry is not the last closed bar\)/),
  ).toBeInTheDocument();
});

it('keeps DT11 of the last closed bar while a bar is still forming (live hours)', () => {
  useChartDataStore.setState({
    data: { bars: [{ time: '2026-11-19' }, { time: '2026-11-20' }], decimals: 2 },
  } as never);
  useSetupRun.setState({
    odds: {
      p: { symbol: 'AAPL', interval: '1D', entry: 100, stop: 97.5, target: 105, h: 20,
           bar: '2026-11-20', closesAt: 0, nextClosesAt: null, odds: ODDS }, // prettier-ignore
    },
  });
  view();
  expect(screen.getByText(/43\.00%, frozen with the decision/)).toBeInTheDocument();
});

it('records with DT11’s last Run on the same drawing and bar', async () => {
  useSetupRun.setState({
    odds: {
      p: { symbol: 'AAPL', interval: '1D', entry: 100, stop: 97.5, target: 105, h: 20,
           bar: '2026-11-19', closesAt: 0, nextClosesAt: null, odds: ODDS }, // prettier-ignore
    },
  });
  view();
  expect(screen.getByText(/43\.00%, frozen with the decision/)).toBeInTheDocument();
  fireEvent.change(screen.getByLabelText(/Your P\(target before stop\)/), {
    target: { value: '60' },
  });
  fireEvent.change(screen.getByLabelText('Note'), { target: { value: ' gap and go ' } });
  fireEvent.click(screen.getByRole('button', { name: 'Record as skipped' }));
  expect(await screen.findByRole('status')).toHaveTextContent('Recorded as skipped');
  expect(posted[0]).toMatchObject({
    size: REQUEST,
    interval: '1D',
    adjusted: true,
    h: 20,
    flat_by: null,
    entered: false,
    confidence: 60,
    units: null,
    note: 'gap and go',
    odds: ODDS,
    odds_missing: null,
  });
});

it('freezes no odds after a new bar, and says why', async () => {
  useSetupRun.setState({
    odds: {
      p: { symbol: 'AAPL', interval: '1D', entry: 100, stop: 97.5, target: 105, h: 20,
           bar: '2026-11-18', closesAt: 0, nextClosesAt: null, odds: ODDS }, // prettier-ignore
    },
  });
  view();
  expect(screen.getByText(/none \(a new bar since the Odds Run\)/)).toBeInTheDocument();
  fireEvent.change(screen.getByLabelText(/Your P\(target before stop\)/), {
    target: { value: '55' },
  });
  fireEvent.change(screen.getByLabelText(/Units taken/), { target: { value: '30' } });
  fireEvent.click(screen.getByRole('button', { name: 'Record as entered' }));
  await screen.findByRole('status');
  expect(posted[0]).toMatchObject({
    entered: true,
    units: 30,
    odds: null,
    odds_missing: 'a new bar since the Odds Run',
  });
});

it('records nothing on a seconds chart', () => {
  useChartStore.setState({ interval: '10s' });
  view();
  fireEvent.change(screen.getByLabelText(/Your P\(target before stop\)/), {
    target: { value: '60' },
  });
  expect(screen.getByRole('button', { name: 'Record as entered' })).toHaveAttribute(
    'title',
    expect.stringMatching(/seconds chart/),
  );
});

it('records nothing in a Bar Replay', () => {
  view(true);
  fireEvent.change(screen.getByLabelText(/Your P\(target before stop\)/), {
    target: { value: '60' },
  });
  const entered = screen.getByRole('button', { name: 'Record as entered' });
  expect(entered).toBeDisabled();
  expect(entered).toHaveAttribute('title', expect.stringMatching(/Bar Replay/));
});

it('records the tags picked with the decision, then clears them (LP3)', async () => {
  view();
  fireEvent.change(screen.getByLabelText(/Your P\(target before stop\)/), {
    target: { value: '60' },
  });
  fireEvent.click(await screen.findByLabelText('Pullback'));
  fireEvent.click(screen.getByRole('button', { name: 'Record as entered' }));
  await vi.waitFor(() => {
    expect(posted[0]?.['tags']).toEqual([3]);
  });
  await vi.waitFor(() => {
    expect(screen.getByLabelText('Pullback')).not.toBeChecked();
  });
});
