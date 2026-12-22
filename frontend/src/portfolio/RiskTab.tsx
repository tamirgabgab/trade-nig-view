import { useState } from 'react';

import { errorText } from '../api/client.ts';
import {
  useCheckNow,
  useLedgerRisk,
  useLedgerVar,
  type LedgerCheck,
  type LedgerIdleCash,
  type LedgerRisk,
  type LedgerUsAssets,
  type LedgerVar,
  type VarPast,
} from '../api/ledger.ts';
import { Badge } from '../components/Badge.tsx';
import { Button } from '../components/Button.tsx';
import { formatDay } from '../components/calendar.ts';
import { format, formatFraction, plural } from '../components/formatNumber.ts';
import planner from '../planner/Planner.module.css';
import { GUARD_RULES } from '../store/portfolioSettings.ts';
import { useSettingsStore } from '../store/settingsStore.ts';
import { useUiStore } from '../store/uiStore.ts';
import { money } from './ledgerView.ts';
import styles from './Portfolio.module.css';
import { AHEAD, METHOD, failures, verdictText } from './riskView.ts';
import { VarOnPast } from './VarOnPast.tsx';

/** The US assets are in dollars, every other rule a fraction. */
const ruleNumber = (c: LedgerCheck, v: number | null) =>
  c.rule === 'us_assets' ? money(v, 'USD') : formatFraction(v);

/** Whether a rule sends a message, or when it did (RM4). */
function Message({ check }: { check: LedgerCheck }) {
  if (!check.speaks) return 'Off';
  if (check.told === null) return 'On';
  return (
    <span title={`Again once a check found it below ${ruleNumber(check, check.again_below)}`}>
      Sent {formatDay(check.told)}
    </span>
  );
}

/** Every rule with its number against its threshold, and the daily check (RM4, ADR 0228). */
function Rules({ data }: { data: LedgerRisk }) {
  const checkNow = useCheckNow();
  const showToast = useUiStore((s) => s.showToast);
  return (
    <section className={styles.section} aria-label="Rules">
      <h2 className={styles.heading}>Rules</h2>
      <table className={planner.table} aria-label="Warning rules">
        <thead>
          <tr>
            <th scope="col">Rule</th>
            <th scope="col">Largest</th>
            <th scope="col" className={styles.num}>
              Now
            </th>
            <th scope="col" className={styles.num}>
              Threshold
            </th>
            <th scope="col">State</th>
            <th scope="col">Message</th>
          </tr>
        </thead>
        <tbody>
          {data.checks.map((c) => (
            <tr key={c.rule}>
              <th scope="row">{GUARD_RULES[c.rule]}</th>
              <td>{c.name || '—'}</td>
              <td className={styles.num}>{ruleNumber(c, c.value)}</td>
              <td className={styles.num}>{ruleNumber(c, c.threshold)}</td>
              <td>
                {c.fired ? (
                  <Badge tone="warning" title={c.over.join(', ')}>
                    Above
                  </Badge>
                ) : (
                  'Within'
                )}
              </td>
              <td>
                <Message check={c} />
              </td>
            </tr>
          ))}
        </tbody>
      </table>
      <p className={styles.note}>
        Once a day, after New York&apos;s close, a rule that was crossed writes one message to
        Notifications and to Today.{' '}
        {data.checked === null
          ? 'No check has run yet.'
          : `Last checked by the closes of ${formatDay(data.checked)}.`}
      </p>
      <div className={styles.bar}>
        <Button
          disabled={checkNow.isPending}
          onClick={() => {
            checkNow.mutate(undefined, {
              onSuccess: (n) => {
                showToast(
                  n === 0 ? 'Checked: no new message' : `Checked: ${plural(n, 'new message')}`,
                );
              },
            });
          }}
        >
          Check now
        </Button>
        <Button
          onClick={() => {
            useUiStore.getState().openSettingsSection('portfolio');
          }}
        >
          Change rules
        </Button>
      </div>
      {checkNow.error !== null && (
        <p className={styles.error} role="alert">
          {errorText(checkNow.error)}
        </p>
      )}
    </section>
  );
}

