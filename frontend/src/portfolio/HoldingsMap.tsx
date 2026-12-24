import { useState, type KeyboardEvent } from 'react';

import type { LedgerAccount, LedgerHolding, LedgerOverview } from '../api/ledger.ts';
import { format } from '../components/formatNumber.ts';
import { SegmentedControl } from '../components/SegmentedControl.tsx';
import { neighbour, squarify, type Tile } from '../components/treemap.ts';
import { useChartWidth } from '../planner/useChartWidth.ts';
import { diverging, signedPercent } from '../research/format.ts';
import research from '../research/Research.module.css';
import { useChartStore } from '../store/chartStore.ts';
import { useUiStore } from '../store/uiStore.ts';
import { BASKET_KINDS, dayPercent, gainMoney, holdingId, money } from './ledgerView.ts';
import styles from './Portfolio.module.css';

const GAP = 2;

/** What a square's colour says, and the percent that takes its strongest colour. */
const COLORS = {
  day: { label: 'Day’s change', full: 3 },
  gain: { label: 'Gain', full: 50 },
} as const;
type Color = keyof typeof COLORS;

/** A holding with its numbers of today, a row of Holdings' table; null: not known. */
type Held = Pick<
  LedgerHolding,
  'account_id' | 'symbol' | 'chart_symbol' | 'has_bars' | 'currency' | 'name'
> &
  Record<'value' | 'weight' | 'gain' | 'gain_pct', number | null> & {
    account: string;
    day: { amount: number; base: number } | null;
  };

interface Square {
  id: string;
  /** The symbol, or what the rest of an account is. */
  name: string;
  about: string;
  symbol: string | undefined;
  /** In shekels: the square's size. */
  value: number;
  percent: Record<Color, number | null>;
  amount: Record<Color, number | null>;
  /** Null: nothing to open (cash, a fund's balance). */
  open: (() => void) | null;
}

/**
 * What the accounts hold beside their holdings: cash, or a fund of balances. A fund with a basket
 * has its day's change; cash has no price, so no colour.
 */
function rests(
  rows: readonly Held[],
  overview: LedgerOverview,
  accounts: readonly LedgerAccount[],
) {
  return accounts.flatMap((a): Square[] => {
    const whole = overview.accounts[String(a.id)];
    if (whole === undefined) return [];
    const held = rows.filter((r) => r.account_id === a.id);
    const fund = BASKET_KINDS.has(a.kind) && a.kind !== 'model' && held.length === 0;
    const day = fund && !whole.still.includes(a.name) ? whole.day : null;
    return [
      {
        id: `rest-${String(a.id)}`,
        name: fund ? a.name : accounts.length > 1 ? `Cash, ${a.name}` : 'Cash',
        about: '',
        symbol: undefined,
        value: whole.value - held.reduce((s, r) => s + (r.value ?? 0), 0),
        percent: { day: day && dayPercent(day), gain: null },
        amount: { day: day && day.amount, gain: null },
        open: null,
      },
    ];
  });
}

/**
 * The holdings as a map (QW5, ADR 0254): a square a holding, as large as its value, so its share of
 * the area is its weight, coloured by the day's change or by the gain; the cash and the funds are
 * in it too. A click opens the holding, as in the table, which has the same numbers. One Tab stop:
 * the arrows go to the square beside.
 */
