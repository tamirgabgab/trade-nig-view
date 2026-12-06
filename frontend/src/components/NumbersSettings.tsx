import { useSettingsStore } from '../store/settingsStore.ts';
import {
  COMPACTS,
  DIGIT_KINDS,
  format,
  GROUPINGS,
  inColor,
  NEGATIVES,
  ROUNDINGS,
  WIDE_KINDS,
  ZEROS,
  type DigitKind,
  type FormatKind,
  type FormatOptions,
  type NumberSettings,
} from './formatNumber.ts';
import panel from './IndicatorSettingsPanel.module.css';
import styles from './SettingsDialog.module.css';

const KIND_NAMES: Record<DigitKind, string> = {
  percent: 'Percent',
  money: 'Money',
  ratio: 'Ratio',
  number: 'Number',
  bps: 'Basis points',
  quantity: 'Quantity',
  stat: 'Statistic',
  fx: '₪/$ rate',
};

const ROUNDING_NAMES: Record<NumberSettings['rounding'], string> = {
  halfExpand: 'Half away from zero',
  halfEven: 'Half to even (banker’s)',
  ceil: 'Up (ceiling)',
  floor: 'Down (floor)',
  trunc: 'Toward zero (truncate)',
};

const GROUPING_NAMES: Record<NumberSettings['grouping'], string> = {
  comma: 'Comma (1,234)',
  space: 'Narrow space (1 234)',
  none: 'None (1234)',
};

const NEGATIVE_NAMES: Record<NumberSettings['negative'], string> = {
  minus: 'Minus (−1.23)',
  parens: 'Brackets ((1.23))',
  red: 'Red only, where coloured',
};

const COMPACT_NAMES: Record<NumberSettings['compact'], string> = {
  off: 'In full',
  '10K': 'Compact from 10K',
  '100K': 'Compact from 100K',
  '1M': 'Compact from 1M',
  '1B': 'Compact from 1B',
};

const ZERO_NAMES: Record<NumberSettings['zero'], string> = {
  digits: 'With digits (0.00)',
  bare: 'Bare (0)',
};

/** The preview's rows: a kind and how it is written; a gain or loss is signed and coloured. */
const PREVIEW: readonly (readonly [string, FormatKind, FormatOptions, boolean])[] = [
  ['Price (tick 0.01)', 'price', { decimals: 2 }, false],
  ['Change, percent', 'percent', { signed: true }, true],
  ['P&L, money', 'money', { signed: true, currency: '₪' }, true],
  ['Ratio', 'ratio', {}, false],
  ['Number', 'number', {}, false],
  ['Basis points', 'bps', {}, false],
  ['Statistic', 'stat', {}, false],
  ['₪/$ rate', 'fx', {}, false],
  ['Quantity', 'quantity', {}, false],
  ['Crypto quantity', 'quantity', { crypto: true }, false],
  ['Count', 'count', {}, false],
  ['Volume', 'volume', {}, false],
];
const SAMPLES = [2.345, -2.345, 1_234_567.891, 0];
const SAMPLE_NAMES = ['2.345', '−2.345', '1,234,567.891', '0'];