/** What the ledger holds in US securities against the US estate tax's $60,000 (RM4). */
function UsAssets({ us }: { us: LedgerUsAssets | null }) {
  return (
    <section className={styles.section} aria-label="US assets">
      <h2 className={styles.heading}>US assets</h2>
      <p className={styles.note}>
        The estate of a person who is not a US citizen or resident files a US estate tax return when
        its US assets are above $60,000: shares and funds of US issuers, wherever they are held.
        This counts only what is in the ledger. Not tax advice.
      </p>
      {us === null ? (
        <p className={styles.warning}>No dollar rate: not computed.</p>
      ) : (
        <>
          {us.lines.length > 0 && (
            <table className={planner.table} aria-label="US assets">
              <thead>
                <tr>
                  <th scope="col">Security</th>
                  <th scope="col">Country</th>
                  <th scope="col" className={styles.num}>
                    Value ($)
                  </th>
                </tr>
              </thead>
              <tbody>
                {us.lines.map((x) => (
                  <tr key={x.symbol}>
                    <th scope="row" title={x.name ?? undefined}>
                      {x.symbol}
                    </th>
                    <td>{x.checked ? 'US' : 'US, not confirmed'}</td>
                    <td className={styles.num}>{money(x.value, 'USD')}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          )}
          <p className={styles.note}>
            Together {money(us.total, 'USD')} of {money(us.limit, 'USD')}. Dollar cash at a US
            broker: {money(us.cash, 'USD')}, not in the sum: the sources disagree whether it counts.
            An account is marked as a US broker&apos;s in its Fees &amp; tax.
          </p>
          {us.lines.some((x) => !x.checked) && (
            <Button
              onClick={() => {
                useUiStore.getState().openPage('portfolio', 'income');
              }}
            >
              Confirm countries
            </Button>
          )}
        </>
      )}
    </section>
  );
}

/** The cash that waits in the accounts of securities (RM4). */
function IdleCash({ cash }: { cash: LedgerIdleCash }) {
  return (
    <section className={styles.section} aria-label="Idle cash">
      <h2 className={styles.heading}>Idle cash</h2>
      <p className={styles.note}>
        {money(cash.ils, 'ILS')} in shekels and {money(cash.usd, 'ILS')} worth of dollars in the
        accounts that hold securities: {formatFraction(cash.weight)} of the portfolio.{' '}
        {cash.rate === null || cash.earns === null
          ? 'No Bank of Israel rate now.'
          : `A year of the shekels at the Bank of Israel’s rate, ${formatFraction(cash.rate)}, is ${money(cash.earns, 'ILS')} before tax.`}{' '}
        A dollar rate is not known here, and a fund&apos;s or a Cash account&apos;s money is not
        counted.
      </p>
    </section>
  );
}

interface VarRow {
  ahead: string;
  method: string;
  covered: number;
  value: number;
  es: number;
  /** How it did on the past, once read. */
  past: string;
}

/** The day's numbers (the guard's too), then the week's and the month's. */
function numbers(day: LedgerRisk | undefined, longer: LedgerVar | undefined): VarRow[] {
  const past = (ahead: keyof typeof AHEAD, method: keyof typeof METHOD) => {
    const tested = longer?.today.find((w) => w.ahead === ahead)?.tested;
    const t = tested?.find((x) => x.method === method);
    return t === undefined ? '—' : verdictText(t);
  };
  const of = (
    ahead: keyof typeof AHEAD,
    x: Pick<
      LedgerRisk,
      'covered' | 'var_normal' | 'es_normal' | 'var_historical' | 'es_historical'
    >,
  ) =>
    (
      [
        ['normal', x.var_normal, x.es_normal],
        ['historical', x.var_historical, x.es_historical],
      ] as const
    ).flatMap(([method, value, es]) =>
      value === null || es === null
        ? []
        : [
            {
              ahead: AHEAD[ahead],
              method: METHOD[method],
              covered: x.covered,
              value,
              es,
              past: past(ahead, method),
            },
          ],
    );
  return [
    ...(day === undefined ? [] : of('day', day)),
    ...(longer?.ahead ?? []).flatMap((x) => of(x.ahead, x)),
  ];
}

function Numbers({ rows }: { rows: VarRow[] }) {
  return (
    <table className={planner.table} aria-label="VaR and ES">
      <thead>
        <tr>
          <th scope="col">Ahead</th>
          <th scope="col">Method</th>
          {['VaR', 'ES', 'VaR (₪)', 'ES (₪)'].map((h) => (
            <th key={h} scope="col" className={styles.num}>
              {h}
            </th>
          ))}
          <th scope="col">On the past</th>
        </tr>
      </thead>
      <tbody>
        {rows.map((r) => (
          <tr key={`${r.ahead} ${r.method}`}>
            <th scope="row">{r.ahead}</th>
            <td>{r.method}</td>
            <td className={styles.num}>{formatFraction(r.value)}</td>
            <td className={styles.num}>{formatFraction(r.es)}</td>
            <td className={styles.num}>{money(r.value * r.covered, 'ILS')}</td>
            <td className={styles.num}>{money(r.es * r.covered, 'ILS')}</td>
            <td>{r.past}</td>
          </tr>
        ))}
      </tbody>
    </table>
  );
}

/** Every test that failed, in words beside the numbers. */
function Failures({ data }: { data: LedgerVar }) {
  const said = [
    ...failures(data.today, 'With today’s holdings'),
    ...failures(data.was, 'As the portfolio was'),
  ];
  return (
    said.length > 0 && (
      <ul className={styles.list} aria-label="Tests that failed">
        {said.map((x) => (
          <li key={x} className={styles.warning}>
            {x}
          </li>
        ))}
      </ul>
    )
  );
}

/** What the week and the month are read from. */
function Longer({ data }: { data: LedgerVar }) {
  return (
    <p className={styles.note}>
      {data.ahead.map((x) => (
        <span key={x.ahead}>
          {AHEAD[x.ahead]} from {format(x.periods, 'count')} real overlapping ones since{' '}
          {formatDay(x.start)}
          {x.stood_in > 0 && (
            <> ({formatFraction(x.stood_in / x.covered)} of it on a stand-in&apos;s prices)</>
          )}
          .{' '}
        </span>
      ))}
      {data.missing.length > 0 && <>Not in them: {data.missing.join(', ')}.</>}
    </p>
  );
}

/**
 * The real portfolio's risk (XY15, ADR 0194) and its guard (RM4, ADR 0228): the rules, each with
 * its number against its threshold (Settings › Portfolio) and its message; the US assets; the
 * idle cash; and QB2's VaR and ES in shekels, a day, a week and a month ahead (RM6, ADR 0236),
 * Normal and filtered historical, how they did on the past, each holding's part of the day's and
 * what is left out.
 */
export function RiskTab() {
  const portfolio = useSettingsStore((s) => s.portfolio);
  const quant = useSettingsStore((s) => s.quant);
  const [past, setPast] = useState<VarPast>('long');
  const settings = [portfolio, quant.cov_window, quant.cov_estimator, quant.ewma_lambda];
  const query = useLedgerRisk(settings);
  const longer = useLedgerVar(past, settings);
  const data = query.data;
  const rows = numbers(data, longer.data);
  return (
    <div aria-label="Risk">
      {[query.error, longer.error].map(
        (e, i) =>
          e !== null && (
            <p key={i} className={styles.error} role="alert">
              {errorText(e)}
            </p>
          ),
      )}
      {(data?.warnings ?? []).map((w) => (
        <p key={w} className={styles.warning}>
          {w}
        </p>
      ))}
      {data !== undefined && (
        <>
          <Rules data={data} />
          <UsAssets us={data.us_assets} />
          <IdleCash cash={data.idle_cash} />
          <section className={styles.section} aria-label="Value at risk">
            <h2 className={styles.heading}>Value at risk</h2>
            {data.note !== null && <p className={styles.note}>{data.note}</p>}
            {rows.length > 0 && <Numbers rows={rows} />}
            {longer.data !== undefined && <Failures data={longer.data} />}
            {data.var_normal !== null && (
              <>
                <p className={styles.note}>
                  At {format(data.level * 100, 'percent')}: the loss exceeded one period in{' '}
                  {format(1 / (1 - data.level), 'count')}. A day from{' '}
                  {format(data.periods, 'count')} daily returns, {formatDay(data.start ?? '')} to{' '}
                  {formatDay(data.end ?? '')}, in shekels (a dollar holding with the dollar&apos;s
                  move). Measured {money(data.covered, 'ILS')}, of it {money(data.riskless, 'ILS')}{' '}
                  shekel cash.
                </p>
                {longer.data !== undefined && <Longer data={longer.data} />}
                <table className={planner.table} aria-label="Each holding's part">
                  <thead>
                    <tr>
                      <th scope="col">Holding</th>
                      <th scope="col" className={styles.num}>
                        Value
                      </th>
                      <th scope="col" className={styles.num}>
                        Weight
                      </th>
                      <th scope="col" className={styles.num}>
                        Part of the VaR (Normal)
                      </th>
                      <th scope="col" className={styles.num}>
                        Part (filtered historical)
                      </th>
                      <th scope="col" className={styles.num}>
                        Share of the VaR
                      </th>
                    </tr>
                  </thead>
                  <tbody>
                    {data.lines.map((x) => (
                      <tr key={x.name}>
                        <th scope="row">{x.name}</th>
                        <td className={styles.num}>{money(x.value, 'ILS')}</td>
                        <td className={styles.num}>{formatFraction(x.weight)}</td>
                        <td className={styles.num}>{formatFraction(x.normal)}</td>
                        <td className={styles.num}>{formatFraction(x.historical)}</td>
                        <td className={styles.num}>
                          {formatFraction(
                            data.var_normal !== null && data.var_normal > 0
                              ? x.normal / data.var_normal
                              : null,
                          )}
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </>
            )}
            {data.excluded.length > 0 && (
              <section aria-label="Left out of the VaR">
                <h3 className={styles.heading}>Left out of the day&apos;s</h3>
                <ul className={styles.list}>
                  {data.excluded.map((e) => (
                    <li key={`${e.name}-${e.reason}`}>
                      {e.name} ({money(e.value, 'ILS')}): {e.reason}
                    </li>
                  ))}
                </ul>
              </section>
            )}
          </section>
          <VarOnPast data={longer.data} past={past} onPast={setPast} />
        </>
      )}
    </div>
  );
}
