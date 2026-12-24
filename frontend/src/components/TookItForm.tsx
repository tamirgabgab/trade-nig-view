import { useState } from 'react';

import { isIntraday } from '../api/bars.ts';
import { errorText } from '../api/client.ts';
import { useTookIt, type ShadowTrade } from '../api/followUps.ts';
import { useSettingsStore } from '../store/settingsStore.ts';
import { Button } from './Button.tsx';
import { flatByOf } from './exitRulesView.ts';
import { windowBars } from './tookIt.ts';
import styles from './ForecastPanel.module.css';
import { amountMark } from './formatNumber.ts';
import { symbolName } from './symbolName.ts';

const typed = (x: number | null | undefined) => (x == null ? '' : String(x));

/**
 * "I took it" on a follow-up (NT4, ADR 0167): DT13's decision, prefilled from the shadow trade
 * (its entry, stop and target in today's units), with the user's own probability. Recorded as
 * entered and linked to the trade; nothing is sent to a broker.
 */
export function TookItForm({
  trade: t,
  decimals,
  onDone,
}: {
  trade: ShadowTrade;
  decimals: number;
  onDone: () => void;
}) {
  const clock = useSettingsStore((s) => s.sessionClock);
  const took = useTookIt();
  // A price in today's units, on the symbol's tick: what the field starts with.
  const now = (x: number | null | undefined) =>
    x == null ? '' : String(Math.round(x * t.split * 10 ** decimals) / 10 ** decimals);
  const [entry, setEntry] = useState(now(t.entry) || typed(t.exit_price));
  const [stop, setStop] = useState(now(t.stop_price));
  const [target, setTarget] = useState(now(t.target_price));
  const [confidence, setConfidence] = useState('');
  const [units, setUnits] = useState('');
  const [note, setNote] = useState('');
  const [e, s, g, p, u] = [entry, stop, target, confidence, units].map(Number) as [
    number,
    number,
    number,
    number,
    number,
  ];
  const sign = t.side === 'long' ? 1 : -1;
  const why = !(e > 0 && s > 0 && g > 0)
    ? 'Type the entry, the stop and the target'
    : !(sign * (g - e) > 0 && sign * (e - s) > 0)
      ? `A ${t.side} plan has its target ${t.side === 'long' ? 'above' : 'below'} the entry and its stop on the other side`
      : !(Number.isInteger(p) && p >= 1 && p <= 99)
        ? 'Type your probability, a whole percent from 1 to 99'
        : units.trim() !== '' && !(u > 0)
          ? 'Units: a number above 0, or empty for DT4’s size'
          : undefined;
  const field = (label: string, value: string, set: (v: string) => void) => (
    <label className={styles.field}>
      {label}
      <input
        type="number"
        inputMode="decimal"
        min={0}
        data-amount={label.startsWith('Units') ? amountMark(value) : undefined}
        value={value}
        onChange={(event) => {
          set(event.target.value);
        }}
      />
    </label>
  );

  return (
    <section className={styles.section} aria-label={`I took it: ${symbolName(t.symbol)}`}>
      <div className={styles.settings}>
        {field('Entry', entry, setEntry)}
        {field('Stop', stop, setStop)}
        {field('Target', target, setTarget)}
        {field('Your P(target before stop), %', confidence, setConfidence)}
        {field('Units taken (empty: DT4’s size)', units, setUnits)}
        <label className={`${styles.field} ${styles.textField}`}>
          Note
          <input
            type="text"
            maxLength={500}
            value={note}
            onChange={(event) => {
              setNote(event.target.value);
            }}
          />
        </label>
      </div>
      <div className={styles.check}>
        <Button
          size="sm"
          variant="primary"
          disabled={why !== undefined || took.isPending}
          title={why}
          onClick={() => {
            took.mutate(
              {
                id: t.id,
                decision: {
                  size: {
                    symbol: t.symbol,
                    entry: e,
                    stop: s,
                    target: g,
                    immediate: true,
                    model: false,
                  },
                  interval: t.interval,
                  adjusted: false, // the trade's own bars: today's units, unadjusted
                  h: windowBars(t),
                  flat_by: isIntraday(t.interval) ? flatByOf(clock) : null,
                  entered: true,
                  confidence: p,
                  units: units.trim() === '' ? null : u,
                  note: note.trim(),
                },
              },
              { onSuccess: onDone },
            );
          }}
        >
          Record as entered
        </Button>
        <Button size="sm" onClick={onDone}>
          Cancel
        </Button>
      </div>
      {why !== undefined && <p className={styles.note}>{why}.</p>}
      {took.isError && <p className={styles.note}>Not recorded: {errorText(took.error)}</p>}
    </section>
  );
}
