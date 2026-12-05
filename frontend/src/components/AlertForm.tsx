import { useMemo, useRef, useState } from 'react';

import { useAlertActions, type AlertBody } from '../api/alerts.ts';
import { isSecondInterval } from '../api/bars.ts';
import { errorText } from '../api/client.ts';
import { useSymbols } from '../api/market.ts';
import { useChartDataStore } from '../store/chartDataStore.ts';
import { useChartStore } from '../store/chartStore.ts';
import { useUiStore } from '../store/uiStore.ts';
import confirm from './ConfirmDialog.module.css';
import panel from './IndicatorSettingsPanel.module.css';
import { ModalShell } from './ModalShell.tsx';
import { NumberInput } from './NumberInput.tsx';
import styles from './SyntheticSymbolDialog.module.css';
import { valueOutputs, type IndicatorView } from './useChartIndicators.ts';
import type { OverlayAttrs } from './usePresence.ts';
import { Button } from './Button.tsx';

type Direction = Extract<AlertBody['rule'], { kind: 'price' }>['direction'];
type Op = 'crosses_above' | 'crosses_below' | 'gt' | 'lt';

const DIRECTIONS: { id: NonNullable<Direction>; label: string }[] = [
  { id: 'crossing', label: 'Crossing' },
  { id: 'crossing_up', label: 'Crossing up' },
  { id: 'crossing_down', label: 'Crossing down' },
];
const OPS: { id: Op; label: string }[] = [
  { id: 'crosses_above', label: 'Crosses above' },
  { id: 'crosses_below', label: 'Crosses below' },
  { id: 'gt', label: 'Greater than' },
  { id: 'lt', label: 'Less than' },
];
const PRICE = 'price';
const VALUE = 'value';
const NO_VIEWS: readonly IndicatorView[] = [];

/** An indicator output on the chart: `key` is `uid:output`. */
interface Line {
  key: string;
  label: string;
  view: IndicatorView;
  output: string;
  last: number | null;
}

/** A field's prefilled text (an input's value, not display text). */
const rounded = (x: number | null | undefined, decimals: number) =>
  // eslint-disable-next-line no-restricted-syntax -- an input's value keeps its tick (ADR 0104)
  x === null || x === undefined ? '' : String(Number(x.toFixed(decimals)));

/**
 * Create an alert (G8) on the chart's symbol: its price crossing a level (checked on every price),
 * or one of its indicators against a value, the close or another indicator (checked at each bar's
 * close on the chart's interval and series). Prefilled with the last close and the indicator's last
 * value. Bars under a minute are the chart's only: there, price alerts only.
 */
