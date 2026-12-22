import { isInterval, type Interval } from '../api/bars.ts';
import type { IndicatorInfo } from '../api/indicators.ts';
import { ExpressionField } from './ExpressionField.tsx';
import { NumberField } from './NumberField.tsx';
import type { Price, Ref } from './ruleDraft.ts';
import styles from './StrategyPanel.module.css';
import { TimeParamField } from './TimeParamField.tsx';

const PRICES: Price[] = ['open', 'high', 'low', 'close'];
/** The expression indicators (NT3) are offered as an expression, not as an indicator. */
const OWN = new Set(['expr', 'expr_price']);

/** A screener field (LP9) a row can read: by name, and its values' names (regime, sector). */
export interface FieldOption {
  id: string;
  label: string;
  /** The names of its values, from `first` on (a choice, not a number). */
  names?: readonly string[];
  first?: number;
}

const keyOf = (ref: Ref) =>
  ref.kind === 'price'
    ? `price:${ref.price}`
    : ref.kind === 'field'
      ? `field:${ref.field}`
      : ref.kind === 'indicator'
        ? `ind:${ref.id}:${ref.output}`
        : ref.kind === 'expr'
          ? 'expr'
          : 'value';

/**
 * One side of a rule: a price (the screener: one of its `fields`), an indicator output (with its
 * parameters and, for a context interval of the profile, its interval) or a number.
 */
export function OperandPicker({
  value,
  onChange,
  indicators,
  intervals,
  allowNumber,
  label,
  fields,
  own = 'decision bars',
  expressions,
  extended = false,
  want = 'any',
}: {
  value: Ref;
  onChange: (ref: Ref) => void;
  indicators: IndicatorInfo[];
  /** The profile's context intervals, every longer one since LP8 (an indicator may read one). */
  intervals: string[];
  allowNumber: boolean;
  label: string;
  /** The screener's fields, in place of the prices. */
  fields?: readonly FieldOption[] | undefined;
  /** The indicator's own bars, as its interval menu names them. */
  own?: string | undefined;
  /** The bars an expression is read on (NT3): the screener's and the watchers' only. */
  expressions?: Interval | undefined;
  /** Their bars have the extended hours too. */
  extended?: boolean;
  /** The row is this expression alone: it wants true or false. */
  want?: 'bool' | 'any';
}) {
  const series = value.kind === 'price' || value.kind === 'indicator' || value.kind === 'field';
  const ago = series ? value.ago : undefined;
  const choose = (key: string) => {
    const [kind, a = '', b = ''] = key.split(':');
    const back = ago === undefined ? {} : { ago };
    if (kind === 'price') onChange({ kind: 'price', price: a as Price, ...back });
    else if (kind === 'field') onChange({ kind: 'field', field: a, ...back });
    else if (kind === 'value') onChange({ kind: 'value', value: 0 });
    else if (kind === 'expr') onChange({ kind: 'expr', text: '' });
    else if (value.kind === 'indicator' && value.id === a) onChange({ ...value, output: b });
    else {
      const spec = indicators.find((i) => i.id === a);
      const params = Object.fromEntries((spec?.params ?? []).map((p) => [p.name, p.default]));
      onChange({ kind: 'indicator', id: a, params, output: b, interval: null, ...back });
    }
  };
  const spec = value.kind === 'indicator' ? indicators.find((i) => i.id === value.id) : undefined;
  return (
    <span className={styles.operand}>
      <select
        className={styles.cell}
        aria-label={label}
        value={keyOf(value)}
        onChange={(event) => {
          choose(event.target.value);
        }}
      >
        {fields === undefined ? (
          <optgroup label="Price">
            {PRICES.map((p) => (
              <option key={p} value={`price:${p}`}>
                {p}
              </option>
            ))}
          </optgroup>
        ) : (
          <optgroup label="Field">
            {fields.map((f) => (
              <option key={f.id} value={`field:${f.id}`}>
                {f.label}
              </option>
            ))}
          </optgroup>
        )}
        {allowNumber && (
          <optgroup label="Number">
            <option value="value">a number</option>
          </optgroup>
        )}
        {expressions !== undefined && (
          <optgroup label="Expression">
            <option value="expr">an expression</option>
          </optgroup>
        )}
        <optgroup label="Indicator">
          {indicators
            .filter((i) => !OWN.has(i.id))
            .flatMap((i) =>
              i.outputs
                .filter((o) => o.readable)
                .map((o) => (
                  <option key={`${i.id}:${o.name}`} value={`ind:${i.id}:${o.name}`}>
                    {i.shortName} · {o.label}
                  </option>
                )),
            )}
        </optgroup>
      </select>
      {series && (
        <NumberField
          inline
          label="bars ago"
          value={value.ago ?? 0}
          min={0}
          max={500}
          step={1}
          onCommit={(v) => {
            onChange({ ...value, ago: Math.round(v) });
          }}
        />
      )}
      {value.kind === 'expr' && expressions !== undefined && (
        <ExpressionField
          value={value.text}
          interval={expressions}
          // A rule reads real, adjusted bars, whatever the chart shows.
          reads={{ adjusted: true, extended, transform: 'none' }}
          label={`${label} expression`}
          want={want}
          onChange={(text) => {
            onChange({ kind: 'expr', text });
          }}
        />
      )}
      {value.kind === 'value' && (
        <NumberField
          inline
          label="Value"
          text=""
          value={value.value}
          min={-1e12}
          max={1e12}
          step={1}
          onCommit={(v) => {
            onChange({ kind: 'value', value: v });
          }}
        />
      )}
      {value.kind === 'indicator' &&
        spec?.params
          .filter((p) => p.type !== 'bool')
          .map((p) =>
            p.type === 'time' ? (
              <TimeParamField
                key={p.name}
                label={p.label}
                className={styles.cell}
                value={Number(value.params[p.name] ?? p.default)}
                onChange={(seconds) => {
                  onChange({ ...value, params: { ...value.params, [p.name]: seconds } });
                }}
              />
            ) : p.type === 'int' || p.type === 'float' ? (
              <NumberField
                inline
                key={p.name}
                label={p.label}
                value={Number(value.params[p.name] ?? p.default)}
                min={p.min ?? -1e12}
                max={p.max ?? 1e12}
                step={p.step ?? 1}
                onCommit={(v) => {
                  const n = p.type === 'int' ? Math.round(v) : v;
                  onChange({ ...value, params: { ...value.params, [p.name]: n } });
                }}
              />
            ) : (
              <select
                key={p.name}
                className={styles.cell}
                aria-label={p.label}
                value={String(value.params[p.name] ?? p.default)}
                onChange={(event) => {
                  onChange({ ...value, params: { ...value.params, [p.name]: event.target.value } });
                }}
              >
                {p.options.map((o, i) => (
                  <option key={o} value={o}>
                    {p.optionLabels[i] ?? o}
                  </option>
                ))}
              </select>
            ),
          )}
      {/* An indicator that takes no other interval (LP8) has none to pick, unless a saved
          strategy already reads one. */}
      {value.kind === 'indicator' &&
        intervals.length > 0 &&
        (spec?.higherInterval !== false || value.interval !== null) && (
          <select
            className={styles.cell}
            aria-label={`${label} interval`}
            value={value.interval ?? ''}
            onChange={(event) => {
              const iv = event.target.value;
              onChange({ ...value, interval: isInterval(iv) ? iv : null });
            }}
          >
            <option value="">{own}</option>
            {intervals.map((iv) => (
              <option key={iv} value={iv}>
                {iv} (closed bars)
              </option>
            ))}
          </select>
        )}
    </span>
  );
}
