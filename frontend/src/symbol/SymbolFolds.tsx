import { useQueryClient } from '@tanstack/react-query';

import { usePaperFills } from '../api/accounts.ts';
import { useSavedRuns } from '../api/savedRuns.ts';
import { formatDay } from '../components/calendar.ts';
import { FillTime } from '../components/FillTime.tsx';
import { formatPrice } from '../components/formatNumber.ts';
import { Gain } from '../components/Gain.tsx';
import { openSavedRun } from '../components/openSavedRun.ts';
import { runTitle } from '../components/runDiff.ts';
import { Folded } from '../day/Folded.tsx';
import { Failed } from '../portfolio/Failed.tsx';
import { signedPercent } from '../research/format.ts';
import type { SymbolInfo } from '../api/market.ts';
import { useUiStore } from '../store/uiStore.ts';
import { Row } from '../today/Row.tsx';
import today from '../today/Today.module.css';
import { FirstRows } from './FirstRows.tsx';

/** The two parts that are not the user's money, closed at first: the paper accounts' trades of the
 *  symbol, and the saved backtests on it. */
export function SymbolFolds({ info }: { info: SymbolInfo }) {
  const { symbol } = info;
  const client = useQueryClient();
  const paper = usePaperFills(symbol, true);
  const fills = [...(paper.data ?? [])].sort((a, b) => b.time - a.time);
  const saved = useSavedRuns();
  const runs = saved.data?.filter((r) => r.summary.symbol === symbol) ?? [];
  return (
    <>
      <Failed error={paper.error} what="The paper accounts could not be read" />
      {paper.data !== undefined && (
        <Folded
          title="Paper accounts’ trades"
          count={fills.length}
          empty="No paper account traded it."
        >
          <FirstRows
            what="paper trades"
            rows={fills.map((f) => (
              <Row
                key={`${f.account}-${String(f.seq)}`}
                title={`Open ${f.name} at this fill`}
                go={() => {
                  useUiStore.getState().openRow({ place: 'account', id: f.account, row: f.seq });
                }}
              >
                <FillTime time={f.time} interval={f.interval} />
                <span className={today.main}>
                  {f.name}: {f.action === 'entry' ? 'Entry' : 'Exit'}
                </span>
                <span>{formatPrice(f.price, info.decimals)}</span>
              </Row>
            ))}
          />
        </Folded>
      )}
      <Failed error={saved.error} what="The saved backtests could not be read" />
      {saved.data !== undefined && (
        <Folded title="Saved backtests" count={runs.length} empty="No saved backtest on it.">
          <FirstRows
            what="saved backtests"
            rows={runs.map((r) => (
              <Row
                key={r.id}
                title="Open its results under the chart"
                go={() => {
                  openSavedRun(client, r);
                }}
              >
                <span>{formatDay(r.ran_at.slice(0, 10))}</span>
                <span className={today.main}>{runTitle(r)}</span>
                <Gain value={r.summary.total_return} text={signedPercent(r.summary.total_return)} />
              </Row>
            ))}
          />
        </Folded>
      )}
    </>
  );
}