export function AlertForm({ attrs }: { attrs: OverlayAttrs | undefined }) {
  const closeModal = useUiStore((s) => s.closeModal);
  const showToast = useUiStore((s) => s.showToast);
  const symbol = useChartStore((s) => s.symbol);
  const interval = useChartStore((s) => s.interval);
  const data = useChartDataStore((s) => s.data);
  const display = useSymbols().data?.find((s) => s.symbol === symbol)?.display ?? symbol;
  const { create } = useAlertActions();
  const decimals = data?.decimals ?? 2;
  const views = data?.views ?? NO_VIEWS;
  const seconds = isSecondInterval(interval);
  const lines = useMemo<Line[]>(
    () =>
      views
        .filter((v) => v.spec !== undefined && v.error === null && !seconds)
        .flatMap((view) => {
          const outputs = valueOutputs(view);
          return outputs.map((o) => ({
            key: `${view.instance.uid}:${o.name}`,
            label: outputs.length > 1 ? `${view.label} · ${o.label}` : view.label,
            view,
            output: o.name,
            last: o.values.at(-1) ?? null,
          }));
        }),
    [views, seconds],
  );
  const close = data?.bars.at(-1)?.close ?? null;

  const [source, setSource] = useState(PRICE);
  const [direction, setDirection] = useState<NonNullable<Direction>>('crossing');
  const [level, setLevel] = useState(rounded(close, decimals));
  const [op, setOp] = useState<Op>('crosses_above');
  const [target, setTarget] = useState(VALUE);
  const [value, setValue] = useState('');
  const [trigger, setTrigger] = useState<'once' | 'every'>('once');
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const firstRef = useRef<HTMLSelectElement>(null);
  const line = lines.find((l) => l.key === source);
  const number = line === undefined ? level : value;

  const onClose = () => {
    closeModal('alert');
  };

  const invalid = (text: string) =>
    text.trim() === '' || !Number.isFinite(Number(text))
      ? 'Enter a number.'
      : line === undefined && Number(text) <= 0
        ? 'Enter a price above 0.'
        : null;

  const body = (): AlertBody => {
    if (line === undefined) {
      const label = DIRECTIONS.find((d) => d.id === direction)?.label ?? '';
      return {
        symbol,
        title: `${display} ${label.toLowerCase()} ${level}`,
        trigger,
        active: true,
        rule: { kind: 'price', direction, level: Number(level) },
      };
    }
    // The condition's indicators, each once, in the order the operands name them.
    const used: Line[] = [];
    const operand = (l: Line) => {
      let i = used.findIndex((u) => u.view.instance.uid === l.view.instance.uid);
      if (i < 0) i = used.push(l) - 1;
      return { indicator: i, output: l.output, ago: 0 };
    };
    const left = operand(line);
    const other = lines.find((l) => l.key === target);
    const right =
      target === PRICE
        ? { price: 'close' as const, ago: 0 }
        : other !== undefined
          ? operand(other)
          : { value: Number(value), ago: 0 };
    const rightLabel = target === PRICE ? 'close' : (other?.label ?? value);
    const opLabel = OPS.find((o) => o.id === op)?.label.toLowerCase() ?? op;
    return {
      symbol,
      title: `${display} ${interval}: ${line.label} ${opLabel} ${rightLabel}`,
      trigger,
      active: true,
      rule: {
        kind: 'indicator',
        interval,
        // The chart's series: the server computes on the bars the chart shows.
        adjusted: data?.series?.adjusted ?? true,
        transform: data?.series?.transform ?? 'none',
        extended: data?.series?.extended ?? false,
        indicators: used.map((u) => ({ id: u.view.instance.id, params: u.view.params })),
        condition: { left, op, right },
      },
    };
  };

  const submit = async () => {
    const needsNumber =
      line === undefined || (target !== PRICE && !lines.some((l) => l.key === target));
    const problem = needsNumber ? invalid(number) : null;
    if (problem !== null) {
      setError(problem);
      return;
    }
    setBusy(true);
    const alert = body();
    try {
      await create(alert);
      onClose();
      showToast(`Created alert: ${alert.title}`);
    } catch (e) {
      setError(errorText(e));
      setBusy(false);
    }
  };

  const numberField = (id: string, label: string, text: string, set: (t: string) => void) => (
    <div className={styles.field}>
      <label htmlFor={id}>{label}</label>
      <NumberInput
        id={id}
        className={panel.control}
        value={text}
        step="any"
        aria-invalid={error !== null || undefined}
        aria-describedby={error === null ? undefined : 'alert-error'}
        onChange={(event) => {
          set(event.target.value);
          setError(null);
        }}
        onBlur={() => {
          setError(invalid(text));
        }}
      />
    </div>
  );

  return (
    <ModalShell
      title={`Create alert on ${display}`}
      attrs={attrs}
      guide="guide-chart#alerts"
      initialFocus={firstRef}
      onClose={onClose}
      className={styles.dialog}
    >
      <form
        className={styles.form}
        onSubmit={(event) => {
          event.preventDefault();
          void submit();
        }}
      >
        <div className={styles.field}>
          <label htmlFor="alert-source">Watch</label>
          <select
            id="alert-source"
            ref={firstRef}
            className={panel.control}
            value={source}
            onChange={(event) => {
              const next = lines.find((l) => l.key === event.target.value);
              setSource(event.target.value);
              if (next !== undefined) setValue(rounded(next.last, decimals));
              setError(null);
            }}
          >
            <option value={PRICE}>Price</option>
            {lines.map((l) => (
              <option key={l.key} value={l.key}>
                {l.label}
              </option>
            ))}
          </select>
        </div>
        {line === undefined ? (
          <>
            <div className={styles.field}>
              <label htmlFor="alert-direction">Condition</label>
              <select
                id="alert-direction"
                className={panel.control}
                value={direction}
                onChange={(event) => {
                  setDirection(
                    DIRECTIONS.find((d) => d.id === event.target.value)?.id ?? 'crossing',
                  );
                }}
              >
                {DIRECTIONS.map((d) => (
                  <option key={d.id} value={d.id}>
                    {d.label}
                  </option>
                ))}
              </select>
            </div>
            {numberField('alert-level', 'Level', level, setLevel)}
          </>
        ) : (
          <>
            <div className={styles.field}>
              <label htmlFor="alert-op">Condition</label>
              <select
                id="alert-op"
                className={panel.control}
                value={op}
                onChange={(event) => {
                  setOp(OPS.find((o) => o.id === event.target.value)?.id ?? 'crosses_above');
                }}
              >
                {OPS.map((o) => (
                  <option key={o.id} value={o.id}>
                    {o.label}
                  </option>
                ))}
              </select>
            </div>
            <div className={styles.field}>
              <label htmlFor="alert-target">Against</label>
              <select
                id="alert-target"
                className={panel.control}
                value={target}
                onChange={(event) => {
                  setTarget(event.target.value);
                  setError(null);
                }}
              >
                <option value={VALUE}>Value</option>
                <option value={PRICE}>Close</option>
                {lines
                  .filter((l) => l.key !== source)
                  .map((l) => (
                    <option key={l.key} value={l.key}>
                      {l.label}
                    </option>
                  ))}
              </select>
            </div>
            {target === VALUE && numberField('alert-value', 'Value', value, setValue)}
          </>
        )}
        <div className={styles.field}>
          <label htmlFor="alert-trigger">Trigger</label>
          <select
            id="alert-trigger"
            className={panel.control}
            value={trigger}
            onChange={(event) => {
              setTrigger(event.target.value === 'every' ? 'every' : 'once');
            }}
          >
            <option value="once">Only once</option>
            <option value="every">Every time</option>
          </select>
        </div>
        <p className={styles.hint}>
          {line === undefined
            ? `Checked on every price while ChartLab runs${trigger === 'every' ? ', at most once a minute' : ''}.${seconds && views.length > 0 ? ' Indicator alerts need a chart of 1m or longer.' : ''}`
            : `Checked when each ${interval} bar closes, while ChartLab runs; closed bars are checked when it starts again.`}
        </p>
        {error !== null && (
          <p id="alert-error" className={styles.error} role="alert">
            {error}
          </p>
        )}
        <div className={confirm.actions}>
          <Button onClick={onClose}>Cancel</Button>
          <Button variant="primary" type="submit" disabled={busy}>
            Create alert
          </Button>
        </div>
      </form>
    </ModalShell>
  );
}
