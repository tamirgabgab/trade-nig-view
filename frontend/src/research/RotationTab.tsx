import { useState } from 'react';

import { errorText } from '../api/client.ts';
import { useSymbols } from '../api/market.ts';
import { useRotation, type Basis, type Quadrant } from '../api/sectors.ts';
import { sectorColour } from '../components/sectorColour.ts';
import { LearnLink } from '../components/LearnLink.tsx';
import { GroupSelect } from './GroupSelect.tsx';
import styles from './Research.module.css';
import { RotationChart } from './RotationChart.tsx';
import { SectorDot } from './SectorDot.tsx';
import { Survivorship } from './Survivorship.tsx';

const STRENGTHS = [21, 63, 126];
const MOMENTUMS = [10, 21, 42];
const QUADRANT_WORD: Record<Quadrant, string> = {
  leading: 'Leading',
  weakening: 'Weakening',
  lagging: 'Lagging',
  improving: 'Improving',
};
const one = (v: number | null) => (v === null ? '—' : v.toFixed(1));

/**
 * Sector rotation (E3, ADR 0068): each sector's ETF against the market, or a group's members
 * against its benchmark, by relative strength and relative momentum, with its recent trail; and
 * the same numbers as a table.
 */
export function RotationTab({ basis, onEtfs }: { basis: Basis; onEtfs: () => void }) {
  const [group, setGroup] = useState('');
  const [strength, setStrength] = useState(63);
  const [momentum, setMomentum] = useState(21);
  const [active, setActive] = useState<string | null>(null);
  const query = useRotation({ group, strength, momentum, basis });
  // The sector ETFs wear their sectors' colours; one group's members share one, so none.
  const symbols = useSymbols().data;
  const sectorOf = (symbol: string) => symbols?.find((s) => s.symbol === symbol)?.sector;
  const colourOf = group === '' ? (symbol: string) => sectorColour(sectorOf(symbol)) : undefined;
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
        <GroupSelect label="Set" all="The sector ETFs" value={group} onChange={setGroup} />
        {length('Strength over', strength, STRENGTHS, setStrength)}
        {length('Momentum over', momentum, MOMENTUMS, setMomentum)}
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
            <RotationChart
              points={data.points}
              active={active}
              onActive={setActive}
              colourOf={colourOf}
              label={`Rotation against ${against}: ${data.points
                .filter((p) => p.quadrant !== null)
                .map((p) => `${p.display} ${p.quadrant ?? ''}`)
                .join(', ')}`}
            />
            <table className={`${styles.table} ${styles.narrow}`} aria-label="Rotation by symbol">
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
                {data.points.map((p) => (
                  <tr
                    key={p.symbol}
                    className={p.symbol === active ? styles.pointed : undefined}
                    onPointerEnter={() => {
                      setActive(p.symbol);
                    }}
                    onPointerLeave={() => {
                      setActive(null);
                    }}
                  >
                    <th scope="row">
                      {group === '' && <SectorDot sector={sectorOf(p.symbol)} />}
                      {p.display}
                    </th>
                    <td>{one(p.x)}</td>
                    <td>{one(p.y)}</td>
                    <td>{p.quadrant === null ? 'not enough bars' : QUADRANT_WORD[p.quadrant]}</td>
                  </tr>
                ))}
              </tbody>
            </table>
            <p className={styles.note}>
              Against {against}
              {data.basis === 'price' && basis === 'total' && !query.isPlaceholderData
                ? ' (price returns: an index)'
                : ''}
              : relative strength is the price over the benchmark&apos;s, against its own average of{' '}
              {data.strength} sessions; relative momentum is that strength against its own average
              of {data.momentum}. Both are 100 when on their average. A trail is the last{' '}
              {data.trail} positions, {data.step} sessions apart. This is ChartLab&apos;s own
              formula, not the published Relative Rotation Graph&apos;s. Explained in{' '}
              <LearnLink target="sector-rotation">Sector rotation</LearnLink>.
            </p>
          </>
        )}
      </div>
    </>
  );
}
