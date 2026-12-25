import { useLifecycle, type Bot, type Fall } from '../api/accounts.ts';
import { errorText } from '../api/client.ts';
import { PROFILE_IDS, useProfiles } from '../api/strategies.ts';
import { formatDay } from '../components/calendar.ts';
import { FALL_STAGES } from '../components/fallText.ts';
import { format } from '../components/formatNumber.ts';
import { ROLES } from '../components/modelRole.ts';
import { showBoard } from '../components/showBoard.ts';
import research from '../research/Research.module.css';
import { useProfileStore } from '../store/profileStore.ts';
import { useUiStore } from '../store/uiStore.ts';
import styles from './Agents.module.css';

const STAGES: readonly [Bot['stage'], string, string][] = [
  ['idea', 'Ideas', 'proposed, not run on a board yet'],
  ['tested', 'Tested', 'did what its board asks out of sample, no account yet'],
  ['paper', 'Paper accounts', 'trading on paper'],
  ['retired', 'Retired', 'kept for its record'],
];
const SIDES: Record<string, string> = {
  long: 'Long only',
  short: 'Short only',
  both: 'Long and short',
};
const day = (moment: string | null | undefined) => (moment ? formatDay(moment.slice(0, 10)) : '—');

/** To where a bot's next step is done. */
function open(bot: Bot) {
  const ui = useUiStore.getState();
  if (bot.kind === 'account') ui.openRow({ place: 'account', id: bot.id, row: null });
  else if (bot.kind === 'proposal') ui.openPage('research', 'agent');
  else if (bot.kind === 'rule' && bot.board !== null) showBoard(bot.board);
  else {
    const profile = PROFILE_IDS.find((p) => p === bot.board);
    if (profile !== undefined) useProfileStore.getState().setProfile(profile);
    ui.openAgents({ tab: 'accounts', model: bot.id });
  }
}

/**
 * The Stages tab (BT4, ADR 0266): every bot by its stage, with what it lacks to move on, and the
 * failure log: a line for every rule that fell, where, why and in how many runs. Each is read from
 * the boards, the saved models, the research agent and the accounts: nothing is set here.
 */
export function Stages() {
  const lifecycle = useLifecycle();
  const labels = useProfiles().data ?? [];
  const from = (board: string | null) =>
    board === null || board === 'research'
      ? 'Research agent'
      : (labels.find((p) => p.id === board)?.label ??
        `${board.charAt(0).toUpperCase()}${board.slice(1)}`);
  if (lifecycle.isError)
    return (
      <p className={research.error} role="alert">
        {errorText(lifecycle.error)}
      </p>
    );
  if (lifecycle.data === undefined)
    return (
      <p className={research.note} role="status">
        Reading the bots…
      </p>
    );
  const { bots, failures } = lifecycle.data;
  return (
    <div className={research.page}>
      <p className={research.note}>
        A rule goes from an idea, to a test on its board, to a paper account. One that falls on the
        way is in the failure log below.
      </p>
      <div className={styles.tabPanel}>
        <table className={`${styles.table ?? ''} ${styles.texts ?? ''}`} aria-label="Bots by stage">
          <thead>
            <tr>
              <th scope="col">Bot</th>
              <th scope="col">From</th>
              <th scope="col">Side</th>
              <th scope="col">Judged by</th>
              <th scope="col">Since</th>
              <th scope="col">Next</th>
            </tr>
          </thead>
          {STAGES.map(([stage, title, what]) => {
            const here = bots.filter((bot) => bot.stage === stage);
            return (
              <tbody key={stage}>
                <tr>
                  <th scope="rowgroup" colSpan={6} className={styles.group}>
                    {title} ({here.length}) <span className={styles.muted}>{what}</span>
                  </th>
                </tr>
                {here.map((bot) => (
                  <tr key={`${bot.kind} ${bot.board ?? ''} ${bot.id} ${bot.role ?? ''}`}>
                    <th scope="row" className={styles.words}>
                      <button
                        type="button"
                        className={research.link}
                        onClick={() => {
                          open(bot);
                        }}
                      >
                        {bot.name}
                      </button>
                    </th>
                    <td>{from(bot.board)}</td>
                    <td>{SIDES[bot.side] ?? bot.side}</td>
                    <td>{bot.role === null ? '—' : ROLES[bot.role]}</td>
                    <td>{day(bot.since)}</td>
                    <td className={styles.words}>
                      {stage === 'retired'
                        ? (bot.why ?? 'No reason was asked then')
                        : bot.needs.length > 0
                          ? `${bot.needs.join('. ')}.`
                          : 'Nothing: it goes on trading on paper.'}
                    </td>
                  </tr>
                ))}
              </tbody>
            );
          })}
        </table>
      </div>
      <h2 className={research.subhead}>Failure log ({failures.length})</h2>
      {failures.length === 0 ? (
        <p className={research.note}>
          Nothing fell yet. A rule that fails on its board, on the holdout or in its robustness
          check, a proposal you dismiss and an account you retire are kept here.
        </p>
      ) : (
        <FailureLog failures={failures} from={from} />
      )}
    </div>
  );
}

function FailureLog({
  failures,
  from,
}: {
  failures: readonly Fall[];
  from: (board: string | null) => string;
}) {
  return (
    <div className={styles.tabPanel}>
      <table className={`${styles.table ?? ''} ${styles.texts ?? ''}`} aria-label="Failure log">
        <thead>
          <tr>
            <th scope="col">Rule</th>
            <th scope="col">From</th>
            <th scope="col">Side</th>
            <th scope="col">Judged by</th>
            <th scope="col">Fell at</th>
            <th scope="col">On</th>
            <th scope="col" className={styles.count} title="Runs that tried it">
              Runs
            </th>
            <th scope="col">Why</th>
          </tr>
        </thead>
        <tbody>
          {failures.map((fall) => (
            <tr key={[fall.board, fall.name, fall.side, fall.role, fall.stage].join(' ')}>
              <th scope="row" className={styles.words}>
                {fall.name}
              </th>
              <td>{fall.board === 'account' ? 'Paper account' : from(fall.board)}</td>
              <td>{fall.side === null ? '—' : (SIDES[fall.side] ?? fall.side)}</td>
              <td>{fall.role === null ? '—' : ROLES[fall.role]}</td>
              <td>{fall.stage === null ? '—' : FALL_STAGES[fall.stage]}</td>
              <td>{day(fall.at)}</td>
              <td className={styles.count}>
                {fall.tries === 0 ? 'Never run' : format(fall.tries, 'count')}
              </td>
              <td className={styles.words}>
                {fall.why}
                {fall.passed != null && ` (a later run passed, on ${day(fall.passed)})`}
              </td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}
