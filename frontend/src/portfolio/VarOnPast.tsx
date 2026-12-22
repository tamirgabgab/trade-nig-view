import type { LedgerVar, VarPast } from '../api/ledger.ts';
import { formatDay } from '../components/calendar.ts';
import { format, formatFraction } from '../components/formatNumber.ts';
import { SegmentedControl } from '../components/SegmentedControl.tsx';
import planner from '../planner/Planner.module.css';
import styles from './Portfolio.module.css';
import { AHEAD, METHOD, verdictText } from './riskView.ts';

type Walked = LedgerVar['today'][number];

const p = (v: number | null) => (v === null ? '—' : format(v, 'stat'));

function Walks({ name, walks }: { name: string; walks: Walked[] }) {
  return (
    <div className={planner.scroll}>
      <table className={planner.table} aria-label={name}>
        <thead>
          <tr>
            <th scope="col">Ahead</th>
            <th scope="col">Method</th>
            <th scope="col">Since</th>
            {['Periods', 'Broken', 'Expected', 'How many (p)', 'Together (p)', 'How deep (p)'].map(
              (h) => (
                <th key={h} scope="col" className={styles.num}>
                  {h}
                </th>
              ),
            )}
            <th scope="col">Verdict</th>
          </tr>
        </thead>
        <tbody>
          {walks.flatMap((w) =>
            w.tested.map((t) => (
              <tr key={`${w.ahead} ${t.method}`}>
                <th scope="row">{AHEAD[w.ahead]}</th>
                <td>{METHOD[t.method]}</td>
                <td>{formatDay(w.start)}</td>
                <td className={styles.num}>{format(t.periods, 'count')}</td>
                <td className={styles.num}>{format(t.broken, 'count')}</td>
                <td className={styles.num}>{format(t.expected, 'count')}</td>
                <td className={styles.num}>{p(t.kupiec)}</td>
                <td className={styles.num}>{p(t.christoffersen)}</td>
                <td className={styles.num}>{p(t.z2_p)}</td>
                <td>{verdictText(t)}</td>
              </tr>
            )),
          )}
        </tbody>
      </table>
    </div>
  );
}

/** The least measured and the most a stand-in moved, of the three lengths. */
function Shares({ walks }: { walks: Walked[] }) {
  const measured = Math.min(...walks.map((w) => w.measured));
  const stood = Math.max(...walks.map((w) => w.stood_in));
  return (
    <>
      Measured: {formatFraction(measured)} of the portfolio on average
      {stood > 0 && <>, of it {formatFraction(stood)} moved by a stand-in&apos;s prices</>}.
    </>
  );
}

/**
 * How the VaR did on the past (RM6, ADR 0236): with today's holdings, since 2000 or in the last
 * 1,000 trading days, and with the portfolio as it was. Each forecast knew only what came before.
 */
export function VarOnPast({
  data,
  testing,
  past,
  onPast,
}: {
  data: LedgerVar | undefined;
  /** `data` is still of the other past. */
  testing: boolean;
  past: VarPast;
  onPast: (past: VarPast) => void;
}) {
  return (
    <section className={styles.section} aria-label="The VaR on the past">
      <h2 className={styles.heading}>Does the VaR hold?</h2>
      <p className={styles.note}>
        Each past day, week and month forecast as above from what was known then, against what came
        next. Broken: the loss passed the VaR. A p below 0.05 fails: how many breaks, whether they
        come together, and how deep they went against the ES. A right VaR fails one test in twenty
        by luck.
      </p>
      {data === undefined ? (
        <p className={styles.note}>Testing the VaR on the past…</p>
      ) : (
        <>
          <div className={styles.bar}>
            <h3 className={styles.heading}>Today&apos;s holdings on the past</h3>
            <SegmentedControl
              label="Test today’s holdings on"
              options={[
                { value: 'long', label: 'Since 2000' },
                { value: 'recent', label: 'Last 1,000 days' },
              ]}
              value={past}
              onChange={onPast}
            />
          </div>
          {testing ? (
            <p className={styles.note}>Testing the VaR on the past…</p>
          ) : data.today.length === 0 ? (
            <p className={styles.note}>Not enough history to test it.</p>
          ) : (
            <>
              <Walks name="Today's holdings on the past" walks={data.today} />
              <p className={styles.note}>
                <Shares walks={data.today} />{' '}
                {past === 'recent' &&
                  'Only periods in which each holding moved by its own prices; it joins at its first.'}
              </p>
            </>
          )}
          <h3 className={styles.heading}>The portfolio as it was</h3>
          {data.was.length === 0 ? (
            <p className={styles.note}>Not enough yet: no period since your first transaction.</p>
          ) : (
            <>
              <Walks name="The portfolio as it was" walks={data.was} />
              <p className={styles.note}>
                What was held at each close, moved by the next period&apos;s prices; the trades
                within a period are not in it, and a fund enters by today&apos;s basket.{' '}
                <Shares walks={data.was} />
              </p>
            </>
          )}
        </>
      )}
    </section>
  );
}
