import { useEffect, useRef, type KeyboardEvent, type MouseEvent } from 'react';

import { SWEEP_PARAMS, type EquitySweepResult } from '../api/equitySweep.ts';
import { useThemeStore } from '../store/themeStore.ts';
import { paramValue } from './equitySweepCase.ts';
import styles from './EquitySweepPanel.module.css';
import { EQUITY_COLORS } from './useEquityCompareChart.ts';

/**
 * Two swept parameters (ES3c): a cell a case, x across and y up, a diverging scale around 0 (one
 * hue below, the other above, the surface at 0; the winner: the regular's colour or the ESPP's), a
 * skipped case left empty. One canvas pixel a cell, scaled up; the pointer or the arrow keys move
 * the cursor, a click or Enter shows that case.
 */
export function EquitySweepHeat({
  result: r,
  cursor,
  onCursor,
  onPick,
}: {
  result: EquitySweepResult;
  cursor: number | null;
  onCursor: (k: number) => void;
  onPick: (k: number) => void;
}) {
  const ref = useRef<HTMLCanvasElement>(null);
  const nx = r.x.length;
  const ny = r.y.length;
  const theme = useThemeStore((st) => st.theme);
  useEffect(() => {
    const canvas = ref.current;
    const context = canvas?.getContext('2d');
    if (canvas == null || context == null) return;
    const css = getComputedStyle(canvas);
    const winner = r.metric === 'winner';
    // The winner wears the buyers' colours; any other metric the diverging pair.
    const above = winner ? EQUITY_COLORS.espp : css.getPropertyValue('--color-series-1');
    const below = winner ? EQUITY_COLORS.regular : css.getPropertyValue('--color-series-2');
    const big = Math.max(...r.value.map((v) => Math.abs(v ?? 0)), Number.MIN_VALUE);
    context.clearRect(0, 0, nx, ny);
    r.value.forEach((v, k) => {
      if (v === null) return;
      const shade = winner ? (v > 0 ? 1 : -1) : v / big;
      context.fillStyle = shade >= 0 ? above : below;
      context.globalAlpha = Math.abs(shade);
      context.fillRect(Math.floor(k / ny), ny - 1 - (k % ny), 1, 1);
    });
  }, [r, nx, ny, theme]);

  const cell = (event: MouseEvent<HTMLCanvasElement>) => {
    const box = event.currentTarget.getBoundingClientRect();
    const ix = Math.floor(((event.clientX - box.left) / Math.max(box.width, 1)) * nx);
    const iy = ny - 1 - Math.floor(((event.clientY - box.top) / Math.max(box.height, 1)) * ny);
    return Math.min(Math.max(ix, 0), nx - 1) * ny + Math.min(Math.max(iy, 0), ny - 1);
  };
  const onKey = (event: KeyboardEvent) => {
    const k = cursor ?? 0;
    const ix = Math.floor(k / ny);
    const iy = k % ny;
    const to = {
      ArrowLeft: [ix - 1, iy],
      ArrowRight: [ix + 1, iy],
      ArrowUp: [ix, iy + 1],
      ArrowDown: [ix, iy - 1],
    }[event.key];
    if (to !== undefined) {
      event.preventDefault();
      const [a = 0, b = 0] = to;
      onCursor(Math.min(Math.max(a, 0), nx - 1) * ny + Math.min(Math.max(b, 0), ny - 1));
    } else if (event.key === 'Enter' && cursor !== null) onPick(cursor);
  };
  const y = r.y_param ?? 'holding';
  return (
    <figure className={styles.heat}>
      <span className={styles.yAxis}>
        <span>{paramValue(r.y.at(-1), y)}</span>
        <span>{SWEEP_PARAMS[y].label}</span>
        <span>{paramValue(r.y[0], y)}</span>
      </span>
      <div className={styles.cells}>
        <div className={styles.grid}>
          <canvas
            ref={ref}
            width={nx}
            height={ny}
            tabIndex={0}
            role="group"
            aria-label={`${SWEEP_PARAMS[r.x_param].label} across, ${SWEEP_PARAMS[y].label} up: arrow keys move, Enter shows the case on the chart`}
            aria-describedby="equity-sweep-readout"
            onPointerMove={(event) => {
              onCursor(cell(event));
            }}
            onClick={(event) => {
              onPick(cell(event));
            }}
            onKeyDown={onKey}
          />
          {cursor !== null && (
            <span
              className={styles.cell}
              style={{
                left: `${String((Math.floor(cursor / ny) / nx) * 100)}%`,
                top: `${String(((ny - 1 - (cursor % ny)) / ny) * 100)}%`,
                width: `${String(100 / nx)}%`,
                height: `${String(100 / ny)}%`,
              }}
            />
          )}
        </div>
        <span className={styles.xAxis}>
          <span>{paramValue(r.x[0], r.x_param)}</span>
          <span>{SWEEP_PARAMS[r.x_param].label}</span>
          <span>{paramValue(r.x.at(-1), r.x_param)}</span>
        </span>
      </div>
    </figure>
  );
}
