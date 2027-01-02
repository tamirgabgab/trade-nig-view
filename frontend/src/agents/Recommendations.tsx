import { ListChecks } from 'lucide-react';
import { useEffect, useState, type KeyboardEvent } from 'react';

import { useAccounts, useStoredBoard } from '../api/accounts.ts';
import { useBoard, type Board } from '../api/agents.ts';
import { isIntraday } from '../api/bars.ts';
import { errorText, type Schemas } from '../api/client.ts';
import { useEvaluation } from '../api/evaluation.ts';
import { fetchStrategy, useProfiles } from '../api/strategies.ts';
import { formatDay } from '../components/calendar.ts';
import { DateField } from '../components/DateField.tsx';
import { formatBarTime } from '../components/formatClock.ts';
import { format, formatFraction } from '../components/formatNumber.ts';
import { CUTS_RISK_NOTE, cutsRisk, noEdgeText } from '../components/modelRole.ts';
import { NumberField } from '../components/NumberField.tsx';
import { ProfilePicker } from '../components/ProfilePicker.tsx';
import { symbolName } from '../components/symbolName.ts';
import { useDisplayTimeZone } from '../components/useDisplayTimeZone.ts';
import research from '../research/Research.module.css';
import { useProfileStore } from '../store/profileStore.ts';
import { useStrategyStore } from '../store/strategyStore.ts';
import { useUiStore } from '../store/uiStore.ts';
import styles from './Agents.module.css';
import { BoardCalibrationLine } from './BoardCalibrationLine.tsx';
import { BoardPortfolio } from './BoardPortfolio.tsx';
import { FilterCard } from './FilterCard.tsx';
import { actionTone, actionWord, barDay, listLine, signedPercent } from './ticketText.ts';
import { TicketView } from './TicketView.tsx';
import { EmptyState } from '../components/EmptyState.tsx';
import { Button } from '../components/Button.tsx';
import { Badge } from '../components/Badge.tsx';
import { EventTime } from '../components/EventTime.tsx';
import { useSettingsStore } from '../store/settingsStore.ts';
import { showOnChart } from '../components/showOnChart.ts';

/** The Strategy tab, where a profile's leaderboard runs and saves its models. */
function openLeaderboard() {
  useUiStore.getState().openSidebar('strategy');
  useUiStore.getState().setView('chart');
}

/** What the model had to do, and the period it did not do it in (`app.api.recommendations`). */
function ruleText(
  { fails_out_of_sample: oos, fails_holdout: holdout, risk_fall_pct: fall }: Schemas['NoEdge'],
  role: string | null,
): string {
  const rule =
    role === null
      ? 'more than half its symbols beat holding them'
      : `on one account of its symbols, ${
          fall === null
            ? 'a higher return a year than holding them'
            : `a better Sharpe than holding them and a deepest fall of at most ${format(fall, 'percent')} of holding’s`
        }`;
  const failed = oos && holdout ? 'in both' : oos ? 'out of sample' : 'on the holdout';
  return `Rule: ${rule}, both out of sample and on the holdout.${oos || holdout ? ` It failed ${failed}.` : ''}`;
}

/** What a board with no ticket says: no model, no edge, or nothing to do. */
function Empty({ board, label }: { board: Board; label: string }) {
  if (board.model === null) {
    return (
      <EmptyState
        icon={<ListChecks size={24} />}
        action={{ label: 'Open the leaderboard', onClick: openLeaderboard }}
      >
        No saved model for the {label} profile. Run its leaderboard in the Strategy tab and save the
        top row: its recommendations then show here.
      </EmptyState>
    );
  }
  const e = board.evidence;
  if (board.edge === false) {
    const accounts = [
      ['out of sample', e?.account],
      ['on the holdout', e?.holdout_account],
    ] as const;
    return (
      <section className={styles.noEdge} aria-labelledby="no-edge">
        <h2 id="no-edge">No edge found: hold the index</h2>
        <p>
          {board.model} {noEdgeText(board.model)}, so it gives no recommendation. Buying and holding
          an index fund is the plan this evidence supports.
        </p>
        {board.no_edge && e && <p>{ruleText(board.no_edge, e.role ?? null)}</p>}
        {e && (
          <p className={styles.muted}>
            {e.family}: beat buy-and-hold on {e.beat} of {e.scored} symbols out of sample and{' '}
            {e.holdout_beat} of {e.holdout_symbols} on the holdout; median Deflated Sharpe{' '}
            {format(e.median_dsr, 'ratio')}.
            {accounts.map(
              ([where, a]) =>
                a &&
                ` On one account ${where}: ${formatFraction(a.strategy.cagr)} a year against holding’s ${formatFraction(a.buy_and_hold.cagr)}, deepest fall ${formatFraction(a.strategy.max_drawdown)} against ${formatFraction(a.buy_and_hold.max_drawdown)}.`,
            )}
          </p>
        )}
        <Button size="sm" onClick={openLeaderboard}>
          Open the leaderboard
        </Button>
      </section>
    );
  }
  return (
    <p className={research.note}>
      Nothing to do on the model’s symbols: none is held and none has an order.
    </p>
  );
}

