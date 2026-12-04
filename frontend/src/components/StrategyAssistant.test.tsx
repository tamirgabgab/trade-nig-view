import { screen, waitFor } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { describe, expect, it, vi } from 'vitest';

import type { TranslateResult } from '../api/assistant.ts';
import type { RulesStrategy } from '../api/strategies.ts';
import { jsonResponse, renderWithQuery, stubApi } from '../test/render.tsx';
import { StrategyAssistant } from './StrategyAssistant.tsx';

const INFO = {
  enabled: true,
  models: [
    { id: 'claude-opus-5-5', label: 'Claude Opus 5.5' },
    { id: 'claude-sonnet-5-5', label: 'Claude Sonnet 5.5' },
    { id: 'claude-haiku-5-5', label: 'Claude Haiku 5.5' },
  ],
};

const STRATEGY: RulesStrategy = {
  kind: 'rules',
  profile: 'position',
  description: '',
  indicators: [{ id: 'rsi', params: { length: 14 }, interval: null }],
  long: {
    entry: [
      [{ left: { indicator: 0, output: 'rsi', ago: 0 }, op: 'lt', right: { value: 30, ago: 0 } }],
    ],
    exit: [],
    entry_fill: 'next_open',
    exit_fill: 'next_open',
  },
  short: { entry: [], exit: [], entry_fill: 'next_open', exit_fill: 'next_open' },
  filters: [],
};

const RUN = { symbol: 'AAPL', interval: '1D' as const, start: '2015-01-01', end: null };

function answer(over: Partial<TranslateResult['translation']> = {}, history = 2): TranslateResult {
  return {
    translation: {
      understood: 'קנייה כשה-RSI מתחת ל-30',
      assumptions: ['RSI of 14 bars'],
      questions: ['When to leave?'],
      name: 'RSI 30',
      strategy: STRATEGY,
      python: null,
      run: RUN,
      ...over,
    },
    history: Array.from({ length: history }, (_, i) => ({
      role: i % 2 === 0 ? ('user' as const) : ('assistant' as const),
      text: `turn ${String(i)}`,
    })),
    usage: {
      model: 'claude-opus-5-5',
      calls: 2,
      input_tokens: 9120,
      output_tokens: 2840,
      cache_read_tokens: 3000,
      cache_write_tokens: 0,
      cost_usd: 0.0941,
    },
  };
}

