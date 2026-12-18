import { act, fireEvent, render, screen, waitFor } from '@testing-library/react';
import userEvent from '@testing-library/user-event';

import { Reviews } from '../agents/Reviews.tsx';
import { AGENTS_DEFAULTS, CLAUDE_DEFAULTS } from '../store/agentSettings.ts';
import { useSettingsStore } from '../store/settingsStore.ts';
import { jsonResponse, renderWithQuery, stubApi } from '../test/render.tsx';
import { AgentsSettings } from './AgentsSettings.tsx';
import { ClaudeMeter } from './ClaudeMeter.tsx';
import { ClaudeSettings } from './ClaudeSettings.tsx';

const EFFORTS = ['low', 'medium', 'high', 'xhigh', 'max'];
const ON = {
  enabled: true,
  models: [
    { id: 'claude-opus-5-5', label: 'Claude Opus 5.5', efforts: EFFORTS },
    { id: 'claude-haiku-5-5', label: 'Claude Haiku 5.5', efforts: EFFORTS },
  ],
};
const MONTH = {
  month: '2026-12',
  time_zone: 'Asia/Jerusalem',
  calls: 3,
  cost_usd: 1.5,
  at_least: false,
  budget_usd: 20,
  blocked: false,
  by_task: [{ key: 'why', calls: 3, cost_usd: 1.5, at_least: false }],
  by_model: [{ key: 'claude-opus-5-5', calls: 3, cost_usd: 1.5, at_least: false }],
};

beforeEach(() => {
  useSettingsStore.setState({ agents: AGENTS_DEFAULTS, claude: CLAUDE_DEFAULTS });
});

const commit = (label: string, value: string) => {
  const field = screen.getByLabelText(label);
  fireEvent.change(field, { target: { value } });
  fireEvent.blur(field);
};

describe('Settings › Agents (DEF7)', () => {
  it('opens on today’s values and applies a change at once', async () => {
    render(<AgentsSettings />);
    expect(screen.getByLabelText('Recommendations a board')).toHaveValue(5);
    commit('Recommendations a board', '2.6'); // a whole number: rounded, never refused
    expect(useSettingsStore.getState().agents.recommendations).toBe(3);
    commit('Board capital', '50000');
    await userEvent.selectOptions(screen.getByLabelText('Checks every (seconds)'), '60');
    await userEvent.click(screen.getByLabelText('Show the meta-label filter'));
    const a = useSettingsStore.getState().agents;
    expect([a.recommendations, a.board_capital, a.poll_s, a.show_filter]).toEqual([
      3,
      50_000,
      60,
      false,
    ]);
  });

  it('edits the limits of the profile chosen, the others kept', async () => {
    render(<AgentsSettings />);
    await userEvent.selectOptions(screen.getByLabelText('Limits of'), 'day');
    await userEvent.click(screen.getByRole('checkbox', { name: 'Daily loss limit' }));
    const { limits } = useSettingsStore.getState().agents;
    expect(limits.day.daily_loss_pct).toBeNull();
    expect(limits.position).toEqual(AGENTS_DEFAULTS.limits.position);
  });

  it('holds each EPV between the others', () => {
    render(<AgentsSettings />);
    commit('Events a variable for GAM', '13'); // above "up" (12): refused
    expect(useSettingsStore.getState().agents.epv_gam).toBe(10);
    commit('Up to GAM above', '15');
    commit('Events a variable for GAM', '13');
    expect(useSettingsStore.getState().agents).toMatchObject({ epv_gam: 13, epv_up: 15 });
  });
});

