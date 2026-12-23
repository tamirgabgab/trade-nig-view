import { useState } from 'react';

import { errorText } from '../api/client.ts';
import {
  useLedgerRules,
  useSaveAnswer,
  useSaveRule,
  type LedgerAccount,
  type LedgerCurrency,
  type LedgerRules,
} from '../api/ledger.ts';
import { formatDay } from '../components/calendar.ts';
import { format, formatFraction, plural } from '../components/formatNumber.ts';
import shell from '../components/ModalShell.module.css';
import { NumberField } from '../components/NumberField.tsx';
import { SegmentedControl } from '../components/SegmentedControl.tsx';
import planner from '../planner/Planner.module.css';
import { money } from './ledgerView.ts';
import styles from './Portfolio.module.css';
import { brokeText, RULE_TEXTS } from './rulesView.ts';

type Rule = LedgerRules['rules'][number];
type Breach = LedgerRules['breaches'][number];
type When = 'since' | 'before';
type Months = '1' | '3' | '6' | '12';

const count = (v: number) => format(v, 'count');

function RuleRow({ rule }: { rule: Rule }) {
  const save = useSaveRule();
  // Until the trades are judged again, the row shows what was asked for.
  const value = save.isPending ? save.variables.value : rule.value;
  const text = RULE_TEXTS[rule.rule];
  const limit = text.unit === '%' ? format(rule.first, 'percent') : count(rule.first);
  return (
    <tr>
      <th scope="row">
        <label className={styles.rule}>
          <input
            type="checkbox"
            checked={value !== null}
            disabled={save.isPending}
            onChange={(e) => {
              save.mutate({ rule: rule.rule, value: e.target.checked ? rule.first : null });
            }}
          />
          {text.label}
        </label>
        {save.error !== null && (
          <p className={styles.error} role="alert">
            {errorText(save.error)}
          </p>
        )}
      </th>
      <td>
        {text.unit === undefined ? null : value === null ? (
          <span className={styles.note}>Off ({limit})</span>
        ) : (
          <NumberField
            label={`Limit: ${text.label}`}
            text=""
            unit={text.unit}
            value={value}
            min={rule.least}
            max={rule.most}
            step={rule.rule === 'fee' ? 0.1 : 1}
            onCommit={(v) => {
              if (v !== value) save.mutate({ rule: rule.rule, value: v });
            }}
          />
        )}
      </td>
      <td>{value === null || rule.changed === null ? '—' : formatDay(rule.changed)}</td>
      {(['since', 'before'] as const).flatMap((when) =>
        (['kept', 'broke', 'unread'] as const).map((of) => (
          <td key={`${when}-${of}`} className={styles.num}>
            {value === null ? '—' : count(rule[when][of])}
          </td>
        )),
      )}
    </tr>
  );
}

function CostRow({
  rule,
  when,
  months,
  least,
  currency,
}: {
  rule: Rule;
  when: When;
  months: number;
  least: number;
  currency: LedgerCurrency;
}) {
  const trades = rule[when];
  const cost = trades.costs.find((c) => c.months === months);
  const name = <th scope="row">{RULE_TEXTS[rule.rule].label}</th>;
  if (cost === undefined) {
    return (
      <tr>
        {name}
        <td colSpan={5}>{money(trades.over ?? 0, currency)} of commissions above the limit</td>
      </tr>
    );
  }
  if (cost.gap === null) {
    return (
      <tr>
        {name}
        <td colSpan={5}>
          Not enough yet: {count(cost.kept)} kept and {count(cost.broke)} broken got there, of{' '}
          {count(least)} each
        </td>
      </tr>
    );
  }
  return (
    <tr>
      {name}
      <td className={styles.num}>
        {formatFraction(cost.kept_mean)} ({count(cost.kept)})
      </td>
      <td className={styles.num}>
        {formatFraction(cost.broke_mean)} ({count(cost.broke)})
      </td>
      <td className={styles.num}>{formatFraction(cost.gap)}</td>
      <td className={styles.num}>
        {cost.low === null
          ? 'None: they all overlap'
          : `${formatFraction(cost.low)} to ${formatFraction(cost.high)}`}
      </td>
      <td>{cost.told ? 'More than luck explains' : 'Cannot be told from luck'}</td>
    </tr>
  );
}

/** Why a trade broke a rule: a line, saved when it is left. */
function Reason({ breach, name }: { breach: Breach; name: string }) {
  const save = useSaveAnswer();
  const [typed, setTyped] = useState<string | null>(null);
  return (
    <>
      <input
        className={shell.input}
        aria-label={`Why: ${name}`}
        dir="auto"
        maxLength={300}
        value={typed ?? breach.reason}
        onChange={(e) => {
          setTyped(e.target.value);
        }}
        onBlur={() => {
          if (typed === null || (!save.isPending && typed.trim() === breach.reason)) return;
          const { account_id, day, symbol, side } = breach;
          save.mutate(
            { account_id, day, symbol, side, reason: typed },
            {
              // What was typed while it was being saved stays, to be saved when it is left.
              onSuccess: () => {
                setTyped((now) => (now === typed ? null : now));
              },
            },
          );
        }}
      />
      {save.error !== null && (
        <p className={styles.error} role="alert">
          {errorText(save.error)}
        </p>
      )}
    </>
  );
}

