import { EFFORTS, type Effort, type ModelId } from '../api/assistant.ts';
import { isRecord, type Schemas } from '../api/client.ts';
import { PROFILE_IDS, type ProfileId } from '../api/strategies.ts';
import { oneOf } from '../components/formatNumber.ts';

/**
 * Settings › Agents and Claude (DEF7, ADR 0134), in the settings document's own names. Every
 * default is the app's behaviour before DEF7; the copies here are checked against the backend's
 * model (`app.models.settings`, `agentSettings.test.ts`). The sanitizers keep exactly what the
 * backend accepts, so a save is never refused for a value of these sections.
 */

export type Limits = Schemas['Limits'];
export type ProfileLimits = Required<Schemas['ProfileLimits']>;
export type Agents = Required<Omit<Schemas['Agents'], 'limits'>> & { limits: ProfileLimits };
export type ClaudeTask = { model: ModelId; effort: Effort };
export type ClaudeTaskId =
  'translate' | 'ideas' | 'research' | 'leaderboard' | 'reviews' | 'why' | 'chat';
export type ClaudeSettings = Record<ClaudeTaskId, ClaudeTask> & {
  max_tokens: number;
  budget_usd: number | null;
  chat_tool_calls: number;
  chat_proposals: number;
  chat_research_a_day: number;
  chat_kept: number;
};

export const MODEL_IDS = [
  'claude-opus-5-5',
  'claude-sonnet-5-5',
  'claude-haiku-5-5',
] as const satisfies readonly ModelId[];
export const CLAUDE_TASKS: readonly (readonly [ClaudeTaskId, string])[] = [
  ['translate', 'Strategy text to rules'],
  ['ideas', 'Ideas'],
  ['research', 'Research'],
  ['leaderboard', 'Leaderboard'],
  ['reviews', 'Agent reviews'],
  ['why', 'Why this ticket'],
  ['chat', 'Chat'],
];
export const POLL_CHOICES = [10, 15, 30, 60, 120] as const;

/** [min, max] of each number, as the backend's model says. */
export const AGENT_RANGES = {
  account_capital: [0, 1e12],
  target_volatility_pct: [0, 100],
  recommendations: [1, 20],
  board_capital: [0, 1e12],
  board_target_volatility_pct: [0, 100],
  background_from: [0, 23],
  background_hours: [1, 24],
  min_events: [10, 1_000],
  epv_gam: [1, 100],
  epv_up: [1, 100],
  epv_down: [1, 100],
} as const;
export const CLAUDE_RANGES = {
  max_tokens: [4_000, 21_000],
  budget_usd: [1, 1_000],
  chat_tool_calls: [1, 20],
  chat_proposals: [1, 10],
  chat_research_a_day: [0, 50],
  chat_kept: [20, 1_000],
} as const;
/** The chat's limits (DEF12), each a whole number. */
const CHAT_LIMITS = [
  'chat_tool_calls',
  'chat_proposals',
  'chat_research_a_day',
  'chat_kept',
] as const;
/** Each limit's [min, max]; the percentages above the minimum, not at it. */
export const LIMIT_RANGES = {
  max_exposure_pct: [0, 100],
  max_symbol_pct: [0, 100],
  max_positions: [1, 50],
  daily_loss_pct: [0, 100],
  kill_drawdown_pct: [0, 100],
} as const;

type AgentRanged = keyof typeof AGENT_RANGES;
const WHOLE: readonly string[] = [
  ...CHAT_LIMITS,
  'recommendations',
  'background_from',
  'background_hours',
  'min_events',
  'max_tokens',
  'max_positions',
];
/** Above the minimum, not at it. */
const ABOVE: readonly string[] = [
  'account_capital',
  'target_volatility_pct',
  'board_capital',
  'board_target_volatility_pct',
  'max_exposure_pct',
  'max_symbol_pct',
  'daily_loss_pct',
  'kill_drawdown_pct',
];

export const DEFAULT_LIMITS: ProfileLimits = {
  day: {
    max_exposure_pct: 100,
    max_symbol_pct: 25,
    max_positions: 8,
    daily_loss_pct: 2,
    kill_drawdown_pct: 10,
  },
  swing: {
    max_exposure_pct: 100,
    max_symbol_pct: 25,
    max_positions: 10,
    daily_loss_pct: 3,
    kill_drawdown_pct: 15,
  },
  position: {
    max_exposure_pct: 100,
    max_symbol_pct: 25,
    max_positions: 12,
    daily_loss_pct: null,
    kill_drawdown_pct: 20,
  },
  long_term: {
    max_exposure_pct: 100,
    max_symbol_pct: 30,
    max_positions: 12,
    daily_loss_pct: null,
    kill_drawdown_pct: 25,
  },
};

export const AGENTS_DEFAULTS: Agents = {
  account_capital: 100_000,
  limits: DEFAULT_LIMITS,
  target_volatility_pct: 10,
  recommendations: 5,
  board_capital: 100_000,
  board_target_volatility_pct: 10,
  show_filter: true,
  poll_s: 30,
  background_always: true,
  background_from: 15,
  background_hours: 9,
  min_events: 50,
  epv_gam: 10,
  epv_up: 12,
  epv_down: 8,
};

