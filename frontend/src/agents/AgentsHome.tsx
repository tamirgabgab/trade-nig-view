import {
  useAccounts,
  useAccountViews,
  useLifecycle,
  type Account,
  type AccountView,
  type Bot,
} from '../api/accounts.ts';
import { errorText } from '../api/client.ts';
import { useEvaluation } from '../api/evaluation.ts';
import { Badge } from '../components/Badge.tsx';
import { format, plural } from '../components/formatNumber.ts';
import { Gain } from '../components/Gain.tsx';
import { Sparkline } from '../components/Sparkline.tsx';
import research from '../research/Research.module.css';
import { useUiStore } from '../store/uiStore.ts';
import styles from './Agents.module.css';
import { FormulaBadge } from './FormulaChanges.tsx';
import { openBot } from './openBot.ts';
import { FailureLog, Stages } from './Stages.tsx';
import { ordersText, shekels, signedPercent } from './ticketText.ts';

const openAccount = (id: string) => {
  useUiStore.getState().openRow({ place: 'account', id, row: null });
};

/** A line of what waits: what it is, by name, and what to do. */
function Wait({ name, text, go }: { name: string; text: string; go: () => void }) {
  return (
    <li>
      <button type="button" className={research.link} onClick={go}>
        {name}
      </button>{' '}
      {text}
    </li>
  );
}

const BAND = { inside: 'Inside', above: 'Above', below: 'Below' };

/** The record against its expected band: judged from 60 sessions on, so asked for only then (each
 *  is a full run of the account). */
function BandState({ id, left }: { id: string; left: number | null }) {
  const evaluation = useEvaluation(id, null, left === 0);
  if (left === null) return '—';
  if (left > 0) return 'Not judged yet';
  if (evaluation.isError) return 'Could not be read';
  const band = evaluation.data?.band;
  if (band === undefined || band.status === 'computing') return 'Computing…';
  if (band.status !== 'ready') return 'No band';
  if (band.state == null) return 'Not judged yet'; // its bars are behind: under 60 of them in
  return band.state === 'below' ? <Badge tone="warning">Below</Badge> : BAND[band.state];
}

function AccountRow({
  account: a,
  view,
  failed,
  left,
}: {
  account: Account;
  view: AccountView | undefined;
  failed: boolean;
  left: number | null;
}) {
  const part = (value: number | null | undefined) =>
    value == null ? null : (100 * value) / a.capital;
  const held = view?.held.at(-1);
  const holding = held === undefined ? null : part(held - a.capital);
  return (
    <tr>
      <th scope="row" className={styles.words}>
        <button
          type="button"
          className={research.link}
          onClick={() => {
            openAccount(a.id);
          }}
        >
          {a.name}
        </button>{' '}
        {a.status !== 'live' && (
          <Badge tone="warning">{a.status === 'paused' ? 'Paused' : 'Stopped'}</Badge>
        )}{' '}
        <FormulaBadge account={a} />
      </th>
      <td className={styles.count}>{shekels(a.equity ?? a.capital)}</td>
      <td className={styles.count}>
        {a.profit === null ? (
          'No session yet'
        ) : (
          <Gain
            value={a.profit}
            text={`${shekels(a.profit, true)} (${signedPercent(part(a.profit))})`}
          />
        )}
      </td>
      <td className={styles.count}>
        {holding === null ? '—' : <Gain value={holding} text={signedPercent(holding)} />}
      </td>
      <td>
        {failed
          ? 'Could not be read'
          : view === undefined
            ? 'Reading…'
            : view.curve.length > 1 && <Sparkline values={view.curve} width={120} height={24} />}
      </td>
      <td>
        <BandState id={a.id} left={left} />
      </td>
      <td className={styles.count}>
        {left === null ? '—' : left > 0 ? format(left, 'count') : 'Reached'}
      </td>
    </tr>
  );
}

/**
 * Agents' Home (BT5, ADR 0269): what waits for the user, then every running paper account in a row
 * of its own, then every rule by its stage and the failure log (BT4's Stages). Read only.
 */
