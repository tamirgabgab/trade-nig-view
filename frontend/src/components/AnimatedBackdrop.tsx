import { useEffect, useMemo, useRef } from 'react';

import { useSymbols, useShownQuotes } from '../api/market.ts';
import { isSynthetic } from '../api/synthetic.ts';
import type { ChartEngine } from '../chart/ChartEngine.ts';
import { readChartTheme, withAlpha } from '../chart/theme.ts';
import { useReplayStore } from '../store/replayStore.ts';
import { useSettingsStore } from '../store/settingsStore.ts';
import { useShownTheme, useTerminal } from './useShownTheme.ts';
import {
  auroraBlobs,
  candleField,
  stepCandles,
  tickerOffset,
  tickerText,
  type DriftCandle,
} from './animatedScenes.ts';
import styles from './ChartBackdrop.module.css';
import { useReducedMotion } from './useReducedMotion.ts';

export type AnimatedKind = 'candles' | 'ticker' | 'aurora';

/** Frames a second at most: a background does not need more. */
const FPS = 30;
const TICKER_SPEED = 24; // px a second
const TICKER_FONT = 12;
/** The Ticker's band under the volume, in CSS px (ER1). */
const TAPE_BAND = 22;
/** The backgrounds' strength (`.ux-profile.md`: about 12 % at most behind the bars). */
const ALPHA = 0.12;

/**
 * An animated chart background on its own canvas behind the chart: drifting candles, a ticker
 * tape of the watchlist, or a slow aurora. At most 30 frames a second; paused while the tab is
 * hidden or a replay plays; one still frame when motion is reduced (Settings or the system).
 */
