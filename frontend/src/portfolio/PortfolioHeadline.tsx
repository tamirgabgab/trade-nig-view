import { useLedgerOverview, type LedgerOverview } from '../api/ledger.ts';
import { formatDay } from '../components/calendar.ts';
import { format } from '../components/formatNumber.ts';
import { Gain } from '../components/Gain.tsx';
import { Kpi } from '../components/Kpi.tsx';
import strip from '../components/KpiStrip.module.css';
import { Failed } from './Failed.tsx';
import { dayPercent, gainMoney, money } from './ledgerView.ts';
import styles from './Portfolio.module.css';

type Headline = LedgerOverview['total'];
const percent = (v: number | null) => format(v, 'percent', { signed: true });

/** The closes the numbers are of: a day, or the first and the last when markets differ. */
function closesText({ closes_from: from, closes_to: to }: Headline): string {
  if (from === null || to === null) return 'No closes yet.';
  return `Prices of ${from === to ? '' : `${formatDay(from)} to `}${formatDay(to)}.`;
}

const lines = (...of: (string | false)[]) => of.filter((l) => l !== false).join('\n');

/**
 * The portfolio's face (QW4, ADR 0253), above its tabs: the value, the last session's change, the
 * gain since the start (Performance's own) and the gain on what is held, in shekels and in percent,
 * of the account chosen (`account`) or of every real one together (null).
 */
export function PortfolioHeadline({ account, name }: { account: number | null; name: string }) {
  const { data, error, isFetching } = useLedgerOverview();
  const of = account === null ? data?.total : data?.accounts[String(account)];
  return (
    <section className={styles.headline} aria-label="Portfolio value" aria-busy={of === undefined}>
      {of !== undefined ? (
        <>
          <dl className={strip.strip}>
            <Kpi
              label="Value"
              lead
              value={money(of.value, 'ILS')}
              sub={name}
              title="At the last closes, cash and funds included. The employer’s shares are in Net worth."
            />
            <Kpi
              label="Day’s change"
              value={gainMoney(of.day.amount, 'ILS')}
              tone={of.day.amount}
              sub={
                <>
                  <Gain value={of.day.amount} text={percent(dayPercent(of.day))} />
                  {of.closes_to !== null && ` · ${formatDay(of.closes_to)}`}
                </>
              }
              title={lines(
                'The last session of each holding against the close before it; what was bought or sold in it counts from its own price.',
                `From the prices: ${gainMoney(of.day.prices, 'ILS')}`,
                `From the dollar: ${gainMoney(of.day.dollar, 'ILS')}`,
                of.still.length > 0 &&
                  `Not in it (no two closes, or a fund with no basket): ${of.still.join(', ')}`,
              )}
            />
            <Kpi
              label="Gain since the start"
              value={gainMoney(of.start === null ? null : of.profit, 'ILS')}
              tone={of.profit}
              sub={
                <>
                  <Gain value={of.twr_pct} text={percent(of.twr_pct)} /> time-weighted
                </>
              }
              title={lines(
                of.start !== null && `Since ${formatDay(of.start)}.`,
                'Past sales, dividends, fees and the funds in it: Performance’s “Since start”.',
              )}
            />
            <Kpi
              label="Gain on what is held"
              value={gainMoney(of.gain, 'ILS')}
              tone={of.gain}
              sub={
                <>
                  <Gain value={of.gain} text={percent(of.gain_pct)} /> of its cost
                </>
              }
              title={lines(
                'The holdings’ value less their cost in shekels, before tax.',
                of.no_gain.length > 0 &&
                  `Not in it (no price, or no cost in shekels): ${of.no_gain.join(', ')}`,
              )}
            />
          </dl>
          <p className={styles.note}>{closesText(of)}</p>
        </>
      ) : (
        error === null && (
          <p className={styles.note} role="status">
            {data === undefined || isFetching // an account just added is not in it yet
              ? 'Reading the portfolio’s value…'
              : `No Bank of Israel dollar rate: the value of ${name} in shekels needs it.`}
          </p>
        )
      )}
      <Failed error={error} />
    </section>
  );
}