export function AgentsHome() {
  const lifecycle = useLifecycle();
  const accounts = useAccounts();
  const running = (accounts.data ?? []).filter((a) => a.status !== 'retired');
  const views = useAccountViews(running.map((a) => a.id));
  const error = lifecycle.error ?? accounts.error;
  if (error !== null)
    return (
      <p className={research.error} role="alert">
        {errorText(error)}
      </p>
    );
  if (lifecycle.data === undefined || accounts.data === undefined)
    return (
      <p className={research.note} role="status">
        Reading the accounts and the rules…
      </p>
    );
  const { bots, failures } = lifecycle.data;
  const waiting = (kinds: Bot['kind'][]) => bots.filter((b) => b.waiting && kinds.includes(b.kind));
  const [proposal, ...more] = waiting(['proposal']);
  const orders = running.flatMap((account, i) => {
    const text = ordersText(views[i]?.data?.pending ?? []);
    return text === null ? [] : [{ account, text }];
  });
  const stopped = waiting(['account']);
  const ready = waiting(['rule', 'model']);
  const reading = views.some((v) => v.isPending);
  const unread = running.filter((_, i) => views[i]?.isError);
  const none = stopped.length + ready.length + orders.length === 0 && proposal === undefined;
  const left = new Map(bots.map((b) => [b.id, b.left ?? null]));
  return (
    <div className={`${research.page ?? ''} ${styles.home ?? ''}`}>
      <h2 className={research.subhead}>Waiting for you</h2>
      {!none && (
        <ul className={styles.waits} aria-label="Waiting for you">
          {stopped.map((b) => (
            <Wait
              key={b.id}
              name={b.name}
              text={`${b.needs.at(-1) ?? ''}.`}
              go={() => {
                openBot(b);
              }}
            />
          ))}
          {ready.map((b) => (
            <Wait
              key={`${b.board ?? ''} ${b.id}`}
              name={b.name}
              text="passed its board and its robustness check: open a paper account on it."
              go={() => {
                openBot(b);
              }}
            />
          ))}
          {proposal !== undefined && (
            <Wait
              name={more.length === 0 ? proposal.name : plural(more.length + 1, 'proposal')}
              text="of the research agent: approve, dismiss or test as a strategy."
              go={() => {
                openBot(proposal);
              }}
            />
          )}
          {orders.map(({ account, text }) => (
            <Wait
              key={`orders ${account.id}`}
              name={account.name}
              text={text}
              go={() => {
                openAccount(account.id);
              }}
            />
          ))}
        </ul>
      )}
      {reading ? (
        <p className={research.note} role="status">
          Reading the accounts’ orders…
        </p>
      ) : (
        none && unread.length === 0 && <p className={research.note}>Nothing waits for you.</p>
      )}
      {unread.length > 0 && (
        <p className={research.error} role="alert">
          The orders of {unread.map((a) => a.name).join(', ')} could not be read.
        </p>
      )}
      <h2 className={research.subhead}>Paper accounts ({format(running.length, 'count')})</h2>
      {running.length === 0 ? (
        <p className={research.note}>
          None yet. A rule that passed its board can trade on paper: Accounts opens one.
        </p>
      ) : (
        <div className={styles.tabPanel}>
          <table
            className={`${styles.table ?? ''} ${styles.texts ?? ''}`}
            aria-label="Paper accounts"
          >
            <thead>
              <tr>
                <th scope="col">Account</th>
                <th scope="col" className={styles.count}>
                  Worth
                </th>
                <th scope="col" className={styles.count}>
                  Profit
                </th>
                <th scope="col" className={styles.count}>
                  Bought and held
                </th>
                <th scope="col">Its record</th>
                <th scope="col">Against its band</th>
                <th
                  scope="col"
                  className={styles.count}
                  title="Sessions left until its record can be judged against its band"
                >
                  Sessions to 60
                </th>
              </tr>
            </thead>
            <tbody>
              {running.map((a, i) => (
                <AccountRow
                  key={a.id}
                  account={a}
                  view={views[i]?.data}
                  failed={views[i]?.isError === true}
                  left={left.get(a.id) ?? null}
                />
              ))}
            </tbody>
          </table>
        </div>
      )}
      <Stages bots={bots} />
      <FailureLog failures={failures} />
    </div>
  );
}
