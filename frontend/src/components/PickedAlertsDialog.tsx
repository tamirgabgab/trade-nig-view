import { useState } from 'react';

import { useAlertActions } from '../api/alerts.ts';
import { INTERVALS, isIntraday, isSecondInterval, type Interval } from '../api/bars.ts';
import { errorText } from '../api/client.ts';
import { HIGHER_INTERVALS, useIndicatorList } from '../api/indicators.ts';
import { useLiveQuotes, useSymbols } from '../api/market.ts';
import { useSettingsStore } from '../store/settingsStore.ts';
import { useUiStore } from '../store/uiStore.ts';
import { OPS, type MoveWay } from './alertChanges.ts';
import { Button } from './Button.tsx';
import confirm from './ConfirmDialog.module.css';
import { formatPrice } from './formatNumber.ts';
import panel from './IndicatorSettingsPanel.module.css';
import { ModalShell } from './ModalShell.tsx';
import { NumberInput } from './NumberInput.tsx';
import { OperandPicker } from './OperandPicker.tsx';
import { pickedAlerts, type EachAlert, type Trigger } from './pickedAlerts.ts';
import styles from './PickedAlertsDialog.module.css';
import { pickedNames } from './pickedNames.ts';
import type { Ref } from './ruleDraft.ts';
import { symbolName } from './symbolName.ts';
import form from './SyntheticSymbolDialog.module.css';
import { usePresence, type OverlayAttrs } from './usePresence.ts';

/** The alerts in the app at most (the backend's MAX_ALERTS). */
const MAX_ALERTS = 100;
const KINDS: { id: EachAlert['kind']; label: string }[] = [
  { id: 'move', label: "% move from yesterday's close" },
  { id: 'distance', label: '% from the price now' },
  { id: 'condition', label: 'One condition for all' },
];
const RSI: Ref = {
  kind: 'indicator',
  id: 'rsi',
  params: { length: 14 },
  output: 'rsi',
  interval: null,
};
const LIMIT: Ref = { kind: 'value', value: 30 };
const BARS = INTERVALS.filter((i) => !isSecondInterval(i));

/** Create alerts on the symbols picked in a list (WV3, ADR 0263): one each, all or none. */
export function PickedAlertsDialog() {
  const symbols = useUiStore((s) => (s.modal === 'pickedAlerts' ? s.pickedSymbols : null));
  const { shown, attrs, key } = usePresence(symbols);
  return shown === null ? null : <Opened key={key} symbols={shown} attrs={attrs} />;
}

