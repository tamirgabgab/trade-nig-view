import type { KeyboardEvent, MouseEvent } from 'react';

import { SWEEP_PARAMS, type EquitySweepResult } from '../api/equitySweep.ts';
import { paramValue, sweepValue } from './equitySweepCase.ts';
import styles from './EquitySweepPanel.module.css';
import { scale } from './plotScale.ts';

const W = 600;
const H = 140;
const BOTTOM = 16;
const LEFT = 4;

/**
 * One swept parameter (ES3c): the metric against it, a gap where a case was skipped. The pointer
 * or the arrow keys move the cursor, a click or Enter shows that case.
 */
export function EquitySweepLine({
  result: r,
  currency,
  cursor,
  onCursor,
  onPick,
}: {
  result: EquitySweepResult;
  currency: string | undefined;
  cursor: number | null;
  onCursor: (k: number) => void;
  onPick: (k: number) => void;
}) {
  const n = r.x.length;
  const finite = r.value.filter((v): v is number => v !== null);
  const lo = Math.min(0, ...finite);
  const hi = Math.max(0, ...finite);
  const x = scale([r.x[0] ?? 0, r.x.at(-1) ?? 1], [LEFT, W - 4]);
  const y = scale([lo, hi > lo ? hi : lo + 1], [H - BOTTOM, 4]);
  // Runs of computed cases, one polyline each.
  const runs: string[] = [];
  let run: string[] = [];
  r.value.forEach((v, k) => {
    if (v === null) {
      if (run.length > 0) runs.push(run.join(' '));
      run = [];
    } else run.push(`${String(x(r.x[k] ?? 0))},${String(y(v))}`);
  });
  if (run.length > 0) runs.push(run.join(' '));
  const nearest = (event: MouseEvent<SVGSVGElement>) => {
    const box = event.currentTarget.getBoundingClientRect();
    const at = ((event.clientX - box.left) / Math.max(box.width, 1)) * W;
    let best = 0;
    r.x.forEach((v, k) => {
      if (Math.abs(x(v) - at) < Math.abs(x(r.x[best] ?? 0) - at)) best = k;
    });
    return best;
  };
  const onKey = (event: KeyboardEvent) => {
    const k = cursor ?? 0;
    const to = { ArrowLeft: k - 1, ArrowRight: k + 1, Home: 0, End: n - 1 }[event.key];
    if (to !== undefined) {
      event.preventDefault();
      onCursor(Math.min(Math.max(to, 0), n - 1));
    } else if (event.key === 'Enter' && cursor !== null) onPick(cursor);
  };
  const at = cursor === null ? null : r.x[cursor];
  const v = cursor === null ? null : r.value[cursor];
  return (
    <figure className={styles.figure}>
      <svg
        viewBox={`0 0 ${String(W)} ${String(H)}`}
        role="group"
        tabIndex={0}
        aria-label={`${SWEEP_PARAMS[r.x_param].label} against the metric: arrow keys move, Enter shows the case on the chart`}
        aria-describedby="equity-sweep-readout"
        className={styles.plot}
        onPointerMove={(event) => {
          onCursor(nearest(event));
        }}
        onClick={(event) => {
          onPick(nearest(event));
        }}
        onKeyDown={onKey}
      >
        {lo < 0 && hi > 0 && (
          <line className={styles.zero} x1={LEFT} x2={W - 4} y1={y(0)} y2={y(0)} />
        )}
        {runs.map((points, i) => (
          <polyline key={i} className={styles.line} points={points} />
        ))}
        {at !== undefined && at !== null && (
          <line className={styles.cursor} x1={x(at)} x2={x(at)} y1={2} y2={H - BOTTOM} />
        )}
        {at !== undefined && at !== null && v !== null && v !== undefined && (
          <circle className={styles.dot} cx={x(at)} cy={y(v)} r={4} />
        )}
        <text className={styles.tick} x={LEFT} y={H - 3}>
          {paramValue(r.x[0], r.x_param)}
        </text>
        <text className={`${styles.tick} ${styles.end}`} x={W - 4} y={H - 3}>
          {paramValue(r.x.at(-1), r.x_param)}
        </text>
        <text className={styles.tick} x={LEFT} y={12}>
          {sweepValue(hi, r.metric, currency)}
        </text>
      </svg>
    </figure>
  );
}
