import { useEffect, useMemo, useState } from 'react';

import { errorText } from '../api/client.ts';
import { useSymbols } from '../api/market.ts';
import { useRotation, type Basis, type Quadrant, type RotationPoint } from '../api/sectors.ts';
import { useWatchlists } from '../api/watchlists.ts';
import { formatDay } from '../components/calendar.ts';
import { format } from '../components/formatNumber.ts';
import { sectorColour } from '../components/sectorColour.ts';
import { LearnLink } from '../components/LearnLink.tsx';
import { GroupSelect } from './GroupSelect.tsx';
import styles from './Research.module.css';
import { CROWDED, RotationChart } from './RotationChart.tsx';
import { SectorDot } from './SectorDot.tsx';
import { Survivorship } from './Survivorship.tsx';
import { Button } from '../components/Button.tsx';

const STRENGTHS = [21, 63, 126];
const MOMENTUMS = [10, 21, 42];
const QUADRANT_WORD: Record<Quadrant, string> = {
  leading: 'Leading',
  weakening: 'Weakening',
  lagging: 'Lagging',
  improving: 'Improving',
};
/** The start of a set that is one of the user's watchlists (no sector is named so). */
const WATCHLIST = 'watchlist:';
/** The player's pace: one position of the trail per step. */
const STEP_MS = 700;

/** A symbol on day `until` (null: the last bar, as the API gave it); null when not there yet. A
 *  symbol with no trail (not enough bars) is as the API gave it on every day. The quadrant follows
 *  the API's rule (`app.analysis.sectors.quadrant`): 100 itself counts as above. */
function at(p: RotationPoint, until: string | null) {
  if (until === null || p.trail.length === 0) return { x: p.x, y: p.y, quadrant: p.quadrant };
  const t = p.trail.filter((s) => s.time <= until).at(-1);
  if (t === undefined) return null;
  const quadrant: Quadrant =
    t.x >= 100 ? (t.y >= 100 ? 'leading' : 'weakening') : t.y >= 100 ? 'improving' : 'lagging';
  return { x: t.x, y: t.y, quadrant };
}

/**
 * Sector rotation (E3, ADR 0068): each sector's ETF against the market, or a group's members
 * against its benchmark, or a watchlist's symbols against the market (LK5, ADR 0214), by relative strength and relative momentum, with its recent trail; and
 * the same numbers as a table.
 */
