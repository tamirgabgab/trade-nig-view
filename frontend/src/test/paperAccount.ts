import type { Account, AccountView } from '../api/accounts.ts';

/** What changed in an account's computation (ADR 0332). */
export const CHANGE: Account['changes'][number] = {
  wall: null,
  moved: [{ name: 'Simple Moving Average', before: 1, after: 2 }],
  gone: 0,
  added: 0,
};

/** A paper account just started, and its view with no session yet. */
export const ACCOUNT: Account = {
  id: 'acc1',
  name: 'Position — v1 · long+short',
  profile: 'position',
  portfolio: false,
  model: 'Position — v1 · long+short',
  models: ['Position — v1 · long+short'],
  side: 'both',
  symbols: ['AAPL'],
  weighting: 'equal',
  limits: null,
  status: 'live',
  start: '2026-11-02',
  created: '2026-10-30T21:00:00Z',
  capital: 100_000,
  rate0: 3.7,
  rate0_day: '2026-10-30',
  dollars: 27_027.027027027027,
  cursor: null,
  retired: null,
  rate: null,
  rate_day: null,
  equity: null,
  profit: null,
  trading: null,
  dollar: null,
  trend: null,
  stop_rule: { since: '2026-10-30T21:00:00Z', added: false, sessions: 0, need: 60 },
  paused_by_rule: false,
  retired_why: null,
  changes: [],
};

export const VIEW: AccountView = {
  ...ACCOUNT,
  time: [],
  curve: [],
  held: [],
  today: null,
  provisional: false,
  live_equity: null,
  positions: [],
  pending: [],
  trades: [],
  journal: [],
  late: [],
  risk: null,
  now: null,
};
