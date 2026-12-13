import { errorText } from '../api/client.ts';
import { useLoadResearchUniverse, useResearchUniverse } from '../api/researchUniverse.ts';
import { Button } from '../components/Button.tsx';
import { datesIn } from '../components/calendar.ts';
import { format } from '../components/formatNumber.ts';
import { LearnLink } from '../components/LearnLink.tsx';
import { VirtualTable } from '../components/VirtualTable.tsx';
import styles from './Research.module.css';

const count = (n: number) => format(n, 'count');

/**
 * The research universe (QB4, ADR 0148): every member of the S&P 500 since Settings › Quant's
 * first year and the US ETFs, daily bars only, for the research runs (QB5 to QB8); the chart and
 * the watchlists keep the trading universe. Nothing loads before Load; then the backfill queue
 * keeps the bars current. The members missing (no provider has their bars, or they are another
 * company's) are listed with the reason: their share is the survivorship limit of every
 * universe-wide result.
 */
export function UniverseTab() {
  const universe = useResearchUniverse();
  const load = useLoadResearchUniverse();
  const u = universe.data;
  return (
    <div className={styles.page}>
      {universe.isError && (
        <p className={styles.error} role="alert">
          {errorText(universe.error)}
        </p>
      )}
      {u !== undefined && (
        <>
          <p className={styles.note}>
            {datesIn(
              `Every member of the S&P 500 since ${u.since}, today's and past ones, and the US ETFs: daily bars only, for the research runs. The chart, the watchlists and the scans keep their own symbols.`,
            )}
          </p>
          {u.loading ? (
            <p className={styles.note} role="status">
              {u.queued > 0
                ? `Loading in the background: ${count(u.loaded)} of ${count(u.members)} loaded, ${count(u.queued)} still queued.`
                : `Loaded: ${count(u.loaded)} of ${count(u.members)} members; the backfill reads their bars again once per app run.`}
            </p>
          ) : (
            <div className={styles.bar}>
              <Button
                variant="primary"
                onClick={() => {
                  load.mutate();
                }}
                disabled={load.isPending}
              >
                Load
              </Button>
              <span className={styles.note}>
                {`Nothing loads before Load: ${count(u.members)} members, a download each, behind the chart's.`}
              </span>
            </div>
          )}
          {load.isError && (
            <p className={styles.error} role="alert">
              {errorText(load.error)}
            </p>
          )}
          <dl className={styles.facts} aria-label="The research universe">
            <dt>Members</dt>
            <dd>{`${count(u.members)}: ${count(u.current)} today, ${count(u.past)} past`}</dd>
            <dt>Loaded</dt>
            <dd>
              {count(u.loaded)}
              {u.from_alpaca > 0 && ` (${count(u.from_alpaca)} from Alpaca)`}
            </dd>
            <dt>Missing</dt>
            <dd>{count(u.missing)}</dd>
            {u.failing > 0 && (
              <>
                <dt>Failing</dt>
                <dd>{`${count(u.failing)}: tried again later, an hour apart at most`}</dd>
              </>
            )}
            <dt>ETFs</dt>
            <dd>{`${count(u.etfs_loaded)} of ${count(u.etfs)} loaded`}</dd>
            <dt>Membership</dt>
            <dd>{datesIn(`as of ${u.as_of}`)}</dd>
          </dl>
          <p className={styles.warning} role="note">
            <strong>Survivorship:</strong> a past member without bars is left out of every result
            over the universe
            {u.past_missing_share === null
              ? ', and how many are missing is known once the load ends.'
              : `: ${format(u.past_missing_share, 'fraction')} of the ${count(u.past)} past members are missing.`}{' '}
            The membership comes from Wikipedia&apos;s list of changes (through fja05680/sp500); to
            refresh it, and the renamed tickers from Alpaca, run{' '}
            <code>scripts\research-universe.ps1</code> on your computer.{' '}
            <LearnLink target="research-universe">How it is built</LearnLink>
          </p>
          <div className={styles.matrixFrame} tabIndex={0} role="region" aria-label="By sector">
            <table className={styles.table}>
              <caption>Today&apos;s members by sector</caption>
              <thead>
                <tr>
                  <th scope="col">Sector</th>
                  <th scope="col">Members</th>
                  <th scope="col">Loaded</th>
                </tr>
              </thead>
              <tbody>
                {u.sectors.map((s) => (
                  <tr key={s.sector}>
                    <th scope="row">{s.sector}</th>
                    <td>{count(s.members)}</td>
                    <td>{count(s.loaded)}</td>
                  </tr>
                ))}
                <tr>
                  <th scope="row">Past members, or no sector</th>
                  <td>{count(u.unknown_sector)}</td>
                  <td>—</td>
                </tr>
              </tbody>
            </table>
          </div>
          {u.missing_members.length > 0 && (
            // Up to hundreds of past members: drawn in view only (performance rule 6).
            <VirtualTable
              label="Missing members"
              className={`${styles.matrixFrame ?? ''} ${styles.virtual ?? ''}`}
              tableClassName={styles.table}
              count={u.missing_members.length}
              head={
                <tr>
                  <th scope="col">Symbol</th>
                  <th scope="col">Name</th>
                  <th scope="col">In the index</th>
                  <th scope="col">Why</th>
                </tr>
              }
              row={(i) => {
                const m = u.missing_members[i];
                return m === undefined ? null : (
                  <tr key={m.symbol}>
                    <th scope="row">{m.symbol}</th>
                    <td>{m.name}</td>
                    <td>{m.current ? 'Today' : 'In the past'}</td>
                    <td>{m.reason}</td>
                  </tr>
                );
              }}
            />
          )}
        </>
      )}
    </div>
  );
}