/** Settings › Numbers (DEF1, ADR 0120): how every number is written, with a live preview. */
export function NumbersSettings() {
  const settings = useSettingsStore();
  const n = settings.numbers;
  const set = (patch: Partial<NumberSettings>) => {
    settings.set({ numbers: { ...n, ...patch } });
  };

  function choice<T extends string>(
    id: string,
    label: string,
    value: T,
    all: readonly T[],
    names: Record<T, string>,
    apply: (next: T) => void,
  ) {
    return (
      <div className={`${panel.field} ${styles.wide}`}>
        <label htmlFor={id} className={panel.label}>
          {label}
        </label>
        <select
          id={id}
          className={panel.control}
          value={value}
          onChange={(event) => {
            const next = all.find((a) => a === event.target.value);
            if (next !== undefined) apply(next);
          }}
        >
          {all.map((a) => (
            <option key={a} value={a}>
              {names[a]}
            </option>
          ))}
        </select>
      </div>
    );
  }

  return (
    <>
      {/* The samples are exceptions to the 2-digit rule's check: they show what was typed. */}
      <table className={styles.numbers} data-digits="">
        <caption className={panel.label}>Preview</caption>
        <thead>
          <tr>
            <th scope="col">Kind</th>
            {SAMPLE_NAMES.map((s) => (
              <th key={s} scope="col">
                {s}
              </th>
            ))}
          </tr>
        </thead>
        <tbody>
          {PREVIEW.map(([name, kind, opts, gain]) => (
            <tr key={name}>
              <th scope="row">{name}</th>
              {SAMPLES.map((value) => {
                const text = format(value, kind, opts);
                const dir = value > 0 ? 'up' : value < 0 ? 'down' : undefined;
                return gain ? (
                  <td key={value} data-dir={dir}>
                    {inColor(text)}
                  </td>
                ) : (
                  <td key={value}>{text}</td>
                );
              })}
            </tr>
          ))}
        </tbody>
      </table>
      <fieldset className={styles.group}>
        <legend className={panel.label}>Digits after the point</legend>
        <div className={styles.digits}>
          {DIGIT_KINDS.map((kind) => (
            <label key={kind} className={styles.digit}>
              {KIND_NAMES[kind]}
              <select
                className={panel.control}
                aria-label={KIND_NAMES[kind]}
                value={n.digits[kind]}
                onChange={(event) => {
                  set({ digits: { ...n.digits, [kind]: Number(event.target.value) } });
                }}
              >
                {[0, 1, 2, 3, 4]
                  .filter((d) => d <= (WIDE_KINDS.includes(kind) ? 4 : 2))
                  .map((d) => (
                    <option key={d} value={d}>
                      {d}
                    </option>
                  ))}
              </select>
            </label>
          ))}
        </div>
      </fieldset>
      {choice(
        'numbers-price',
        'Prices',
        n.price,
        ['tick', 'fixed'] as const,
        { tick: 'By the symbol’s tick', fixed: 'Fixed digits for every price' },
        (price) => {
          set({ price });
        },
      )}
      {n.price === 'fixed' && (
        <div className={`${panel.field} ${styles.wide}`}>
          <label htmlFor="numbers-price-digits" className={panel.label}>
            Price digits
          </label>
          <select
            id="numbers-price-digits"
            className={panel.control}
            value={n.priceDigits}
            onChange={(event) => {
              set({ priceDigits: Number(event.target.value) });
            }}
          >
            {[0, 1, 2, 3, 4, 5, 6, 7, 8].map((d) => (
              <option key={d} value={d}>
                {d}
              </option>
            ))}
          </select>
        </div>
      )}
      {choice('numbers-rounding', 'Rounding', n.rounding, ROUNDINGS, ROUNDING_NAMES, (rounding) => {
        set({ rounding });
      })}
      {choice(
        'numbers-grouping',
        'Thousands separator',
        n.grouping,
        GROUPINGS,
        GROUPING_NAMES,
        (grouping) => {
          set({ grouping });
        },
      )}
      {choice(
        'numbers-negative',
        'Negative numbers',
        n.negative,
        NEGATIVES,
        NEGATIVE_NAMES,
        (negative) => {
          set({ negative });
        },
      )}
      {choice('numbers-compact', 'Large numbers', n.compact, COMPACTS, COMPACT_NAMES, (compact) => {
        set({ compact });
      })}
      {choice('numbers-zero', 'Zero', n.zero, ZEROS, ZERO_NAMES, (zero) => {
        set({ zero });
      })}
      <label className={panel.check}>
        <input
          type="checkbox"
          checked={n.plus}
          onChange={(event) => {
            set({ plus: event.target.checked });
          }}
        />
        Plus sign on gains (+1.23%)
      </label>
      <label className={panel.check}>
        <input
          type="checkbox"
          checked={n.colorGains}
          onChange={(event) => {
            set({ colorGains: event.target.checked });
          }}
        />
        Color gains and losses
      </label>
    </>
  );
}