describe('StrategyAssistant', () => {
  it('says how to turn Claude on when there is no key', async () => {
    stubApi({ '/api/assistant': { body: { enabled: false, models: INFO.models } } });
    renderWithQuery(<StrategyAssistant onUse={vi.fn()} />);
    expect(await screen.findByText(/Claude is off/)).toBeInTheDocument();
    expect(screen.getByRole('link', { name: 'How to turn it on' })).toHaveAttribute(
      'href',
      '#guide-getting-started#keys',
    );
    expect(screen.queryByRole('button', { name: 'Translate' })).toBeNull();
  });

  it('translates, takes the strategy and sends a correction in the same conversation', async () => {
    const posted: unknown[] = [];
    const replies = [answer(), answer({ name: 'RSI 25' }, 4)];
    stubApi({
      '/api/assistant': { body: INFO },
      '/api/assistant/translate': (_url, init) => {
        posted.push(JSON.parse(init?.body as string));
        return jsonResponse(replies.shift());
      },
    });
    const onUse = vi.fn();
    const user = userEvent.setup();
    renderWithQuery(<StrategyAssistant onUse={onUse} />);
    await screen.findByRole('option', { name: 'Claude Sonnet 5.5' });
    const translate = screen.getByRole('button', { name: 'Translate' });
    expect(translate).toBeDisabled(); // nothing written yet
    await user.type(screen.getByLabelText('In your own words'), 'תקנה כשה-RSI מתחת ל-30');
    await user.click(translate);

    const shown = await screen.findByRole('region', { name: "Claude's answer" });
    expect(shown).toHaveTextContent('קנייה כשה-RSI מתחת ל-30');
    expect(shown).toHaveTextContent('RSI of 14 bars');
    expect(shown).toHaveTextContent('When to leave?');
    expect(shown).toHaveTextContent('Run on AAPL, 1D bars, from 01/01/2015 to the last bar.');
    expect(shown).toHaveTextContent(
      '9,120 in · 2,840 out · 3,000 from cache · about $0.09 · Claude Opus 5.5 · corrected once',
    );
    expect(posted[0]).toMatchObject({
      text: 'תקנה כשה-RSI מתחת ל-30',
      model: 'claude-opus-5-5',
      effort: 'medium',
      history: [],
    });

    await user.click(screen.getByRole('button', { name: 'Use this strategy' }));
    expect(onUse).toHaveBeenCalledWith(STRATEGY, 'RSI 30', RUN);

    // A correction continues the conversation, with the model and effort chosen now.
    await user.selectOptions(screen.getByLabelText('Model'), 'claude-sonnet-5-5');
    await user.selectOptions(screen.getByLabelText('Effort'), 'high');
    await user.type(screen.getByLabelText('A correction'), 'לא, 25');
    await user.click(screen.getByRole('button', { name: 'Send correction' }));
    await waitFor(() => {
      expect(posted).toHaveLength(2);
    });
    expect(posted[1]).toMatchObject({
      text: 'לא, 25',
      model: 'claude-sonnet-5-5',
      effort: 'high',
      history: answer().history,
    });
    await user.click(screen.getByRole('button', { name: 'Start over' }));
    expect(screen.getByRole('button', { name: 'Translate' })).toBeInTheDocument();
    expect(screen.queryByRole('region', { name: "Claude's answer" })).toBeNull();
  });

  it('saves a proposed Python file only after it was read, then takes it in', async () => {
    const code = 'def signals(bars, params, ind):\n    return {}\n';
    const saved: unknown[] = [];
    stubApi({
      '/api/assistant': { body: INFO },
      '/api/assistant/translate': {
        body: answer({
          strategy: null,
          python: { module: 'up_days', profile: 'position', code },
        }),
      },
      '/api/strategies/python': (_url, init) => {
        saved.push(JSON.parse(init?.body as string));
        return Promise.resolve(new Response(null, { status: 201 }));
      },
    });
    const user = userEvent.setup();
    const onUse = vi.fn();
    renderWithQuery(<StrategyAssistant onUse={onUse} />);
    await screen.findByRole('option', { name: 'Claude Opus 5.5' });
    await user.type(screen.getByLabelText('In your own words'), 'something rules cannot say');
    await user.click(screen.getByRole('button', { name: 'Translate' }));
    expect(await screen.findByLabelText('Proposed Python file')).toHaveTextContent('def signals');
    expect(screen.queryByRole('button', { name: 'Use this strategy' })).toBeNull();
    expect(
      screen.getByText(
        'For the position profile, run on AAPL, 1D bars, from 01/01/2015 to the last bar.',
      ),
    ).toBeInTheDocument();
    const save = screen.getByRole('button', { name: 'Save to strategies/' });
    expect(save).toBeDisabled();
    await user.click(screen.getByLabelText('I have read this code'));
    await user.click(save);
    expect(await screen.findByText(/Saved strategies\/up_days.py/)).toBeInTheDocument();
    expect(saved).toEqual([{ module: 'up_days', code, confirmed: true }]);
    expect(onUse).toHaveBeenCalledWith(
      { kind: 'python', profile: 'position', module: 'up_days', description: '', params: {} },
      'up_days',
      RUN,
    );
  });

  it("shows Claude's error", async () => {
    stubApi({
      '/api/assistant': { body: INFO },
      '/api/assistant/translate': {
        status: 422,
        body: {
          title: 'x',
          status: 422,
          detail: 'Claude declined this request',
          code: 'claude_answer',
        },
      },
    });
    const user = userEvent.setup();
    renderWithQuery(<StrategyAssistant onUse={vi.fn()} />);
    await screen.findByRole('option', { name: 'Claude Opus 5.5' });
    await user.type(screen.getByLabelText('In your own words'), 'x');
    await user.click(screen.getByRole('button', { name: 'Translate' }));
    expect(await screen.findByRole('alert')).toHaveTextContent('Claude declined this request');
  });

  it('stops a conversation at 20 answers and lets a failed status be retried', async () => {
    let calls = 0;
    stubApi({
      '/api/assistant': () => {
        calls += 1;
        return calls === 1 ? jsonResponse({ detail: 'backend starting' }, 503) : jsonResponse(INFO);
      },
      '/api/assistant/translate': { body: answer({}, 40) },
    });
    const user = userEvent.setup();
    renderWithQuery(<StrategyAssistant onUse={vi.fn()} />);
    expect(await screen.findByRole('alert')).toHaveTextContent('backend starting');
    await user.click(screen.getByRole('button', { name: 'Retry' }));
    await screen.findByRole('option', { name: 'Claude Opus 5.5' });
    await user.type(screen.getByLabelText('In your own words'), 'x');
    await user.click(screen.getByRole('button', { name: 'Translate' }));
    expect(await screen.findByText(/This conversation is long/)).toBeInTheDocument();
    await user.type(screen.getByLabelText('A correction'), 'y');
    expect(screen.getByRole('button', { name: 'Send correction' })).toBeDisabled();
  });
});
