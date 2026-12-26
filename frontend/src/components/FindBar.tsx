import { ChevronLeft, ChevronRight, X } from 'lucide-react';
import { useEffect, useRef, type KeyboardEvent } from 'react';

import { useChartDataStore } from '../store/chartDataStore.ts';
import { useChartStore } from '../store/chartStore.ts';
import { useFindStore } from '../store/findStore.ts';
import { usePracticeStore } from '../store/practiceStore.ts';
import { useReplayStore } from '../store/replayStore.ts';
import { useUiStore } from '../store/uiStore.ts';
import { Button } from './Button.tsx';
import { ExpressionField } from './ExpressionField.tsx';
import styles from './FindBar.module.css';
import { formatBarTime } from './formatClock.ts';
import { IconButton } from './IconButton.tsx';
import { SegmentedControl } from './SegmentedControl.tsx';
import { useDisplayTimeZone } from './useDisplayTimeZone.ts';
import { findText, useFind } from './useFind.ts';
import { restoreFocus } from './usePresence.ts';

const ICON = 16;

/**
 * Find on the chart (WV1), over the charts: where a condition became true on the active one, or
 * where the watcher open in the Logic analyzer fired. Enter and Shift+Enter in the field go to the
 * next and the one before; the first goes to the newest. In a bar replay, Play pauses there, and a
 * button runs straight to it (not in a practice, which moves forward by itself).
 */
export function FindBar() {
  const { calls, text, pauses } = useFindStore();
  const { close, setText, setWatcher, setPauses, setFound } = useFindStore.getState();
  const find = useFind(true);
  const zone = useDisplayTimeZone();
  const interval = useChartStore((s) => s.interval);
  const replaying = useReplayStore((s) => s.mode === 'on');
  const practising = usePracticeStore((s) => s.session !== null);
  const bar = useRef<HTMLDivElement>(null);
  /** Enter pressed before the answer was in: which way to go once it is. */
  const pending = useRef(0);
  const back = useRef<HTMLButtonElement>(null);
  const last = find.times.length - 1;

  const go = (by: number) => {
    const k = find.at < 0 ? last : find.at + by;
    const time = find.times[k];
    if (time === undefined) return;
    setFound(find.key, time);
    useChartDataStore.getState().focusBar(time);
  };
  useEffect(() => {
    if (pending.current === 0 || find.waiting) return;
    const by = pending.current;
    pending.current = 0;
    go(by);
  });

  const opener = useRef<Element | null>(null);
  useEffect(() => {
    if (useFindStore.getState().answered === calls) return;
    useFindStore.setState({ answered: calls });
    if (bar.current?.contains(document.activeElement) !== true)
      opener.current = document.activeElement;
    const field = bar.current?.querySelector<HTMLInputElement>('input:not([type])');
    (field ?? back.current)?.focus(); // a watcher has no field: Enter goes back through its firings
    field?.select();
  }, [calls]);
  useEffect(() => {
    const node = bar.current;
    return () => {
      restoreFocus(opener.current, node);
    };
  }, []);

  const onKeyDown = (event: KeyboardEvent<HTMLDivElement>) => {
    // The full editor is drawn elsewhere, but its keys come up through here too.
    if (!(event.target instanceof HTMLElement) || !event.currentTarget.contains(event.target))
      return;
    if (event.key === 'Escape') {
      event.preventDefault();
      close();
    } else if (event.key === 'Enter' && event.target instanceof HTMLInputElement) {
      event.preventDefault();
      const by = event.shiftKey ? -1 : 1;
      if (find.waiting) pending.current = by;
      else go(by);
    }
  };

  const run = () => {
    if (find.next === undefined) {
      useUiStore.getState().showToast('It does not become true again before the latest bar');
      return;
    }
    useReplayStore.getState().runTo(find.next);
    setFound(find.key, find.next);
  };
  const time = find.times[find.at];

  return (
    <div
      ref={bar}
      className={styles.bar}
      role="search"
      aria-label="Find on the chart"
      onKeyDown={onKeyDown}
    >
      {find.watcher !== null && (
        <SegmentedControl
          label="Find"
          className={styles.source}
          options={[
            { value: 'text', label: 'Expression' },
            {
              value: 'watcher',
              label: `Firings of ${find.watcher}`,
              title: 'The watcher open in the Logic analyzer: its firings, in the log or not',
            },
          ]}
          value={find.own ? 'watcher' : 'text'}
          onChange={(of) => {
            setWatcher(of === 'watcher');
          }}
        />
      )}
      {!find.own && (
        <span className={styles.field}>
          <ExpressionField
            label="Condition to find"
            want="bool"
            interval={interval}
            value={text}
            onChange={setText}
          />
        </span>
      )}
      <IconButton
        ref={back}
        label="Previous one"
        shortcut="Shift+Enter"
        icon={<ChevronLeft size={ICON} />}
        aria-disabled={last < 0 || find.at === 0}
        onClick={() => {
          go(-1);
        }}
      />
      <IconButton
        label="Next one"
        shortcut="Enter"
        icon={<ChevronRight size={ICON} />}
        aria-disabled={last < 0 || find.at === last}
        onClick={() => {
          go(1);
        }}
      />
      <span className={styles.status} role="status">
        {findText(find, replaying)}
        {time !== undefined && ` · ${formatBarTime(time, zone)}`}
      </span>
      {replaying && (
        <>
          <label className={styles.check}>
            <input
              type="checkbox"
              checked={pauses}
              onChange={(event) => {
                setPauses(event.target.checked);
              }}
            />
            Pause Play there
          </label>
          {!practising && (
            <Button size="sm" disabled={find.bars === null} onClick={run}>
              Run to the next one
            </Button>
          )}
        </>
      )}
      <IconButton
        className={styles.close}
        label="Close Find"
        shortcut="Esc"
        icon={<X size={ICON} />}
        tooltipSide="left"
        onClick={close}
      />
    </div>
  );
}
