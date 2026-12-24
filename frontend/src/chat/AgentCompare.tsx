import { CompareChart } from '../components/CompareChart.tsx';
import { format, plural } from '../components/formatNumber.ts';
import { Gain } from '../components/Gain.tsx';
import { formatDay } from '../components/calendar.ts';
import styles from './ChatPanel.module.css';
import type { AgentBody, RecordPart } from './proposals.ts';

const DAY_S = 86_400;
const pct = (x: number | null) => format(x, 'fraction', { signed: true });

/**
 * A variant's evidence beside its agent (XY11, the user's answer 5): out of sample and holdout,
 * each one's return, Sharpe, deepest drawdown and days, from the models' records; one chart of
 * both equities with the holdout's first day; how many variants were proposed for this agent and
 * the variant's Deflated Sharpe among them.
 */
export function AgentCompare({ body }: { body: AgentBody }) {
  const c = body.compared;
  const rows: [string, RecordPart, RecordPart][] = [
    ['Out of sample', c.current.out_of_sample, c.proposed.out_of_sample],
    ['Holdout', c.current.holdout, c.proposed.holdout],
  ];
  const x = c.days.map((d) => d * DAY_S);
  const from = Date.parse(`${c.holdout_from}T00:00:00Z`) / 1000;
  const curve = (label: string, y: number[]) => ({ label, x, y: y.map((v) => v - 1) });
  return (
    <div className={styles.compare}>
      <table className={styles.compareTable} aria-label="Walk-forward and holdout">
        <thead>
          <tr>
            <th scope="col" />
            <th scope="col">Now</th>
            <th scope="col">Variant</th>
          </tr>
        </thead>
        <tbody data-digits>
          {rows.flatMap(([name, a, b]) => [
            <tr key={`${name}-r`}>
              <th scope="row">{`${name}: return`}</th>
              <td>
                <Gain value={a.total_return} text={pct(a.total_return)} />
              </td>
              <td>
                <Gain value={b.total_return} text={pct(b.total_return)} />
              </td>
            </tr>,
            <tr key={`${name}-s`}>
              <th scope="row">Sharpe</th>
              <td>{format(a.sharpe, 'stat')}</td>
              <td>{format(b.sharpe, 'stat')}</td>
            </tr>,
            <tr key={`${name}-d`}>
              <th scope="row">Max drawdown</th>
              <td>{pct(a.max_drawdown)}</td>
              <td>{pct(b.max_drawdown)}</td>
            </tr>,
            <tr key={`${name}-n`}>
              <th scope="row">Days</th>
              <td>{format(a.days, 'count')}</td>
              <td>{format(b.days, 'count')}</td>
            </tr>,
          ])}
        </tbody>
      </table>
      <CompareChart
        a={curve('Now', c.current_curve)}
        b={curve('Variant', c.proposed_curve)}
        height={120}
        marker={{ x: from, label: 'Holdout' }}
      />
      <p className={styles.muted} data-digits>
        {`Variant ${format(c.variants, 'count')} proposed for this agent · Deflated Sharpe ${format(c.dsr, 'stat')} among ${plural(c.variants, 'variant')} · holdout from ${formatDay(c.holdout_from)}`}
        {c.exact ? '' : ' · a record walked with its profile’s defaults (not exact)'}
        {' · from the models’ records'}
      </p>
      {body.live && (
        <p className={styles.muted}>
          The live account is not changed: Apply creates a forward paper agent beside it.
        </p>
      )}
    </div>
  );
}