export function RotationTab({ basis, onEtfs }: { basis: Basis; onEtfs: () => void }) {
  const [chosen, setGroup] = useState('');
  const [strength, setStrength] = useState(63);
  const [momentum, setMomentum] = useState(21);
  const [active, setActive] = useState<string | null>(null);
  const [followed, setFollowed] = useState<string | null>(null);
  // The player: the day shown (ISO; null: the last bar, at rest), and whether it runs. A day, not
  // an index, so a refetch that adds days leaves it on the same date.
  const [day, setDay] = useState<string | null>(null);
  const [playing, setPlaying] = useState(false);
  const [normalized, setNormalized] = useState(false);
  const watchlists = useWatchlists().data ?? [];
  const list = watchlists.find((w) => chosen === WATCHLIST + w.name);
  // A list renamed or deleted since it was chosen: the default set again.
  const group = chosen.startsWith(WATCHLIST) && list === undefined ? '' : chosen;
  const query = useRotation({
    group,
    watchlist: list && { name: list.name, symbols: list.sections.flatMap((s) => s.symbols) },
    strength,
    momentum,
    basis,
    normalized,
  });
  const days = useMemo(
    () => [...new Set(query.data?.points.flatMap((p) => p.trail.map((t) => t.time)))].sort(),
    [query.data],
  );
  const lastFrame = Math.max(days.length - 1, 0);
  const shownFrame =
    day === null
      ? lastFrame
      : Math.max(
          days.findLastIndex((d) => d <= day),
          0,
        );
  // One step at a time to the last bar, where it comes to rest; it never loops. It stays `playing`
  // one step more, so the last move glides too.
  useEffect(() => {
    if (!playing) return;
    const timer = setTimeout(() => {
      if (day === null) {
        setPlaying(false);
        return;
      }
      const next = shownFrame + 1;
      setDay(next >= lastFrame ? null : (days[next] ?? null));
    }, STEP_MS);
    return () => {
      clearTimeout(timer);
    };
  }, [playing, day, shownFrame, lastFrame, days]);
  const follow = (symbol: string) => {
    setFollowed((was) => (was === symbol ? null : symbol));
  };
  // A new set or new lengths: the player and the followed symbol start again.
  const restart =
    <T,>(set: (value: T) => void) =>
    (value: T) => {
      set(value);
      setDay(null);
      setPlaying(false);
      setFollowed(null);
    };
  // The sector ETFs and a mixed list wear their sectors' colours; a group's members share one.
  const mixed = group === '' || list !== undefined;
  const symbols = useSymbols().data;
  const sectorOf = (symbol: string) => symbols?.find((s) => s.symbol === symbol)?.sector;
  const colourOf = mixed ? (symbol: string) => sectorColour(sectorOf(symbol)) : undefined;
  const data = query.data;
  const against = data?.benchmark?.display ?? 'the benchmark';
  const length = (name: string, value: number, values: number[], set: (n: number) => void) => (
    <label className={styles.field}>
      {name}
      <select
        value={value}
        onChange={(event) => {
          set(Number(event.target.value));
        }}
      >
        {values.map((v) => (
          <option key={v} value={v}>
            {v} sessions
          </option>
        ))}
      </select>
    </label>
  );

  return (
    <>
      <div className={styles.bar}>
        <GroupSelect label="Set" all="The sector ETFs" value={group} onChange={restart(setGroup)}>
          <optgroup label="Watchlists, against SPY">
            {watchlists.map((w) => (
              <option key={w.name} value={WATCHLIST + w.name}>
                {w.name}
              </option>
            ))}
          </optgroup>
        </GroupSelect>
        {length('Strength over', strength, STRENGTHS, restart(setStrength))}
        {length('Momentum over', momentum, MOMENTUMS, restart(setMomentum))}
        <label className={styles.field}>
          <input
            type="checkbox"
            checked={normalized}
            onChange={(event) => {
              setNormalized(event.target.checked);
            }}
          />
          In each symbol&apos;s own moves
        </label>
      </div>
      <div className={styles.page}>
        {query.isError && (
          <p className={styles.error} role="alert">
            {errorText(query.error)}
          </p>
        )}
        {data !== undefined && (
          <>
            {data.missing.length > 0 && (
              <p className={styles.note} role="status">
                Still downloading: {data.missing.join(', ')}.
              </p>
            )}
            {data.failed.length > 0 && (
              <p className={styles.error} role="alert">
                No daily bars could be loaded for {data.failed.join(', ')}.
              </p>
            )}
            {data.survivorship && <Survivorship onEtfs={onEtfs} />}
            <div className={styles.rotationLayout}>
              <div>
                <RotationChart
                  points={data.points}
                  until={day}
                  active={active}
                  followed={followed}
                  onActive={setActive}
                  onFollow={follow}
                  colourOf={colourOf}
                  playing={playing}
                  label={`Rotation against ${against}${day === null ? '' : ` on ${formatDay(day)}`}: ${data.points
                    .map((p) => [p, at(p, day)] as const)
                    .filter(([, now]) => now?.quadrant != null)
                    .map(([p, now]) => `${p.display} ${now?.quadrant ?? ''}`)
                    .join(', ')}`}
                />
                {days.length > 1 && (
                  <div className={styles.player} role="group" aria-label="Replay the trail">
                    <Button
                      size="sm"
                      onClick={() => {
                        if (playing) {
                          setPlaying(false);
                          return;
                        }
                        // From the start of the trail, or on from where it was paused.
                        if (day === null) setDay(days[0] ?? null);
                        setPlaying(true);
                      }}
                    >
                      {playing ? 'Pause' : 'Play'}
                    </Button>
                    <input
                      type="range"
                      aria-label="Day of the trail"
                      min={0}
                      max={lastFrame}
                      value={shownFrame}
                      aria-valuetext={formatDay(days[shownFrame] ?? '')}
                      onChange={(event) => {
                        setPlaying(false);
                        const next = Number(event.target.value);
                        setDay(next >= lastFrame ? null : (days[next] ?? null));
                      }}
                    />
                    <span className={styles.playerDay}>{formatDay(days[shownFrame] ?? '')}</span>
                  </div>
                )}
              </div>
              <table className={styles.table} aria-label="Rotation by symbol">
                <thead>
                  <tr>
                    {['Symbol', 'Relative strength', 'Relative momentum', 'Quadrant'].map((h) => (
                      <th key={h} scope="col">
                        {h}
                      </th>
                    ))}
                  </tr>
                </thead>
                <tbody>
                  {data.points.map((p) => {
                    const now = at(p, day);
                    return (
                      <tr
                        key={p.symbol}
                        className={
                          p.symbol === active || p.symbol === followed ? styles.pointed : undefined
                        }
                        onPointerEnter={() => {
                          setActive(p.symbol);
                        }}
                        onPointerLeave={() => {
                          setActive(null);
                        }}
                      >
                        <th scope="row">
                          <button
                            type="button"
                            className={styles.follow}
                            aria-pressed={followed === p.symbol}
                            title={`Follow ${p.display} on the map`}
                            onClick={() => {
                              follow(p.symbol);
                            }}
                          >
                            {mixed && <SectorDot sector={sectorOf(p.symbol)} />}
                            {p.display}
                          </button>
                        </th>
                        <td>{format(now?.x, 'number')}</td>
                        <td>{format(now?.y, 'number')}</td>
                        <td>
                          {now === null
                            ? 'not there yet'
                            : now.quadrant === null
                              ? p.stopped === null
                                ? 'not enough bars'
                                : `no bars since ${formatDay(p.stopped)}`
                              : QUADRANT_WORD[now.quadrant]}
                        </td>
                      </tr>
                    );
                  })}
                </tbody>
              </table>
            </div>
            <p className={styles.note}>
              Against {against}
              {data.basis === 'price' && basis === 'total' && !query.isPlaceholderData
                ? ' (price returns: an index)'
                : ''}
              : relative strength is the price over the benchmark&apos;s, against its own average of{' '}
              {data.strength} sessions; relative momentum is that strength against its own average
              of {data.momentum}. Both are 100 on their average.{' '}
              {data.normalized &&
                "A distance from 100 is counted in the symbol's own typical one-day moves against it: 102 is two of them above. The quadrants are the same either way. "}
              {data.converted.length > 0 &&
                `${data.converted.join(', ')}: taken to dollars, so the move holds the exchange rate's too. `}
              A trail is the last {data.trail} positions, {data.step} sessions apart; Play runs it
              from its first, and a symbol&apos;s name follows it
              {data.points.length > CROWDED
                ? ` (with more than ${String(CROWDED)} symbols, a trail shows for the one pointed at or followed)`
                : ''}
              . ChartLab&apos;s own formula, not the published Relative Rotation Graph&apos;s.
              Explained in <LearnLink target="sector-rotation">Sector rotation</LearnLink>.
            </p>
          </>
        )}
      </div>
    </>
  );
}
