import { useLedgerTheses } from '../api/ledger.ts';
import type { SymbolPageQuery } from '../api/symbolPage.ts';
import { Badge } from '../components/Badge.tsx';
import { formatDay } from '../components/calendar.ts';
import { Card } from '../components/Card.tsx';
import { amountsIn } from '../components/formatNumber.ts';
import { localToday } from '../components/lessonsView.ts';
import { Skeleton } from '../components/Skeleton.tsx';
import day from '../day/Day.module.css';
import { Failed } from '../portfolio/Failed.tsx';
import { ThesisActions } from '../portfolio/ThesisActions.tsx';
import { useSettingsStore } from '../store/settingsStore.ts';
import today from '../today/Today.module.css';
import styles from './Symbol.module.css';

/** Why it was bought and what would make the user sell (RM9), by whichever name the ledger has it;
 *  a new one is written under the ledger's own name, so the Portfolio finds it. */
export function SymbolThesis({ symbol, page }: { symbol: string; page: SymbolPageQuery }) {
  const theses = useLedgerTheses(useSettingsStore((s) => s.portfolio.thesis_months));
  const { data } = theses;
  const names = page.data?.names;
  const error = theses.error ?? page.error;
  const found = data?.symbols.filter((t) => names?.includes(t.symbol)) ?? [];
  const none = { symbol: names?.[0] ?? symbol, held: false, bought: null, versions: [] };
  const rows = found.length > 0 ? found : [none];
  const ready = data !== undefined && names !== undefined;
  // One of each spelling, when the ledger has two: then each has its own buttons.
  const actions = (row: (typeof rows)[number]) =>
    data !== undefined && <ThesisActions row={row} nextReview={data.next_review} />;
  return (
    <Card
      title="Thesis"
      actions={ready && rows[0] !== undefined && rows.length === 1 && actions(rows[0])}
    >
      <Failed error={error} what="The thesis could not be read" />
      {!ready
        ? error === null && <Skeleton label="Reading the thesis…" />
        : rows.map((row) => {
            const now = row.versions[0];
            return (
              <div key={row.symbol}>
                {rows.length > 1 && <h3 className={day.sub}>{row.symbol}</h3>}
                {now === undefined ? (
                  <p className={day.note}>None written.</p>
                ) : (
                  <>
                    <p className={styles.text} dir="auto">
                      {amountsIn(now.why)}
                    </p>
                    <p className={styles.text}>
                      <span className={today.muted}>What would make me sell: </span>
                      <bdi>{now.sell_when === '' ? '—' : amountsIn(now.sell_when)}</bdi>
                    </p>
                    <p className={day.note}>
                      Written {formatDay(now.written)} · Look again {formatDay(now.review)}{' '}
                      {row.held && now.review <= localToday() && <Badge tone="warning">Due</Badge>}
                    </p>
                  </>
                )}
                {rows.length > 1 && actions(row)}
              </div>
            );
          })}
    </Card>
  );
}