const TASK_DEFAULT: ClaudeTask = { model: 'claude-opus-5-5', effort: 'medium' };
export const CLAUDE_DEFAULTS: ClaudeSettings = {
  translate: TASK_DEFAULT,
  ideas: TASK_DEFAULT,
  research: TASK_DEFAULT,
  leaderboard: TASK_DEFAULT,
  reviews: TASK_DEFAULT,
  why: TASK_DEFAULT,
  chat: TASK_DEFAULT,
  max_tokens: 16_000,
  budget_usd: null,
  chat_tool_calls: 8,
  chat_proposals: 5,
  chat_research_a_day: 10,
  chat_kept: 200,
};

/** `v` when it is a number the backend takes for `key` in [lo, hi], else undefined. */
function inRange(key: string, [lo, hi]: readonly [number, number], v: unknown) {
  if (typeof v !== 'number' || !Number.isFinite(v) || v > hi) return undefined;
  if (ABOVE.includes(key) ? v <= lo : v < lo) return undefined;
  return WHOLE.includes(key) && !Number.isInteger(v) ? undefined : v;
}

const ranged = (key: AgentRanged, v: unknown) => inRange(key, AGENT_RANGES[key], v);

function limits(raw: unknown, fallback: Limits): Limits {
  if (!isRecord(raw)) return fallback;
  const out = { ...fallback };
  for (const key of Object.keys(LIMIT_RANGES) as (keyof typeof LIMIT_RANGES)[]) {
    const v = raw[key];
    out[key] = v === null ? null : (inRange(key, LIMIT_RANGES[key], v) ?? fallback[key] ?? null);
  }
  return out;
}

export function sanitizeAgents(raw: unknown): Agents {
  const r = isRecord(raw) ? raw : {};
  const D = AGENTS_DEFAULTS;
  const l = isRecord(r['limits']) ? r['limits'] : {};
  const epv = {
    epv_gam: ranged('epv_gam', r['epv_gam']) ?? D.epv_gam,
    epv_up: ranged('epv_up', r['epv_up']) ?? D.epv_up,
    epv_down: ranged('epv_down', r['epv_down']) ?? D.epv_down,
  };
  return {
    account_capital: ranged('account_capital', r['account_capital']) ?? D.account_capital,
    limits: Object.fromEntries(
      PROFILE_IDS.map((p) => [p, limits(l[p], D.limits[p])]),
    ) as ProfileLimits,
    target_volatility_pct:
      ranged('target_volatility_pct', r['target_volatility_pct']) ?? D.target_volatility_pct,
    recommendations: ranged('recommendations', r['recommendations']) ?? D.recommendations,
    board_capital: ranged('board_capital', r['board_capital']) ?? D.board_capital,
    board_target_volatility_pct:
      ranged('board_target_volatility_pct', r['board_target_volatility_pct']) ??
      D.board_target_volatility_pct,
    show_filter: r['show_filter'] !== false,
    poll_s: POLL_CHOICES.find((c) => c === r['poll_s']) ?? D.poll_s,
    background_always: r['background_always'] !== false,
    background_from: ranged('background_from', r['background_from']) ?? D.background_from,
    background_hours: ranged('background_hours', r['background_hours']) ?? D.background_hours,
    min_events: ranged('min_events', r['min_events']) ?? D.min_events,
    // The backend's hysteresis: down <= GAM <= up, else the three defaults.
    ...(epv.epv_down <= epv.epv_gam && epv.epv_gam <= epv.epv_up
      ? epv
      : { epv_gam: D.epv_gam, epv_up: D.epv_up, epv_down: D.epv_down }),
  };
}

function task(raw: unknown): ClaudeTask {
  const r = isRecord(raw) ? raw : {};
  return {
    model: oneOf(MODEL_IDS, r['model'], TASK_DEFAULT.model),
    effort: oneOf(EFFORTS, r['effort'], TASK_DEFAULT.effort),
  };
}

export function sanitizeClaude(raw: unknown): ClaudeSettings {
  const r = isRecord(raw) ? raw : {};
  const budget = r['budget_usd'];
  return {
    translate: task(r['translate']),
    ideas: task(r['ideas']),
    research: task(r['research']),
    leaderboard: task(r['leaderboard']),
    reviews: task(r['reviews']),
    why: task(r['why']),
    chat: task(r['chat']),
    max_tokens:
      inRange('max_tokens', CLAUDE_RANGES.max_tokens, r['max_tokens']) ??
      CLAUDE_DEFAULTS.max_tokens,
    budget_usd: inRange('budget_usd', CLAUDE_RANGES.budget_usd, budget) ?? null,
    ...(Object.fromEntries(
      CHAT_LIMITS.map((k) => [k, inRange(k, CLAUDE_RANGES[k], r[k]) ?? CLAUDE_DEFAULTS[k]]),
    ) as Pick<ClaudeSettings, (typeof CHAT_LIMITS)[number]>),
  };
}

/** The strictest of several profiles' limits (a portfolio's), as the backend's `strictest`:
 *  each limit the lowest of those on, off only when every profile has it off. */
export function strictest(table: ProfileLimits, profiles: readonly ProfileId[]): Limits {
  const keys = Object.keys(LIMIT_RANGES) as (keyof typeof LIMIT_RANGES)[];
  return Object.fromEntries(
    keys.map((k) => {
      const on = profiles.map((p) => table[p][k]).filter((v): v is number => v != null);
      return [k, on.length === 0 ? null : Math.min(...on)];
    }),
  );
}
