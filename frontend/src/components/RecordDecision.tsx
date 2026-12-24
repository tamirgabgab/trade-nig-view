import { useState } from 'react';

import { isIntraday, isSecondInterval } from '../api/bars.ts';
import { errorText } from '../api/client.ts';
import { useJournalActions, useJournalTags } from '../api/journal.ts';
import type { SizeRequest } from '../api/tradeSize.ts';
import { useChartDataStore } from '../store/chartDataStore.ts';
import { useChartStore } from '../store/chartStore.ts';
import { useSettingsStore } from '../store/settingsStore.ts';
import { useSetupRun } from '../store/setupRunStore.ts';
import { Button } from './Button.tsx';
import { flatByOf } from './exitRulesView.ts';
import styles from './ForecastPanel.module.css';
import { amountMark, format } from './formatNumber.ts';
import { oddsFor } from './journalView.ts';
import { symbolName } from './symbolName.ts';
import { TagPicker } from './TagPicker.tsx';

/**
 * The Check tab's Record decision (DT13, ADR 0133): the user's own P(target before stop) and
 * whether they took it, sent with the size request so the server freezes DT4, DT5, the regime,
 * the session and DT11's last Run on this drawing and bar beside it. Never in a Bar Replay: a
 * decision is made now.
 */
export function RecordDecision({
  drawingId,
  request,
  h,
  replay,
  stale,
  deskBar,
  enteredBar,
}: {
  drawingId: string;
  request: SizeRequest;
  h: number;
  replay: boolean;
  /** The size shown is of an earlier request: wait for this one. */
  stale: boolean;
  /** The Desk's own conditions (DT14): why nothing is recorded here, and why not as entered. */
  deskBar?: string | undefined;
  enteredBar?: string | undefined;
}) {
  const interval = useChartStore((s) => s.interval);
  const adjusted = useChartStore((s) => s.adjusted);
  const clock = useSettingsStore((s) => s.sessionClock);
  const form = useSetupRun((s) => s.setup);
  const run = useSetupRun((s) => s.odds[drawingId]);
  const bar = useChartDataStore((s) => s.data?.bars.at(-1)?.time);
  const { record } = useJournalActions();
  const [confidence, setConfidence] = useState('');
  const [units, setUnits] = useState('');
  const [note, setNote] = useState('');
  const [picked, setPicked] = useState<number[]>([]);
  const tagList = useJournalTags();
  const tags = tagList.data ?? [];
  const [done, setDone] = useState<string | null>(null);

  const p = Number(confidence);
  const okP = confidence.trim() !== '' && Number.isInteger(p) && p >= 1 && p <= 99;
  const u = Number(units);
  const okUnits = units.trim() === '' || (Number.isFinite(u) && u > 0);
  const { odds, missing } = oddsFor(run, {
    symbol: request.symbol,
    interval,
    entry: request.entry,
    stop: request.stop,
    target: request.target,
    h,
    bar,
  });
  const why = replay
    ? 'A Bar Replay is in the past: a decision is recorded only live'
    : isSecondInterval(interval)
      ? 'A seconds chart is not kept: record it on 1m or longer'
      : !okP
        ? 'Type your probability first, a whole percent from 1 to 99'
        : !okUnits
          ? 'Units taken: a number above 0, or empty for the size above'
          : stale
            ? 'Wait for the size of this drawing'
            : deskBar;
  const whyNotEntered = why ?? enteredBar;
  const send = (entered: boolean) => {
    setDone(null);
    record.mutate(
      {
        size: request,
        interval,
        adjusted,
        h,
        flat_by: isIntraday(interval) ? flatByOf(clock) : null,
        entered,
        confidence: p,
        units: units.trim() === '' ? null : u,
        note: note.trim(),
        odds,
        odds_missing: missing,
        // As the Odds tab reads the History form: no strategy picked, no setup.
        setup: form?.kind === 'strategy' && form.strategy === null ? null : form,
        tags: picked.filter((id) => tags.some((t) => t.id === id)), // one deleted meanwhile: out
      },
      {
        onSuccess: (d) => {
          setConfidence('');
          setUnits('');
          setNote('');
          setPicked([]);
          setDone(
            `Recorded as ${d.entered ? 'entered' : 'skipped'}, ${symbolName(d.symbol)} at your ${format(d.confidence / 100, 'fraction')}: see the Journal tab.`,
          );
        },
      },
    );
  };
  return (
    <section className={styles.section} aria-label="Record decision">
      <h3 className={styles.heading}>Record decision</h3>
      <div className={styles.settings}>
        <label className={styles.field}>
          Your P(target before stop), %
          <input
            type="number"
            inputMode="numeric"
            min={1}
            max={99}
            step={1}
            required
            value={confidence}
            aria-invalid={confidence.trim() !== '' && !okP}
            onChange={(event) => {
              setConfidence(event.target.value);
            }}
          />
        </label>
        <label className={styles.field}>
          Units taken (empty: the size above)
          <input
            type="number"
            inputMode="decimal"
            min={0}
            data-amount={amountMark(units)}
            value={units}
            aria-invalid={!okUnits}
            onChange={(event) => {
              setUnits(event.target.value);
            }}
          />
        </label>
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
      <TagPicker
        tags={tags}
        ready={tagList.isSuccess}
        value={picked}
        onChange={setPicked}
        label="Decision tags"
      />
      <p className={styles.note}>
        DT11’s probability:{' '}
        {odds === null
          ? `none (${missing ?? ''})`
          : odds.p === null
            ? `none (${odds.why ?? 'no probability'})`
            : `${format(odds.p, 'fraction')}, frozen with the decision`}
        . The size, the check, the regime and the session are frozen as they are now.
      </p>
      <div className={styles.check}>
        <Button
          size="sm"
          variant="primary"
          disabled={whyNotEntered !== undefined || record.isPending}
          title={whyNotEntered}
          onClick={() => {
            send(true);
          }}
        >
          Record as entered
        </Button>
        <Button
          size="sm"
          disabled={why !== undefined || record.isPending}
          title={why}
          onClick={() => {
            send(false);
          }}
        >
          Record as skipped
        </Button>
      </div>
      {(deskBar ?? enteredBar) !== undefined && (
        <p className={styles.note}>{deskBar ?? enteredBar}.</p>
      )}
      {done !== null && (
        <p className={styles.note} role="status">
          {done}
        </p>
      )}
      {record.isError && (
        <p className={styles.empty} role="alert">
          Not recorded: {errorText(record.error)}
        </p>
      )}
    </section>
  );
}