export function AnimatedBackdrop({
  kind,
  engine = null,
}: {
  kind: AnimatedKind;
  /** The active chart's engine, which keeps the Ticker's band (ER1); null draws no tape. */
  engine?: Pick<ChartEngine, 'setTapeBand' | 'tapeArea' | 'onPaneLayout' | 'onPlotResize'> | null;
}) {
  const canvasRef = useRef<HTMLCanvasElement>(null);
  // The scene survives a new tape or theme: only its drawing restarts.
  const elapsedRef = useRef(0);
  const candlesRef = useRef<DriftCandle[]>(candleField());
  const tapeRef = useRef('');
  // A theme change repaints in the new colours.
  const accent = useSettingsStore((s) => s.accent);
  const pnl = useSettingsStore((s) => s.pnl);
  const themeKey = `${useShownTheme()}/${accent}/${pnl}/${String(useTerminal())}`;
  const playing = useReplayStore((s) => s.playing);
  const reduced = useReducedMotion();
  // Today's quotes would give away a replay's future: no tape while one runs.
  const replaying = useReplayStore((s) => s.mode !== 'off');
  const quotes = useShownQuotes().data;
  const symbols = useSymbols().data;
  const tape = useMemo(
    () =>
      replaying
        ? ''
        : tickerText(
            // The market's tape: no invented (synthetic) series in it.
            (quotes ?? []).flatMap((q) => {
              const info = symbols?.find((s) => s.symbol === q.symbol);
              return isSynthetic(info)
                ? []
                : [{ display: info?.display ?? q.symbol, last: q.last, changePct: q.changePct }];
            }),
          ),
    [quotes, symbols, replaying],
  );

  useEffect(() => {
    tapeRef.current = tape;
  }, [tape]);

  // The band is kept while a tape is drawn, and given back to the bars after (a replay, another
  // background, another active chart).
  const band = kind === 'ticker' && !replaying ? engine : null;
  useEffect(() => {
    if (band === null) return;
    band.setTapeBand(TAPE_BAND);
    return () => {
      band.setTapeBand(0);
    };
  }, [band]);

  useEffect(() => {
    const canvas = canvasRef.current;
    const context = canvas?.getContext('2d') ?? null;
    if (canvas === null || context === null) return;
    const ctx = context;
    const theme = readChartTheme();
    let frame = 0;
    let last = performance.now();

    const draw = () => {
      const ratio = window.devicePixelRatio || 1;
      const w = canvas.clientWidth;
      const h = canvas.clientHeight;
      if (canvas.width !== Math.round(w * ratio) || canvas.height !== Math.round(h * ratio)) {
        canvas.width = Math.round(w * ratio);
        canvas.height = Math.round(h * ratio);
      }
      ctx.setTransform(ratio, 0, 0, ratio, 0, 0);
      ctx.clearRect(0, 0, w, h);
      if (kind === 'candles') {
        for (const c of candlesRef.current) {
          const x = c.x * w;
          const color = withAlpha(c.up ? theme.candleUp : theme.candleDown, ALPHA);
          ctx.fillStyle = color;
          ctx.strokeStyle = color;
          ctx.lineWidth = 3;
          ctx.beginPath();
          ctx.moveTo(x, (c.y - c.wick) * h);
          ctx.lineTo(x, (c.y + c.body + c.wick) * h);
          ctx.stroke();
          ctx.fillRect(x - 10, c.y * h, 20, c.body * h);
        }
      } else if (kind === 'aurora') {
        const colors = [theme.line, theme.compare2, theme.up];
        for (const b of auroraBlobs(elapsedRef.current)) {
          const r = b.r * Math.max(w, h);
          const g = ctx.createRadialGradient(b.x * w, b.y * h, 0, b.x * w, b.y * h, r);
          g.addColorStop(0, withAlpha(colors[b.slot] ?? theme.line, ALPHA));
          g.addColorStop(1, withAlpha(colors[b.slot] ?? theme.line, 0));
          ctx.fillStyle = g;
          ctx.fillRect(0, 0, w, h);
        }
      } else {
        // In its band under the volume, cut before the price scale (ER1).
        const area = band?.tapeArea() ?? null;
        if (area === null || tapeRef.current === '') return;
        ctx.save();
        ctx.beginPath();
        ctx.rect(0, area.top, area.width, area.height);
        ctx.clip();
        ctx.font = `${String(TICKER_FONT)}px ${theme.fontFamily}`;
        ctx.textBaseline = 'middle';
        ctx.fillStyle = withAlpha(theme.text, 0.3);
        const text = `${tapeRef.current}     `;
        const width = ctx.measureText(text).width;
        const x = -tickerOffset(elapsedRef.current, TICKER_SPEED, width);
        const y = area.top + area.height / 2;
        for (let at = x; at < area.width; at += width) ctx.fillText(text, at, y);
        ctx.restore();
      }
    };

    const tick = (now: number) => {
      frame = requestAnimationFrame(tick);
      const dt = (now - last) / 1000;
      if (dt < 1 / FPS) return;
      last = now;
      // A long gap (a hidden tab) does not jump the scene.
      const step = Math.min(dt, 0.1);
      elapsedRef.current += step;
      candlesRef.current = stepCandles(candlesRef.current, step);
      draw();
    };

    draw();
    const animate = !reduced && !playing;
    const start = () => {
      if (!animate || frame !== 0 || document.hidden) return;
      last = performance.now();
      frame = requestAnimationFrame(tick);
    };
    const stop = () => {
      cancelAnimationFrame(frame);
      frame = 0;
    };
    const onVisibility = () => {
      if (document.hidden) stop();
      else start();
    };
    start();
    document.addEventListener('visibilitychange', onVisibility);
    // A still frame follows the chart's size (a grid, the side panel), its panes (an indicator
    // pane added, a separator dragged) and its price scale's width, as the tape's band does.
    const still = () => {
      if (frame === 0) draw();
    };
    const resized = typeof ResizeObserver === 'undefined' ? null : new ResizeObserver(still);
    resized?.observe(canvas);
    const offPanes = band?.onPaneLayout(still);
    const offPlot = band?.onPlotResize(still);
    return () => {
      stop();
      resized?.disconnect();
      offPanes?.();
      offPlot?.();
      document.removeEventListener('visibilitychange', onVisibility);
    };
    // The tape's text too: a still frame is drawn again when the quotes arrive.
  }, [kind, playing, themeKey, reduced, band, tape]);

  return <canvas ref={canvasRef} className={styles.svg} data-animated={kind} />;
}
