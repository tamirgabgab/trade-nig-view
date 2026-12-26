import { GENERAL_DEFAULTS, sanitizeGeneral, startPlace } from './generalSettings.ts';

describe('Settings › General (DEF3)', () => {
  it('keeps well-formed values and puts today’s defaults in place of the rest', () => {
    expect(sanitizeGeneral(undefined)).toEqual(GENERAL_DEFAULTS);
    const kept = {
      startView: 'last',
      startTabs: { research: 'breadth', planner: 'last', agents: 'paper' },
      agentsNewest: false,
      restoreSession: false,
      startSymbol: 'MSFT',
      startInterval: '1h',
      confirm: 'always',
      toastSeconds: null,
      sounds: { alert: true, run: false, board: true, volume: 35 },
      notify: { alerts: false, accounts: true, board: false, runs: true },
      rail: { names: true, pinned: ['board', 'risk', 'watchlist'] },
      quickLook: false,
      strip: { show: false, symbols: [] },
      todaySeen: 1_797_000_000,
      plannerSeen: ['market', 'withdraw'],
    };
    expect(sanitizeGeneral(kept)).toEqual(kept);
    expect(
      sanitizeGeneral({
        startView: 'home',
        // A tab that moved (BT5): Stages is in Home, the research agent in Agents.
        startTabs: { research: 'agent', planner: 7, agents: 'stages' },
        startSymbol: '',
        startInterval: '2D',
        confirm: 'sometimes',
        toastSeconds: 4,
        sounds: { alert: 'yes', volume: 101 },
        notify: { runs: 1 },
        rail: { names: 'yes', pinned: 'risk' },
        quickLook: 'no',
        strip: { show: 1, symbols: 'SPY' },
        todaySeen: -1,
        plannerSeen: ['nope', 3],
      }),
    ).toEqual(GENERAL_DEFAULTS);
    // An unknown or repeated button goes; the order stays (UT2).
    expect(
      sanitizeGeneral({ rail: { pinned: ['risk', 'indicators', 'news', 'risk'] } }).rail,
    ).toEqual({ names: false, pinned: ['risk', 'news'] });
    // The strip (QW6): each symbol once, four at most.
    expect(
      sanitizeGeneral({ strip: { symbols: ['A', 'A', 7, '', 'B', 'C', 'D', 'E'] } }).strip,
    ).toEqual({ show: true, symbols: ['A', 'B', 'C', 'D'] });
  });

  it('opens on the start view and tabs, or the last visit’s', () => {
    const last = { view: 'agents', pageTabs: { planner: 'withdraw', agents: 'reviews' } } as const;
    expect(startPlace(GENERAL_DEFAULTS, last)).toEqual({
      view: 'chart',
      pageTabs: { research: 'returns', planner: 'market', agents: 'home' },
    });
    const general = {
      ...GENERAL_DEFAULTS,
      startView: 'last',
      startTabs: { research: 'last', planner: 'last', agents: 'accounts' },
    } as const;
    // Sectors was never opened: its tab is left to the page (its first).
    expect(startPlace(general, last)).toEqual({
      view: 'agents',
      pageTabs: { planner: 'withdraw', agents: 'accounts' },
    });
    // A symbol's page left open is of the same symbol again (WV7).
    expect(startPlace(general, { view: 'symbol', pageTabs: { symbol: 'NVDA' } })).toMatchObject({
      view: 'symbol',
      pageTabs: { symbol: 'NVDA' },
    });
  });
});