describe('Settings › Claude (DEF7)', () => {
  it('sets a task’s model and effort, the length and the budget, and shows the month', async () => {
    stubApi({ '/api/assistant': { body: ON }, '/api/assistant/usage': { body: MONTH } });
    renderWithQuery(<ClaudeSettings />);
    await screen.findAllByRole('option', { name: 'Claude Haiku 5.5' });
    const why = screen.getByRole('group', { name: 'Why this ticket' });
    await userEvent.selectOptions(why.querySelectorAll('select')[0] as Element, 'claude-haiku-5-5');
    await userEvent.selectOptions(why.querySelectorAll('select')[1] as Element, 'max');
    commit('Longest answer, tokens', '8000');
    await userEvent.click(screen.getByLabelText('Stop Claude above a monthly budget'));
    const c = useSettingsStore.getState().claude;
    expect([c.why, c.translate, c.max_tokens, c.budget_usd]).toEqual([
      { model: 'claude-haiku-5-5', effort: 'max' },
      CLAUDE_DEFAULTS.translate,
      8_000,
      20,
    ]);
    expect(await screen.findByText(/\$1\.50 of \$20\.00 · 3 calls/)).toBeInTheDocument();
    expect(screen.getByRole('table', { name: 'Task' })).toHaveTextContent('Why this ticket3$1.50');
    expect(screen.getByRole('table', { name: 'Model' })).toHaveTextContent('Claude Opus 5.5');
  });
});

describe('the meter under a Claude button (DEF7)', () => {
  it('says the month, and above the budget that no call goes', async () => {
    useSettingsStore.setState({ claude: { ...CLAUDE_DEFAULTS, budget_usd: 20 } });
    stubApi({ '/api/assistant/usage': { body: MONTH } });
    const { unmount } = renderWithQuery(<ClaudeMeter pending={false} />);
    expect(await screen.findByText('This month: $1.50 of $20.00 · 3 calls')).toBeInTheDocument();
    unmount();
    stubApi({ '/api/assistant/usage': { body: { ...MONTH, cost_usd: 21 } } });
    renderWithQuery(<ClaudeMeter pending={false} />);
    expect(await screen.findByRole('alert')).toHaveTextContent(
      'This month’s Claude budget ($20.00) is spent',
    );
  });

  it('a picker starts at its task’s model and effort, and follows Settings', async () => {
    useSettingsStore.setState({
      claude: { ...CLAUDE_DEFAULTS, reviews: { model: 'claude-haiku-5-5', effort: 'medium' } },
    });
    let sent: unknown = null;
    stubApi({
      '/api/assistant': { body: ON },
      '/api/assistant/usage': { body: MONTH },
      '/api/reviews': { body: [] },
      '/api/reviews/position': (_url, init) => {
        sent = JSON.parse(init?.body as string);
        return jsonResponse({ detail: 'no' }, 500);
      },
    });
    renderWithQuery(<Reviews />);
    const button = await screen.findByRole('button', { name: 'Review now' });
    // open, it follows a change in Settings until the picker itself is changed
    act(() => {
      useSettingsStore.setState({
        claude: { ...CLAUDE_DEFAULTS, reviews: { model: 'claude-haiku-5-5', effort: 'low' } },
      });
    });
    await waitFor(() => {
      expect(button).toBeEnabled();
    });
    fireEvent.click(button);
    await waitFor(() => {
      expect(sent).not.toBeNull();
    });
    expect(sent).toEqual({ model: 'claude-haiku-5-5', effort: 'low' });
  });

  it('sets the chat’s limits and says how many conversations the next one deletes (DEF12)', async () => {
    const rows = Array.from({ length: 30 }, (_, i) => ({ id: i, title: `c${String(i)}` }));
    stubApi({ '/api/assistant/conversations': { body: rows } });
    renderWithQuery(<ClaudeSettings />);
    commit('Tool calls an answer', '3');
    commit('Research runs a day', '0');
    commit('Conversations kept', '20');
    const c = useSettingsStore.getState().claude;
    expect([c.chat_tool_calls, c.chat_research_a_day, c.chat_kept]).toEqual([3, 0, 20]);
    expect(
      await screen.findByText(
        '30 conversations are kept now: the next new one deletes the oldest 11.',
      ),
    ).toBeInTheDocument();
  });
});
