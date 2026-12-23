import { useSettingsStore } from '../store/settingsStore.ts';
import { getPath } from '../store/plannerFollow.ts';
import { appDefaults } from '../store/settingsSync.ts';
import { differs, HEADINGS, INDEX, NOT_SETTINGS, SECTIONS } from './settingsIndex.ts';

/** Every leaf's path of a document's part; a list and an empty object are leaves. */
const leaves = (value: unknown, at: string): string[] =>
  typeof value === 'object' &&
  value !== null &&
  !Array.isArray(value) &&
  Object.keys(value).length > 0
    ? Object.entries(value).flatMap(([key, v]) => leaves(v, `${at}.${key}`))
    : [at];

const holds = (path: string, leaf: string) => leaf === path || leaf.startsWith(`${path}.`);
const ownersOf = (leaf: string) =>
  INDEX.filter(([, , ...paths]) => paths.some((path) => holds(path, leaf)));

beforeEach(() => {
  useSettingsStore.setState(useSettingsStore.getInitialState());
});

describe('settingsIndex (FL1)', () => {
  it('has every setting of the document once, or names it as no setting', () => {
    const doc = Object.entries(appDefaults()).filter(([part]) => part !== 'my_defaults');
    const wrong = doc.flatMap(([part, value]) =>
      leaves(value, part).flatMap((leaf) => {
        const named = [
          ...ownersOf(leaf).map(([name, section]) => `"${name}" of ${section}`),
          ...NOT_SETTINGS.filter((path) => holds(path, leaf)).map(() => 'NOT_SETTINGS'),
        ];
        if (named.length === 1) return [];
        return named.length === 0
          ? `Add to INDEX in settingsIndex.ts: ['<its label on the screen>', '<its section>', '${leaf}'], or '${leaf}' to NOT_SETTINGS`
          : `'${leaf}' is in ${named.join(' and in ')}: leave one`;
      }),
    );
    expect(wrong).toEqual([]);
  });

  it('names only paths the document has', () => {
    const doc = appDefaults();
    const paths = [...INDEX.flatMap(([, , ...p]) => p), ...NOT_SETTINGS];
    expect(paths.filter((path) => getPath(doc, path) === undefined)).toEqual([]);
  });

  it('keeps each path in its section’s part of the document, so Reset section puts back what it counts', () => {
    const elsewhere = INDEX.filter(([, section, ...paths]) =>
      paths.some((path) => {
        const part = path.split('.')[0]?.replace('_', '-') ?? '';
        return section === 'tax' ? !['planner', 'portfolio'].includes(part) : part !== section;
      }),
    );
    expect(elsewhere).toEqual([]);
  });

  it('never gives two rows one name in a section, and stands in the sections’ order', () => {
    const rows = INDEX.map(([name, section]) => `${name} · ${section}`);
    expect(rows.filter((row, i) => rows.indexOf(row) !== i)).toEqual([]);
    expect([...new Set(INDEX.map(([, section]) => section))]).toEqual(SECTIONS.map(([id]) => id));
    expect(Object.keys(HEADINGS)).toEqual([
      'appearance',
      'day-trading',
      'planner',
      'agents',
      'tools',
    ]);
  });

  it.each([
    ['day_trading.setup_history.near_points', 'day_trading.setup_history.far_points'],
    ['day_trading.sizing.moderate_n', 'day_trading.sizing.cap_strong'],
    ['day_trading.check.window_start', 'day_trading.check.window_end'],
    ['day_trading.probabilities.coverage_low', 'day_trading.probabilities.coverage_high'],
    ['backtests.sizing.kind', 'backtests.sizing.value'],
    ['quant.min_half_life', 'quant.max_half_life'],
    ['quant.break_history', 'quant.break_min_rows'],
    ['quant.ranking_horizons', 'quant.ranking_horizon'],
    ['quant.ranking_pool', 'quant.ranking_candidates'],
    ['quant.event_horizons', 'quant.event_horizon'],
    ['agents.epv_gam', 'agents.epv_up'],
    ['agents.epv_gam', 'agents.epv_down'],
  ])('one row resets %s with %s, which its store puts back together', (one, other) => {
    expect(ownersOf(one)).toHaveLength(1);
    expect(ownersOf(one)).toEqual(ownersOf(other));
  });

  it('a rail button taken off and put back is no difference; one gone, or moved in its group, is', () => {
    const app = appDefaults();
    const pinned = app.general.rail?.pinned ?? [];
    const railed = (next: typeof pinned) =>
      differs(
        ['general.rail.pinned'],
        { ...app, general: { ...app.general, rail: { names: false, pinned: next } } },
        app,
      );
    const off = pinned.filter((id) => id !== 'chat');
    expect(railed([...off, 'chat'])).toBe(false);
    expect(railed(off)).toBe(true);
    expect(railed([...pinned].reverse())).toBe(true);
  });
});