function Breaches({
  breaches,
  when,
  accounts,
}: {
  breaches: Breach[];
  when: When;
  accounts: readonly LedgerAccount[];
}) {
  const rows = breaches
    .map((b) => ({ ...b, broken: b.broken.filter((x) => x.since === (when === 'since')) }))
    .filter((b) => b.broken.length > 0);
  if (rows.length === 0) {
    return (
      <p className={styles.note}>
        No trade {when === 'since' ? 'since you set them' : 'from before them'} broke a rule.
      </p>
    );
  }
  const named = new Set(breaches.map((b) => b.account_id)).size > 1;
  return (
    <div className={styles.preview}>
      <table className={planner.table} aria-label="Trades that broke a rule">
        <thead>
          <tr>
            <th scope="col">Trade</th>
            {named && <th scope="col">Account</th>}
            <th scope="col">What it broke</th>
            <th scope="col">Why</th>
          </tr>
        </thead>
        <tbody>
          {rows.map((b) => {
            const name = `${b.side === 'buy' ? 'Buy' : 'Sale'} of ${b.symbol}, ${formatDay(b.day)}`;
            const key = `${String(b.account_id)}-${b.day}-${b.symbol}-${b.side}`;
            return (
              <tr key={key}>
                <th scope="row">{name}</th>
                {named && <td>{accounts.find((a) => a.id === b.account_id)?.name ?? '—'}</td>}
                <td>
                  {b.broken.map((x) => (
                    <div key={x.rule}>{brokeText(x)}</div>
                  ))}
                </td>
                <td>
                  <Reason breach={b} name={name} />
                </td>
              </tr>
            );
          })}
        </tbody>
      </table>
    </div>
  );
}

/**
 * The user's own rules (RM9, ADR 0241): each with a switch and a limit, how many trades kept and
 * broke it since it was set and before it, what breaking it cost against the index, and each trade
 * that broke one with the reason. Every real account, whatever the page's. They mark and never
 * stop; no Claude tool reads them.
 */
export function MyRules({
  accounts,
  currency,
  index: asked,
}: {
  accounts: readonly LedgerAccount[];
  currency: LedgerCurrency;
  index: string;
}) {
  const [when, setWhen] = useState<When>('since');
  const [months, setMonths] = useState<Months>('12');
  const { data, error } = useLedgerRules({ currency, index: asked });
  if (error !== null) {
    return (
      <p className={styles.error} role="alert">
        {errorText(error)}
      </p>
    );
  }
  if (data === undefined) return <p className={styles.note}>Reading your rules…</p>;
  const on = data.rules.filter((r) => r.value !== null);
  const index = data.index ?? 'the index';
  return (
    <section className={styles.section} aria-label="My rules">
      <h2 className={styles.heading}>My rules</h2>
      <p className={styles.note}>
        Rules you give yourself, over all your real accounts. Switch on the ones that are yours: a
        trade that breaks one is marked and asked why, and is never stopped. A trade is judged by
        the limit of its own day, so changing a limit does not rewrite the past; the ones from
        before a rule are judged by today&apos;s limit and counted apart.
      </p>
      {data.warnings.map((w) => (
        <p key={w} className={styles.warning}>
          {w}
        </p>
      ))}
      <div className={styles.preview}>
        <table className={planner.table} aria-label="My rules">
          <thead>
            <tr>
              <th scope="col" rowSpan={2}>
                Rule
              </th>
              <th scope="col" rowSpan={2}>
                Limit
              </th>
              <th scope="col" rowSpan={2}>
                Set on
              </th>
              <th scope="colgroup" colSpan={3}>
                Trades since it was set
              </th>
              <th scope="colgroup" colSpan={3}>
                Trades before it
              </th>
            </tr>
            <tr>
              {(['since', 'before'] as const).flatMap((w) =>
                ['Kept it', 'Broke it', 'Not known'].map((t) => (
                  <th key={`${w}-${t}`} scope="col" className={styles.num}>
                    {t}
                  </th>
                )),
              )}
            </tr>
          </thead>
          <tbody>
            {data.rules.map((r) => (
              <RuleRow key={r.rule} rule={r} />
            ))}
          </tbody>
        </table>
      </div>
      <p className={styles.note}>
        A trade: all you bought, or sold, of a symbol in an account on a day. Not known: no price
        near a day the rule needs.
      </p>
      {on.length > 0 && (
        <>
          <div className={styles.bar}>
            <SegmentedControl
              label="Which trades"
              options={[
                { value: 'since', label: 'Since each rule' },
                { value: 'before', label: 'Before it' },
              ]}
              value={when}
              onChange={setWhen}
            />
            <SegmentedControl
              label="How long after"
              options={(['1', '3', '6', '12'] as const).map((m) => ({
                value: m,
                label: plural(Number(m), 'month'),
              }))}
              value={months}
              onChange={setMonths}
            />
          </div>
          <table className={planner.table} aria-label="What breaking a rule cost">
            <thead>
              <tr>
                <th scope="col">Rule</th>
                <th scope="col" className={styles.num}>
                  Kept it (trades)
                </th>
                <th scope="col" className={styles.num}>
                  Broke it (trades)
                </th>
                <th scope="col" className={styles.num}>
                  Broken less kept
                </th>
                <th scope="col" className={styles.num}>
                  95% range
                </th>
                <th scope="col">So far</th>
              </tr>
            </thead>
            <tbody>
              {on.map((r) => (
                <CostRow
                  key={r.rule}
                  rule={r}
                  when={when}
                  months={Number(months)}
                  least={data.min_trades}
                  currency={currency}
                />
              ))}
            </tbody>
          </table>
          <p className={styles.note}>
            What a trade was worth {plural(Number(months), 'month')} later against {index}: for a
            buy what it made less {index}, for a sale {index} less what it made; before tax and
            commissions. A minus under Broken less kept: breaking the rule cost you. With several
            rules and lengths, about one in twenty looks told from luck by luck alone
            {when === 'before' &&
              ', and a rule chosen after seeing these trades looks better than it is'}
            .
          </p>
          <Breaches breaches={data.breaches} when={when} accounts={accounts} />
        </>
      )}
    </section>
  );
}
