import { History } from 'lucide-react';

import { instanceLabel, useIndicatorList, type Params } from '../../api/indicators.ts';
import { useSymbols } from '../../api/market.ts';
import { useChartStore } from '../../store/chartStore.ts';
import { useIndicatorStore } from '../../store/indicatorStore.ts';
import { useReplayStore } from '../../store/replayStore.ts';
import styles from './Lab.module.css';
import { withDefaults } from './labModel.ts';
import { datesIn } from '../calendar.ts';
import { Button } from '../Button.tsx';

export interface ReplayBlock {
  kind: 'replay';
  /** The universe's provider symbol, e.g. 'SPY' or '^GSPC'. */
  symbol: string;
  /** 'YYYY-MM-DD': the replay starts at the last bar on or before that day. */
  date: string;
  /** '1h' replays hourly bars (VWAP); daily by default. */
  interval?: '1D' | '1h';
  indicators?: { id: string; params?: Params }[];
  /** A guided exercise: what to do, step by step (plain text). */
  steps?: string[];
  /** What to look for, hidden until the reader asks (plain text). */
  reveal?: string;
}

const sameParams = (a: Params, b: Params) => Object.keys(b).every((key) => a[key] === b[key]);

/**
 * An exercise card's "Start in Replay": the chart switches to the symbol (daily or hourly), gets the
 * page's indicators (unless already on) and replays from the date.
 */
export function ReplayLab({ block }: { block: ReplayBlock }) {
  const specs = useIndicatorList().data ?? [];
  const display = useSymbols().data?.find((s) => s.symbol === block.symbol)?.display;
  const indicators = (block.indicators ?? []).map(({ id, params }) => {
    const spec = specs.find((s) => s.id === id);
    const full = withDefaults(spec, params);
    return { id, params: full, label: spec === undefined ? id : instanceLabel(spec, full) };
  });

  const start = () => {
    useReplayStore.getState().exit(); // the interval is locked while a replay runs
    const chart = useChartStore.getState();
    chart.setSymbol(block.symbol);
    chart.setInterval(block.interval ?? '1D');
    const store = useIndicatorStore.getState();
    for (const { id, params } of indicators) {
      const on = store.instances.some((i) => i.id === id && sameParams(i.params, params));
      if (!on) store.add(id, params);
    }
    useReplayStore.getState().start(block.symbol, block.date);
  };

  return (
    <section className={styles.lab} aria-label="Replay exercise">
      <div className={styles.controls}>
        <Button size="sm" onClick={start}>
          <History size={16} aria-hidden="true" />
          Start in Replay
        </Button>
        <span>
          {display ?? block.symbol}, {block.interval === '1h' ? 'hourly' : 'daily'}, from{' '}
          {datesIn(block.date)}
          {indicators.length > 0 && ` with ${indicators.map((i) => i.label).join(', ')}`}
        </span>
      </div>
      {block.steps !== undefined && block.steps.length > 0 && (
        <ol className={styles.steps}>
          {block.steps.map((step, i) => (
            // A static list: the position is the step's identity.
            <li key={i}>{step}</li>
          ))}
        </ol>
      )}
      {block.reveal !== undefined && (
        <details className={styles.reveal}>
          <summary>What to look for</summary>
          <p>{block.reveal}</p>
        </details>
      )}
    </section>
  );
}
