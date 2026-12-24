import { fireEvent, screen } from '@testing-library/react';
import { describe, expect, it } from 'vitest';

import type { Hypothesis, Review } from '../api/claudeReviews.ts';
import { setAmountsHidden } from '../components/formatNumber.ts';
import { jsonResponse, renderWithQuery, stubApi } from '../test/render.tsx';
import { agoText, statusText } from './reviewText.ts';
import { Reviews } from './Reviews.tsx';

const HYPOTHESIS = {
  name: 'Above the EMA',
  why: 'The trend held.',
  family: 'claude_1',
  idea: 'idea_1',
  status: 'walked',
  median_dsr: 0.42,
  beat: 1,
  scored: 3,
} as unknown as Hypothesis;
const REVIEW = {
  id: 'position-1',
  profile: 'position',
  made_at: '2026-11-30T21:00:00+00:00',
  since: null,
  summary: 'After 10 sessions the account is inside its band.',
  observations: ['The sample is short.'],
  hypotheses: [HYPOTHESIS],
  symbols: { a: 'AAPL' },
  records: { a: 'Position account' },
  usage: {
    model: 'claude-opus-5-5',
    calls: 1,
    input_tokens: 1,
    output_tokens: 1,
    cache_read_tokens: 0,
    cache_write_tokens: 0,
    cost_usd: null,
  },
} as unknown as Review;
const ON = { enabled: true, models: [{ id: 'claude-opus-5-5', label: 'Claude Opus 5.5' }] };

describe('reviewText', () => {
  it('says where each hypothesis is', () => {
    expect(statusText(HYPOTHESIS, 'Position')).toBe(
      'Walked forward: median Deflated Sharpe 0.42, beat buy-and-hold on 1 of 3 symbols (out of sample)',
    );
    expect(statusText({ ...HYPOTHESIS, status: 'needs_run' }, 'Position')).toMatch(/never run/);
    expect(statusText({ ...HYPOTHESIS, status: 'waiting' }, 'Position')).toMatch(/^Waiting/);
  });

  it('counts the days since a review', () => {
    const now = Date.parse('2026-12-04T12:00:00Z');
    expect(agoText('2026-12-04T09:00:00+00:00', now)).toBe('today');
    expect(agoText('2026-12-03T09:00:00+00:00', now)).toBe('1 day ago');
    expect(agoText('2026-11-30T21:00:00+00:00', now)).toBe('3 days ago');
  });
});

describe('Reviews', () => {
  it('lists the reviews, and without Claude says how to turn it on', async () => {
    stubApi({ '/api/reviews': { body: [REVIEW] } });
    renderWithQuery(<Reviews />);
    expect(await screen.findByText(REVIEW.summary)).toBeInTheDocument();
    expect(screen.getByText(/Claude is off, so it cannot review/)).toBeInTheDocument();
    expect(screen.queryByRole('button', { name: 'Review now' })).toBeNull();
    expect(screen.getByText(/record A: Position account · symbol A: AAPL/)).toBeInTheDocument();
    expect(screen.getByText(/median Deflated Sharpe 0.42/)).toBeInTheDocument();
  });

  it('its words hide the amounts in them with Hide amounts on (QW5)', async () => {
    setAmountsHidden(true);
    stubApi({
      '/api/reviews': {
        body: [{ ...REVIEW, summary: 'The account made $1,250.00 on 40 shares.' }],
      },
    });
    renderWithQuery(<Reviews />);
    expect(await screen.findByText('The account made •••• on •••• shares.')).toBeInTheDocument();
    setAmountsHidden(false);
  });

  it('reviews now with the model and effort chosen', async () => {
    let sent: unknown = null;
    let made = false;
    stubApi({
      '/api/assistant': { body: ON },
      '/api/reviews': () => jsonResponse(made ? [REVIEW] : []),
      '/api/reviews/position': (_url, init) => {
        sent = JSON.parse(init?.body as string);
        made = true;
        return jsonResponse(REVIEW);
      },
    });
    renderWithQuery(<Reviews />);
    expect(await screen.findByText(/No review of the/)).toBeInTheDocument();
    fireEvent.click(await screen.findByRole('button', { name: 'Review now' }));
    expect(await screen.findByText(REVIEW.summary)).toBeInTheDocument();
    expect(sent).toEqual({ model: 'claude-opus-5-5', effort: 'medium' });
  });
});