export function HoldingsMap({
  rows,
  overview,
  accounts,
  onPrices,
}: {
  rows: readonly Held[];
  overview: LedgerOverview;
  /** The accounts shown, a Model beside real ones left out as in the table's total. */
  accounts: readonly LedgerAccount[];
  onPrices: (h: Held) => void;
}) {
  const [ref, width] = useChartWidth();
  const [color, setColor] = useState<Color>('day');
  const [at, setAt] = useState<string | null>(null);
  const real = accounts.filter((a) => a.kind !== 'model');
  const shown = real.length > 0 ? real : accounts;
  const ids = new Set(shown.map((a) => a.id));
  const held = rows.filter((r) => ids.has(r.account_id));
  const squares: Square[] = [
    ...held.map((r) => ({
      id: holdingId(r),
      name: r.symbol,
      about: [r.name, r.account].filter(Boolean).join(', '),
      symbol: r.chart_symbol,
      value: r.value ?? 0,
      percent: { day: r.day && dayPercent(r.day), gain: r.gain_pct },
      amount: { day: r.day && r.day.amount, gain: r.gain },
      open: () => {
        if (!r.has_bars) {
          onPrices(r);
          return;
        }
        useChartStore.getState().setSymbol(r.chart_symbol);
        useUiStore.getState().setView('chart');
      },
    })),
    ...rests(held, overview, shown),
  ];
  const height = Math.round(Math.min(Math.max(width * 0.45, 260), 440));
  const boxes = squarify(
    squares.map((s) => s.value),
    { x: 0, y: 0, w: width, h: height },
  );
  // A square too small to see is left out, so no hidden button takes the focus.
  const placed = squares
    .map((s, i) => ({ ...s, box: boxes[i] }))
    .filter((s): s is Square & { box: Tile } => (s.box?.w ?? 0) > GAP && (s.box?.h ?? 0) > GAP);
  const left = squares.filter((s) => s.value !== 0 && !placed.some((p) => p.id === s.id));
  const buttons = placed.filter((s) => s.open !== null);
  const stop = buttons.some((s) => s.id === at) ? at : buttons[0]?.id;
  const whole = overview.total.value;
  const { full, label } = COLORS[color];

  const onKeyDown = (event: KeyboardEvent<HTMLDivElement>) => {
    // Alt+← is the browser's Back.
    if (event.altKey || event.ctrlKey || event.metaKey || event.shiftKey) return;
    const from = buttons.findIndex((s) => s.id === stop);
    const next =
      buttons[
        neighbour(
          buttons.map((s) => s.box),
          from,
          event.key,
        ) ?? -1
      ];
    if (next === undefined) return;
    event.preventDefault();
    setAt(next.id);
    event.currentTarget
      .querySelector<HTMLElement>(`[data-square="${CSS.escape(next.id)}"]`)
      ?.focus();
  };

  return (
    <>
      <div className={research.mapBar}>
        <SegmentedControl
          label="Colour of the map"
          options={(['day', 'gain'] as const).map((c) => ({ value: c, label: COLORS[c].label }))}
          value={color}
          onChange={setColor}
        />
        <div className={research.legend} aria-hidden="true">
          <span>{signedPercent(-full / 100)}</span>
          <span className={research.scale} />
          <span>{signedPercent(full / 100)}</span>
        </div>
      </div>
      <div
        ref={ref}
        className={research.map}
        style={{ height }}
        role="group"
        aria-label={`Holdings by value, coloured by the ${label.toLowerCase()}`}
        onKeyDown={onKeyDown}
      >
        {placed.map((s) => {
          const percent = s.percent[color];
          const change = percent === null ? null : format(percent, 'percent', { signed: true });
          const weight =
            real.length > 0 && whole > 0 ? format((100 * s.value) / whole, 'percent') : null;
          const facts = [
            ...(s.about === '' ? [] : [s.about]),
            `${money(s.value, 'ILS')}${weight === null ? '' : `, ${weight} of the portfolio`}`,
            change === null
              ? s.open === null && color === 'gain'
                ? 'no gain of its own'
                : `no ${label.toLowerCase()} known`
              : `${label.toLowerCase()} ${gainMoney(s.amount[color], 'ILS')}`,
          ].join('; ');
          const { box } = s;
          const look = {
            className: `${research.tile ?? ''} ${change === null ? (styles.still ?? '') : ''}`,
            title: `${s.name}${change === null ? '' : ` ${change}`}: ${facts}`,
            style: {
              left: box.x,
              top: box.y,
              width: box.w - GAP,
              height: box.h - GAP,
              background: percent === null ? undefined : diverging(percent, full),
            },
          };
          const text = box.w >= 44 && box.h >= 30 && (
            <>
              <span className={research.tileSymbol}>{s.name}</span>
              {box.h >= 46 && <span>{change ?? weight}</span>}
              {box.h >= 64 && change !== null && weight !== null && <span>{weight}</span>}
            </>
          );
          return s.open === null ? (
            <div key={s.id} {...look} role="img" aria-label={look.title}>
              {text}
            </div>
          ) : (
            <button
              key={s.id}
              type="button"
              {...look}
              // The name starts with what the square shows (WCAG 2.5.3).
              aria-label={look.title}
              data-square={s.id}
              data-symbol-menu={s.symbol}
              tabIndex={s.id === stop ? 0 : -1}
              onFocus={() => {
                setAt(s.id);
              }}
              onClick={s.open}
            >
              {text}
            </button>
          );
        })}
      </div>
      {left.length > 0 && (
        <p className={styles.note}>
          Not in the map (too small to draw, or below zero): {left.map((s) => s.name).join(', ')}.
        </p>
      )}
    </>
  );
}
