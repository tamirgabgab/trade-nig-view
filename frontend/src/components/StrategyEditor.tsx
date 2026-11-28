import { useIndicatorList } from '../api/indicators.ts';
import type { RulesStrategy, TraderProfile } from '../api/strategies.ts';
import f from './ForecastPanel.module.css';
import { RuleRow } from './RuleRow.tsx';
import {
  calendarOnly,
  fromStrategy,
  toStrategy,
  type Fill,
  type Row,
  type SideDraft,
} from './ruleDraft.ts';
import styles from './StrategyPanel.module.css';

/** A new row: close above its 20-bar SMA. */
const newRow = (): Row => ({
  left: { kind: 'price', price: 'close' },
  op: 'gt',
  right: { kind: 'indicator', id: 'sma', params: { length: 20 }, output: 'ma', interval: null },
});

const FILLS: { fill: Fill; label: string }[] = [
  { fill: 'next_open', label: 'at the next open' },
  { fill: 'open', label: "at this bar's open" },
  { fill: 'close', label: "at this bar's close" },
];

/**
 * The rule editor (P4 C0): rows of operand, operator and operand; rows in a group all hold
 * (and), groups are alternatives (or); long and short, entries and exits; when each fills (this
 * bar's open or close only for rules on the calendar, which are known before the bar).
 */
export function StrategyEditor({
  strategy,
  profile,
  onChange,
}: {
  strategy: RulesStrategy;
  profile: TraderProfile;
  onChange: (strategy: RulesStrategy) => void;
}) {
  const indicators = useIndicatorList().data ?? [];
  const draft = fromStrategy(strategy);
  const update = (next: Partial<typeof draft>) => {
    const d = { ...draft, ...next };
    onChange(toStrategy({ ...strategy, profile: strategy.profile }, d.long, d.short, d.filters));
  };

  const groups = (
    title: string,
    rows: Row[][],
    set: (rows: Row[][]) => void,
    fill?: { value: Fill; known: boolean; set: (fill: Fill) => void },
  ) => (
    <div className={styles.block} role="group" aria-label={title}>
      <p className={styles.side}>{title}</p>
      {rows.map((group, g) => (
        <div key={g} className={styles.group}>
          {g > 0 && <span className={f.note}>or</span>}
          {group.map((row, r) => (
            <RuleRow
              key={r}
              row={row}
              label={`${title} ${String(g + 1)}.${String(r + 1)}`}
              indicators={indicators}
              intervals={profile.contextIntervals}
              onChange={(next) => {
                set(rows.map((gg, i) => (i === g ? gg.map((rr, j) => (j === r ? next : rr)) : gg)));
              }}
              onRemove={() => {
                set(
                  rows
                    .map((gg, i) => (i === g ? gg.filter((_, j) => j !== r) : gg))
                    .filter((gg) => gg.length > 0),
                );
              }}
            />
          ))}
          <button
            type="button"
            className={styles.link}
            onClick={() => {
              set(rows.map((gg, i) => (i === g ? [...gg, newRow()] : gg)));
            }}
          >
            + and
          </button>
        </div>
      ))}
      <div className={styles.actions}>
        <button
          type="button"
          className={styles.link}
          onClick={() => {
            set([...rows, [newRow()]]);
          }}
        >
          {rows.length === 0 ? '+ rule' : '+ or'}
        </button>
        {fill !== undefined && rows.length > 0 && (
          <label className={f.field}>
            fill
            <select
              className={styles.cell}
              aria-label={`${title} fill`}
              value={fill.value}
              onChange={(event) => {
                fill.set(event.target.value as Fill);
              }}
            >
              {FILLS.map((o) => (
                <option
                  key={o.fill}
                  value={o.fill}
                  disabled={o.fill !== 'next_open' && !fill.known}
                >
                  {o.label}
                </option>
              ))}
            </select>
          </label>
        )}
      </div>
    </div>
  );

  const side = (name: 'long' | 'short', label: string) => {
    const d: SideDraft = draft[name];
    const set = (next: Partial<SideDraft>) => {
      update({ [name]: { ...d, ...next } });
    };
    // A rule that reads a price or another indicator is known only at the close: next open.
    const entryKnown = calendarOnly(d.entry) && calendarOnly(draft.filters);
    return (
      <>
        {groups(
          `${label}: enter when`,
          d.entry,
          (entry) => {
            set({ entry, entryFill: calendarOnly(entry) ? d.entryFill : 'next_open' });
          },
          {
            value: d.entryFill,
            known: entryKnown,
            set: (entryFill) => {
              set({ entryFill });
            },
          },
        )}
        {groups(
          `${label}: exit when`,
          d.exit,
          (exit) => {
            set({ exit, exitFill: calendarOnly(exit) ? d.exitFill : 'next_open' });
          },
          {
            value: d.exitFill,
            known: calendarOnly(d.exit),
            set: (exitFill) => {
              set({ exitFill });
            },
          },
        )}
      </>
    );
  };

  return (
    <div className={styles.editor}>
      {side('long', 'Long')}
      {side('short', 'Short')}
      {groups('Only while', draft.filters, (filters) => {
        // Filters gate the entries: a non-calendar filter sends same-bar entries to the next open.
        const known = calendarOnly(filters);
        update({
          filters,
          long: { ...draft.long, entryFill: known ? draft.long.entryFill : 'next_open' },
          short: { ...draft.short, entryFill: known ? draft.short.entryFill : 'next_open' },
        });
      })}
    </div>
  );
}
