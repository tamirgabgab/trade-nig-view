import type { LedgerStress, LossOver } from '../api/ledger.ts';
import { formatDay } from '../components/calendar.ts';
import { format, formatFraction, plural } from '../components/formatNumber.ts';
import { Gain } from '../components/Gain.tsx';
import { NumberInput } from '../components/NumberInput.tsx';
import { SegmentedControl } from '../components/SegmentedControl.tsx';
import planner from '../planner/Planner.module.css';
import { gainMoney, money } from './ledgerView.ts';
import styles from './Portfolio.module.css';
import { apart, lossOf, lossText, type Loss } from './riskView.ts';

type Reverse = NonNullable<LedgerStress['reverse']>;

const OVER = [
  { value: 'month', label: 'A month' },
  { value: 'quarter', label: 'Three months' },
  { value: 'year', label: 'A year' },
] as const;
const PERIODS = { month: 'months', quarter: 'three months', year: 'years' } as const;

function HowLikely({ r, over }: { r: Reverse; over: LossOver }) {
  const h = r.happened;
  const far = h === null ? null : apart(r.chance, h.share);
  return (
    <>
      <p className={styles.note}>
        How likely: {formatFraction(r.chance)} by the formula ({format(r.deviations, 'number')}{' '}
        deviations from the average).{' '}
        {h !== null && (
          <>
            Since {formatDay(h.since)} today&apos;s holdings lost as much or more over{' '}
            {formatFraction(h.share)} of the {PERIODS[over]}, {plural(h.times, 'separate time')};
            the worst was {formatFraction(h.worst)}, to {formatDay(h.worst_end)}.
          </>
        )}
      </p>
      {far !== null && <p className={styles.warning}>{far}</p>}
    </>
  );
}

function Scenarios({ r }: { r: Reverse }) {
  const rows: [string, number | null, number | null][] = [
    ['The likeliest', r.likeliest.spy, r.likeliest.dollar],
    ['SPY alone', r.spy_alone, 0],
    ['The dollar alone', r.dollar_alone === null ? null : 0, r.dollar_alone],
  ];
  return (
    <table className={planner.table} aria-label="What would lose it">
      <thead>
        <tr>
          <th scope="col">Scenario</th>
          {['SPY', 'Dollar', 'Portfolio', 'Portfolio (₪)'].map((h) => (
            <th key={h} scope="col" className={styles.num}>
              {h}
            </th>
          ))}
        </tr>
      </thead>
      <tbody>
        {rows.map(([name, spy, dollar]) => (
          <tr key={name}>
            <th scope="row">{name}</th>
            {spy === null || dollar === null ? (
              <td colSpan={4}>No move from −99% to +100% does it</td>
            ) : spy === 0 && dollar === 0 ? (
              <td colSpan={4}>No move is needed: at their own past average they lose it already</td>
            ) : (
              <>
                <td className={styles.num}>
                  <Gain value={spy} text={formatFraction(spy)} />
                </td>
                <td className={styles.num}>
                  <Gain value={dollar} text={formatFraction(dollar)} />
                </td>
                <td className={styles.num}>
                  <Gain value={-r.loss} text={formatFraction(-r.loss)} />
                </td>
                <td className={styles.num}>
                  <Gain value={-r.loss * r.covered} text={gainMoney(-r.loss * r.covered, 'ILS')} />
                </td>
              </>
            )}
          </tr>
        ))}
      </tbody>
    </table>
  );
}

/** The likeliest way to lose a typed amount, SPY's and the dollar's moves that would do it alone,
 * and how often it happened (RM6, ADR 0236). */
export function ReverseStress({
  data,
  loss,
  onLoss,
}: {
  data: LedgerStress;
  loss: Loss;
  onLoss: (loss: Loss) => void;
}) {
  const typed = lossOf(loss);
  const r = typed === null ? null : data.reverse;
  return (
    <section className={styles.section} aria-label="Losing an amount">
      <h2 className={styles.heading}>What would lose this much?</h2>
      <p className={styles.note}>
        The other way round: of all the ways your holdings could lose this, the likeliest, from how
        they moved together in the overlapping months of the last 20 years.
      </p>
      <div className={styles.bar}>
        <label className={styles.field}>
          Lose
          <NumberInput
            unit={loss.unit === 'percent' ? '%' : '₪'}
            step="any"
            value={loss.text}
            problem={
              typed === null
                ? loss.unit === 'percent'
                  ? 'More than 0, up to 100'
                  : 'More than 0'
                : null
            }
            onChange={(e) => {
              onLoss({ ...loss, text: e.target.value });
            }}
          />
        </label>
        <SegmentedControl
          label="Loss in"
          options={[
            { value: 'percent', label: '%' },
            { value: 'ils', label: '₪' },
          ]}
          value={loss.unit}
          onChange={(unit) => {
            onLoss({
              ...loss,
              unit,
              text: r === null || typed === null ? '' : lossText(typed, r.covered, unit),
            });
          }}
        />
        <SegmentedControl
          label="Over"
          options={OVER}
          value={loss.over}
          onChange={(over) => {
            onLoss({ ...loss, over });
          }}
        />
        {r !== null && (
          <span className={styles.note}>
            {loss.unit === 'percent' ? money(r.loss * r.covered, 'ILS') : formatFraction(r.loss)}
          </span>
        )}
      </div>
      {typed !== null && data.reverse_note !== null && (
        <p className={styles.note}>Not computed: {data.reverse_note}.</p>
      )}
      {r !== null && (
        <>
          <HowLikely r={r} over={loss.over} />
          <Scenarios r={r} />
          <p className={styles.note}>
            Alone: the other one stays where it is. In the likeliest, the holdings also fall for
            reasons of their own, so its SPY and dollar typed into the shock above lose less.
            {r.covered < data.total &&
              ` Of the ${money(r.covered, 'ILS')} measured, not of the ${money(data.total, 'ILS')} held.`}
          </p>
          <table className={planner.table} aria-label="Each holding in the likeliest">
            <thead>
              <tr>
                <th scope="col">Holding</th>
                <th scope="col" className={styles.num}>
                  Value today
                </th>
                <th scope="col" className={styles.num}>
                  Change
                </th>
                <th scope="col" className={styles.num}>
                  Change (₪)
                </th>
              </tr>
            </thead>
            <tbody>
              {r.lines.map((x) => (
                <tr key={x.name}>
                  <th scope="row">{x.name}</th>
                  <td className={styles.num}>{money(x.value, 'ILS')}</td>
                  <td className={styles.num}>
                    <Gain value={x.change} text={formatFraction(x.change)} />
                  </td>
                  <td className={styles.num}>
                    <Gain value={x.value * x.change} text={gainMoney(x.value * x.change, 'ILS')} />
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </>
      )}
    </section>
  );
}