function Opened({ symbols, attrs }: { symbols: readonly string[]; attrs: OverlayAttrs }) {
  const [kind, setKind] = useState<EachAlert['kind']>('move');
  const [way, setWay] = useState<MoveWay>('either');
  const [pct, setPct] = useState(String(useSettingsStore((s) => s.alerts.move_pct)));
  const [left, setLeft] = useState<Ref>(RSI);
  const [op, setOp] = useState(OPS[1]?.id ?? 'crosses_below');
  const [right, setRight] = useState<Ref>(LIMIT);
  const [interval, setInterval] = useState<Interval>('1D');
  const [trigger, setTrigger] = useState<Trigger>('once');
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const { createAll, remove } = useAlertActions();
  const infos = useSymbols().data;
  const quotes = useLiveQuotes(kind === 'distance' ? symbols : []).data;
  const all = useIndicatorList().data ?? [];
  const indicators = all.filter((i) => isIntraday(interval) || !i.intradayOnly);
  const longer = (than: Interval) =>
    HIGHER_INTERVALS.filter((h) => INTERVALS.indexOf(h) > INTERVALS.indexOf(than));
  // What the new bars cannot read has no option left on the form: it is not kept unseen.
  const changeBars = (bars: Interval) => {
    const fit = (ref: Ref, other: Ref): Ref =>
      ref.kind !== 'indicator'
        ? ref
        : !isIntraday(bars) && all.find((i) => i.id === ref.id)?.intradayOnly === true
          ? other
          : longer(bars).some((h) => h === ref.interval)
            ? ref
            : { ...ref, interval: null };
    setInterval(bars);
    setLeft((ref) => fit(ref, RSI));
    setRight((ref) => fit(ref, LIMIT));
  };
  const decimalsOf = (symbol: string) => infos?.find((i) => i.symbol === symbol)?.decimals ?? 2;

  const each: EachAlert =
    kind === 'move'
      ? { kind, way, pct }
      : kind === 'distance'
        ? { kind, way: way === 'down' ? 'down' : 'up', pct }
        : { kind, left, op, right, interval };
  const badPct = kind !== 'condition' && !(Number(pct) > 0 && Number(pct) <= 100);
  const lines = pickedAlerts(
    symbols,
    each,
    trigger,
    indicators,
    (symbol) => quotes?.find((q) => q.symbol === symbol),
    decimalsOf,
  );
  const alerts = lines.flatMap((l) => l.body ?? []);
  const out = lines.filter((l) => l.body === null);
  const problem = badPct
    ? 'Enter a % between 0 and 100.'
    : alerts.length > MAX_ALERTS
      ? `ChartLab keeps ${String(MAX_ALERTS)} alerts at most: pick fewer symbols.`
      : null;
  const count = `${String(alerts.length)} ${alerts.length === 1 ? 'alert' : 'alerts'}`;
  const onClose = () => {
    useUiStore.getState().closeModal('pickedAlerts');
  };

  const submit = async () => {
    setBusy(true);
    try {
      const made = await createAll(alerts);
      const silent = made.filter((a) => a.note !== null).map((a) => a.symbol);
      onClose();
      useUiStore
        .getState()
        .showToast(
          `Created ${count}${silent.length === 0 ? '' : `. Silent today: ${pickedNames(silent)}`}`,
          () => {
            Promise.all(made.map((a) => remove(a.id))).catch((e: unknown) => {
              useUiStore.getState().showError(`Not every alert was deleted: ${errorText(e)}`);
            });
          },
        );
    } catch (e) {
      setError(errorText(e));
      setBusy(false);
    }
  };

  const choice = <T extends string>(
    id: string,
    label: string,
    options: readonly { id: T; label: string }[],
    value: T,
    set: (value: T) => void,
  ) => (
    <div className={form.field}>
      <label htmlFor={id}>{label}</label>
      <select
        id={id}
        className={panel.control}
        value={value}
        onChange={(event) => {
          set(event.target.value as T);
          setError(null);
        }}
      >
        {options.map((o) => (
          <option key={o.id} value={o.id}>
            {o.label}
          </option>
        ))}
      </select>
    </div>
  );
  const side = (label: string, value: Ref, set: (ref: Ref) => void, allowNumber: boolean) => (
    <OperandPicker
      value={value}
      onChange={(ref) => {
        set(ref);
        setError(null);
      }}
      indicators={indicators}
      intervals={longer(interval)}
      allowNumber={allowNumber}
      label={label}
      own={`${interval} bars`}
    />
  );

  return (
    <ModalShell
      title={`Create alerts on ${pickedNames(symbols)}`}
      attrs={attrs}
      guide="guide-chart#several-symbols"
      onClose={onClose}
      className={styles.dialog}
    >
      <form
        className={form.form}
        noValidate // the operands' number fields step by 1; `problem` and the server check
        onSubmit={(event) => {
          event.preventDefault();
          void submit();
        }}
      >
        {choice('picked-kind', 'Alert', KINDS, kind, setKind)}
        {kind === 'condition' ? (
          <>
            {choice(
              'picked-bars',
              'Bars',
              BARS.map((i) => ({ id: i, label: i })),
              interval,
              changeBars,
            )}
            <div className={styles.condition} role="group" aria-label="Condition">
              {side('Condition: left', left, setLeft, false)}
              <select
                aria-label="Condition: operator"
                className={panel.control}
                value={op}
                onChange={(event) => {
                  setOp(OPS.find((o) => o.id === event.target.value)?.id ?? op);
                }}
              >
                {OPS.map((o) => (
                  <option key={o.id} value={o.id}>
                    {o.label}
                  </option>
                ))}
              </select>
              {side('Condition: right', right, setRight, true)}
            </div>
          </>
        ) : (
          <>
            {kind === 'move'
              ? choice(
                  'picked-way',
                  'Direction',
                  [
                    { id: 'either', label: 'Either way' },
                    { id: 'up', label: 'Up' },
                    { id: 'down', label: 'Down' },
                  ] as const,
                  way,
                  setWay,
                )
              : choice(
                  'picked-side',
                  'Side',
                  [
                    { id: 'up', label: 'Above the price' },
                    { id: 'down', label: 'Below the price' },
                  ] as const,
                  way === 'down' ? 'down' : 'up',
                  setWay,
                )}
            <div className={form.field}>
              <label htmlFor="picked-pct">{kind === 'move' ? 'Move' : 'Distance'}</label>
              <NumberInput
                id="picked-pct"
                className={panel.control}
                unit="%"
                value={pct}
                step="any"
                onChange={(event) => {
                  setPct(event.target.value);
                  setError(null);
                }}
              />
            </div>
          </>
        )}
        {choice(
          'picked-trigger',
          'Trigger',
          [
            { id: 'once', label: 'Only once' },
            { id: 'every', label: kind === 'move' ? 'Every day' : 'Every time' },
          ] as const,
          trigger,
          setTrigger,
        )}
        {kind === 'distance' ? (
          <div className={styles.levels}>
            <table aria-label="Levels">
              <thead>
                <tr>
                  <th scope="col">Symbol</th>
                  <th scope="col">Price now</th>
                  <th scope="col">Rings at</th>
                </tr>
              </thead>
              <tbody>
                {lines.map((l) => (
                  <tr key={l.symbol}>
                    <th scope="row">{symbolName(l.symbol)}</th>
                    <td>
                      {l.price === undefined ? '—' : formatPrice(l.price, decimalsOf(l.symbol))}
                    </td>
                    <td>
                      {badPct || l.level === undefined
                        ? '—'
                        : formatPrice(l.level, decimalsOf(l.symbol))}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        ) : (
          <p className={form.hint}>One alert each: {symbols.map(symbolName).join(', ')}.</p>
        )}
        {!badPct && out.length > 0 && (
          <p className={form.hint} role="status">
            Left out: {out.map((l) => `${symbolName(l.symbol)} (${l.why ?? ''})`).join(', ')}.
          </p>
        )}
        <p className={form.hint}>
          {kind === 'move'
            ? 'Each rings once a day when its price is this far from its last daily close before today.'
            : kind === 'distance'
              ? 'The levels are fixed when the alerts are created, and checked on every price while ChartLab runs.'
              : `Checked when each ${interval} bar closes, while ChartLab runs; closed bars are checked when it starts again.`}
        </p>
        {(problem ?? error) !== null && (
          <p className={form.error} role="alert">
            {problem ?? error}
          </p>
        )}
        <div className={confirm.actions}>
          <Button onClick={onClose}>Cancel</Button>
          <Button
            variant="primary"
            type="submit"
            disabled={busy || problem !== null || alerts.length === 0}
          >
            Create {count}
          </Button>
        </div>
      </form>
    </ModalShell>
  );
}
