import { describe, expect, it } from 'vitest';

import { EFFORTS } from '../api/assistant.ts';
import openapi from '../api/openapi.json?raw';
import {
  AGENT_RANGES,
  AGENTS_DEFAULTS,
  CLAUDE_DEFAULTS,
  CLAUDE_RANGES,
  CLAUDE_TASKS,
  DEFAULT_LIMITS,
  LIMIT_RANGES,
  MODEL_IDS,
  POLL_CHOICES,
  sanitizeAgents,
  sanitizeClaude,
  strictest,
} from './agentSettings.ts';

interface Property {
  default?: unknown;
  enum?: unknown[];
  minimum?: number;
  maximum?: number;
  exclusiveMinimum?: number;
  anyOf?: Property[];
}
const schemas = (
  JSON.parse(openapi) as {
    components: { schemas: Record<string, { properties: Record<string, Property> }> };
  }
).components.schemas;
const property = (schema: string, field: string): Property => {
  const p = schemas[schema]?.properties[field];
  if (p === undefined) throw new Error(`${schema}.${field} is not in the API`);
  return p;
};
const range = (p: Property) => {
  const n = p.anyOf?.[0] ?? p;
  return [n.minimum ?? n.exclusiveMinimum, n.maximum];
};

/** The backend's model is the one source; these copies must say the same (DEF7, ADR 0134). */
describe('Agents and Claude say what the backend says', () => {
  it('every default', () => {
    for (const [field, value] of Object.entries(AGENTS_DEFAULTS)) {
      if (field === 'limits') continue;
      expect(property('Agents', field).default, field).toEqual(value);
    }
    for (const [profile, limits] of Object.entries(DEFAULT_LIMITS)) {
      const want = property('ProfileLimits', profile).default as Record<string, unknown>;
      expect({ daily_loss_pct: null, ...want }, profile).toEqual(limits);
    }
    for (const [task] of CLAUDE_TASKS) {
      expect(CLAUDE_DEFAULTS[task]).toEqual({
        model: property('ClaudeTask', 'model').default,
        effort: property('ClaudeTask', 'effort').default,
      });
    }
    expect(Object.keys(schemas['Claude']?.properties ?? {})).toEqual([
      ...CLAUDE_TASKS.map(([t]) => t),
      'max_tokens',
      'budget_usd',
      'chat_tool_calls',
      'chat_proposals',
      'chat_research_a_day',
      'chat_kept',
    ]);
    const numbers = [
      'max_tokens',
      'chat_tool_calls',
      'chat_proposals',
      'chat_research_a_day',
      'chat_kept',
    ] as const;
    for (const field of numbers) {
      expect(property('Claude', field).default, field).toBe(CLAUDE_DEFAULTS[field]);
    }
    expect(property('Claude', 'budget_usd').default ?? null).toBe(CLAUDE_DEFAULTS.budget_usd);
  });

  it('every range and every choice', () => {
    for (const [field, want] of Object.entries(AGENT_RANGES)) {
      expect(range(property('Agents', field)), field).toEqual(want);
    }
    for (const [field, want] of Object.entries(CLAUDE_RANGES)) {
      expect(range(property('Claude', field)), field).toEqual(want);
    }
    for (const [field, want] of Object.entries(LIMIT_RANGES)) {
      expect(range(property('Limits', field)), field).toEqual(want);
    }
    expect(property('Agents', 'poll_s').enum).toEqual([...POLL_CHOICES]);
    expect(property('ClaudeTask', 'model').enum).toEqual([...MODEL_IDS]);
    expect(property('ClaudeTask', 'effort').enum).toEqual([...EFFORTS]);
  });
});

describe('the sanitizers keep only what the backend accepts', () => {
  it('nothing: the defaults', () => {
    expect(sanitizeAgents(undefined)).toEqual(AGENTS_DEFAULTS);
    expect(sanitizeClaude(null)).toEqual(CLAUDE_DEFAULTS);
  });

  it('a value out of range or of a wrong kind falls back alone', () => {
    const a = sanitizeAgents({
      account_capital: 0,
      recommendations: 3,
      board_target_volatility_pct: 101,
      poll_s: 45,
      background_from: 7.5,
      show_filter: false,
      limits: { day: { max_positions: 0, daily_loss_pct: null, kill_drawdown_pct: 12 } },
    });
    expect(a).toEqual({
      ...AGENTS_DEFAULTS,
      recommendations: 3,
      show_filter: false,
      limits: {
        ...DEFAULT_LIMITS,
        day: { ...DEFAULT_LIMITS.day, daily_loss_pct: null, kill_drawdown_pct: 12 },
      },
    });
    const c = sanitizeClaude({
      why: { model: 'claude-haiku-5-5', effort: 'max' },
      ideas: { model: 'gpt', effort: 'low' },
      max_tokens: 30_000,
      budget_usd: 0.5,
    });
    expect(c).toEqual({
      ...CLAUDE_DEFAULTS,
      why: { model: 'claude-haiku-5-5', effort: 'max' },
      ideas: { model: 'claude-opus-5-5', effort: 'low' },
    });
    expect(sanitizeClaude({ budget_usd: 20 }).budget_usd).toBe(20);
  });

  it('the EPV keep their hysteresis, else the three defaults', () => {
    expect(sanitizeAgents({ epv_gam: 12, epv_up: 12, epv_down: 12 })).toMatchObject({
      epv_gam: 12,
      epv_up: 12,
      epv_down: 12,
    });
    expect(sanitizeAgents({ epv_down: 11 })).toMatchObject({
      epv_gam: 10,
      epv_up: 12,
      epv_down: 8,
    });
  });

  it("a portfolio's limits are the strictest of its profiles'", () => {
    expect(strictest(DEFAULT_LIMITS, ['day', 'position'])).toEqual({
      max_exposure_pct: 100,
      max_symbol_pct: 25,
      max_positions: 8,
      daily_loss_pct: 2,
      kill_drawdown_pct: 10,
    });
    expect(strictest(DEFAULT_LIMITS, ['position', 'long_term']).daily_loss_pct).toBeNull();
  });
});
