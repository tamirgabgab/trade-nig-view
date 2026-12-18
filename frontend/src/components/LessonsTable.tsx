import type { LessonComparison } from '../api/journal.ts';
import { Badge } from './Badge.tsx';
import { Button } from './Button.tsx';
import styles from './ForecastPanel.module.css';
import own from './JournalPanel.module.css';
import { format } from './formatNumber.ts';
import { TOO_FEW } from './lessonsView.ts';

export interface LessonRow {
  key: string;
  name: string;
  c: LessonComparison;
  /** A click filters the decisions to this row's (a tag's); none for a strategy. */
  pick?: () => void;
  picked?: boolean;
}

/**
 * The journal's lessons by tag or by paper strategy (LP4, ADR 0153): each row's count, hit rate
 * with its Wilson interval (on a small line under it), mean and total, against the rest; worse or
 * better only when the backend's family test (BH) keeps it. Under the minimum: too few, no number.
 * One line a row: the table scrolls sideways under its pinned first column (UT1).
 */
export function LessonsTable({
  label,
  head,
  rows,
  kind,
}: {
  label: string;
  head: string;
  rows: readonly LessonRow[];
  /** R ('ratio') or a return ('fraction'). */
  kind: 'ratio' | 'fraction';
}) {
  const unit = kind === 'ratio' ? 'R' : 'return';
  const pct = (x: number | null) => format(x, 'fraction');
  return (
    <div className={styles.scroll}>
      <table className={`${styles.table} ${own.lessons}`} aria-label={label}>
        <thead>
          <tr>
            <th scope="col">{head}</th>
            <th scope="col">n</th>
            <th scope="col">{kind === 'ratio' ? 'Target first' : 'Won'}</th>
            <th scope="col">Mean {unit}</th>
            <th scope="col">Total {unit}</th>
            <th scope="col">Without it: n, mean {unit}</th>
            <th scope="col">Family test</th>
          </tr>
        </thead>
        <tbody>
          {rows.map(({ key, name, c, pick, picked }) => (
            <tr key={key}>
              <th scope="row">
                {pick === undefined ? (
                  name
                ) : (
                  <Button variant="ghost" size="sm" aria-pressed={picked} onClick={pick}>
                    {name}
                  </Button>
                )}
              </th>
              {c.tagged === null ? (
                <td colSpan={4}>{TOO_FEW}</td>
              ) : (
                <>
                  <td>{format(c.tagged.count, 'count')}</td>
                  <td>
                    {c.tagged.hit === null ? (
                      '—'
                    ) : (
                      <>
                        {pct(c.tagged.hit)}
                        <span className={own.interval}>
                          {pct(c.tagged.low)} to {pct(c.tagged.high)}
                        </span>
                      </>
                    )}
                  </td>
                  <td>{format(c.tagged.mean, kind)}</td>
                  <td>{format(c.tagged.total, kind)}</td>
                </>
              )}
              <td>
                {c.other === null
                  ? TOO_FEW
                  : `${format(c.other.count, 'count')}, ${format(c.other.mean, kind)}`}
              </td>
              <td>
                {c.flag !== null ? (
                  <Badge tone={c.flag === 'worse' ? 'down' : 'up'}>
                    {c.flag} (q {format(c.q, 'stat')})
                  </Badge>
                ) : c.p === null ? (
                  'not tested'
                ) : (
                  '—'
                )}
              </td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}