/**
 * The Recommendations tab (AG1b, ADR 0089; mock 1A): a profile's board of at most N order tickets
 * (Settings › Agents) from its saved model, a list on the left and the chosen ticket on the right. It opens
 * on the board the scheduled run made (AG2): on the profile's account's model and dollars. Below,
 * the capital over its tickets, equally or by risk parity (AG4).
 */
export function Recommendations() {
  const zone = useDisplayTimeZone();
  const profiles = useProfiles().data ?? [];
  const profile = useProfileStore((s) => s.profile);
  const [model, setModel] = useState<string | null>(null);
  const agents = useSettingsStore((s) => s.agents);
  const [typed, setCapital] = useState<number | null>(null);
  const capital = typed ?? agents.board_capital;
  const [asOf, setAsOf] = useState('');
  const [picked, setPicked] = useState(0);
  const [error, setError] = useState<string | null>(null);
  // Opened from a saved model (UX6): the board read on it; the way here is then used up.
  const go = useUiStore((s) => s.agentsGo);
  if (go?.tab === 'recommendations' && go.model !== model) {
    setModel(go.model);
    setPicked(0);
  }
  useEffect(() => {
    if (go?.tab === 'recommendations') useUiStore.setState({ agentsGo: null });
  }, [go]);
  // The scheduled board (AG2), as the service made it at the last closed bar, until a field is
  // changed or Refresh is clicked: then the board is read on request.
  const [asked, setAsked] = useState(false);
  const storedQuery = useStoredBoard(profile);
  const stored = asked || model !== null || asOf !== '' ? null : (storedQuery.data ?? null);
  const query = useBoard(
    { profile, model, capital, asOf: asOf === '' ? null : asOf },
    storedQuery.isFetched && stored === null,
  );
  // The last board shown while the next loads, unless it is another profile's.
  const board = stored?.board ?? (query.data?.profile === profile ? query.data : undefined);
  const label = profiles.find((p) => p.id === profile)?.label ?? profile;
  const tickets = board?.tickets ?? [];
  const index = Math.min(picked, Math.max(tickets.length - 1, 0));
  const ticket = tickets[index];
  const intraday = board !== undefined && isIntraday(board.interval);
  const when = (time: string | number) => formatBarTime(barDay(time, intraday), zone);
  // The profile's live account on this model: its closed trades are the ticket's forward record.
  const live = useAccounts().data?.find(
    (a) => a.profile === profile && a.status !== 'retired' && a.models.includes(board?.model ?? ''),
  );
  const liveEvaluation = useEvaluation(live?.id ?? '', null, live?.cursor != null).data;

  const chart = (symbol: string) => {
    showOnChart(symbol, board ? { interval: board.interval } : {});
  };
  const openModel = () => {
    const name = board?.model;
    if (!name) return;
    fetchStrategy(name).then(
      ({ revision, strategy }) => {
        const s = useStrategyStore.getState();
        s.setProfile(profile);
        s.choose({ source: 'saved', name, revision, strategy });
        useUiStore.getState().openSidebar('strategy');
        useUiStore.getState().setView('chart');
      },
      (e: unknown) => {
        setError(errorText(e));
      },
    );
  };
  // Up and down move along the list (its buttons are one Tab stop: the chosen one).
  const onKey = (e: KeyboardEvent<HTMLUListElement>) => {
    const step = e.key === 'ArrowDown' ? 1 : e.key === 'ArrowUp' ? -1 : 0;
    if (step === 0 || tickets.length === 0) return;
    e.preventDefault();
    const next = (index + step + tickets.length) % tickets.length;
    setPicked(next);
    e.currentTarget.querySelectorAll('button')[next]?.focus();
  };

  return (
    <div className={research.panel}>
      <div className={research.bar}>
        <ProfilePicker
          label="Profile"
          value={profile}
          onChange={(id) => {
            useProfileStore.getState().setProfile(id);
            setModel(null);
            setAsked(false);
            setPicked(0);
          }}
        />
        <label className={research.field}>
          Model
          <select
            value={board?.model ?? ''}
            disabled={!board || board.models.length === 0}
            onChange={(e) => {
              setModel(e.target.value);
              setPicked(0);
            }}
          >
            {board?.models.length === 0 && <option value="">None saved</option>}
            {board?.models.map((m) => (
              <option key={m.name} value={m.name}>
                {m.name}
              </option>
            ))}
          </select>
        </label>
        <NumberField
          inline
          label="Capital"
          kind="money"
          unit="$"
          value={stored?.board.capital ?? capital}
          above={0}
          max={1e12}
          step={1000}
          onCommit={(value) => {
            setCapital(value);
            setAsked(true);
          }}
        />
        <label className={research.field}>
          As of
          <DateField label="As of" value={asOf} onChange={setAsOf} optional />
        </label>
        {asOf !== '' && (
          <Button
            size="sm"
            onClick={() => {
              setAsOf('');
            }}
          >
            Last closed bar
          </Button>
        )}
        <Button
          size="sm"
          disabled={query.isFetching}
          onClick={() => {
            if (stored === null) void query.refetch();
            setAsked(true);
          }}
        >
          Refresh
        </Button>
      </div>
      <div className={research.page}>
        {query.isError && (
          <p className={research.error} role="alert">
            {errorText(query.error)}
          </p>
        )}
        {error !== null && (
          <p className={research.error} role="alert">
            {error}
          </p>
        )}
        {board === undefined && !query.isError && (
          <p className={research.note} role="status">
            Reading the {label} recommendations…
          </p>
        )}
        {board !== undefined && (
          <>
            <p className={styles.muted}>
              {label} profile, {board.interval} bars ·{' '}
              {stored !== null ? (
                <>
                  made by the scheduled run at{' '}
                  <EventTime time={Date.parse(stored.made_at) / 1000} />
                </>
              ) : asOf === '' ? (
                'the last closed bar'
              ) : (
                `as of ${formatDay(asOf)}`
              )}{' '}
              ·{' '}
              {board.more > 0 &&
                `${format(board.more, 'count')} more beyond the ${format(board.count, 'count')} · `}
              {board.quiet} with nothing to do
              {Object.keys(board.skipped).length > 0 &&
                ` · not read: ${Object.entries(board.skipped)
                  .map(([s, why]) => `${symbolName(s)} (${why})`)
                  .join(', ')}`}
            </p>
            {cutsRisk(board.model) && <p className={styles.muted}>{CUTS_RISK_NOTE}</p>}
            {ticket === undefined ? (
              <Empty board={board} label={label} />
            ) : (
              <div className={styles.split}>
                <ul className={styles.tickets} aria-label="Recommendations" onKeyDown={onKey}>
                  {tickets.map((t, i) => (
                    <li key={t.symbol}>
                      <button
                        type="button"
                        className={styles.item}
                        data-symbol-menu={t.symbol}
                        aria-current={i === index ? 'true' : undefined}
                        tabIndex={i === index ? 0 : -1}
                        onClick={() => {
                          setPicked(i);
                        }}
                      >
                        <span className={styles.itemHead}>
                          <strong>{symbolName(t.symbol)}</strong>
                          <Badge tone={actionTone(t.action)}>{actionWord(t)}</Badge>
                          <span
                            className={styles.ev}
                            title={
                              t.action === 'close' ? 'Fee to get out' : 'Expected value after costs'
                            }
                          >
                            {t.action === 'close' ? 'Fee' : 'EV'} {signedPercent(t.expected_value)}
                          </span>
                        </span>
                        <span className={styles.muted}>{listLine(t, when)}</span>
                      </button>
                    </li>
                  ))}
                </ul>
                <TicketView
                  ticket={ticket}
                  board={board}
                  zone={zone}
                  forward={
                    live === undefined
                      ? null
                      : {
                          account: live.name,
                          symbol:
                            liveEvaluation?.by_symbol.find(
                              (s) => s.symbol === ticket.symbol && s.strategy === board.model,
                            ) ?? null,
                        }
                  }
                  onChart={() => {
                    chart(ticket.symbol);
                  }}
                  onModel={openModel}
                />
              </div>
            )}
            <BoardPortfolio board={board} />
            <BoardCalibrationLine profile={profile} model={board.model ?? null} />
            {agents.show_filter && (
              <FilterCard
                profile={profile}
                model={board.model ?? null}
                zone={zone}
                waiting={tickets.some((t) => t.filter?.status === 'computing')}
              />
            )}
          </>
        )}
        <p className={styles.disclaimer}>
          A model’s output, not financial advice. Acting on it outside ChartLab is your own
          decision.
        </p>
      </div>
    </div>
  );
}
