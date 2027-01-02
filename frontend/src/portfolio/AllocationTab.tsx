import { useState } from 'react';
import { createPortal } from 'react-dom';

import {
  useDeleteTargets,
  useLedgerAllocation,
  usePlan,
  useSaveTargets,
  type LedgerAccount,
  type LedgerDimension,
  type LedgerPlan,
  type LedgerPlanIn,
  type LedgerPlanTrade,
} from '../api/ledger.ts';
import { Button } from '../components/Button.tsx';
import { datesIn } from '../components/calendar.ts';
import { amountMark, formatFraction } from '../components/formatNumber.ts';
import { SegmentedControl } from '../components/SegmentedControl.tsx';
import { Skeleton } from '../components/Skeleton.tsx';
import { useSettingsStore } from '../store/settingsStore.ts';
import planner from '../planner/Planner.module.css';
import { AllocationOverTime } from './AllocationOverTime.tsx';
import { ExportButtons } from './ExportButtons.tsx';
import { ExposureTable } from './ExposureTable.tsx';
import { allocationTable } from './ledgerTables.ts';
import { money, unitPrice, unitsText } from './ledgerView.ts';
import { Failed } from './Failed.tsx';
import { noTrade } from './noTrade.ts';
import { Warnings } from './Warnings.tsx';
import styles from './Portfolio.module.css';
import { removeWithUndo } from './removeWithUndo.ts';
import { TargetsDialog } from './TargetsDialog.tsx';

const DIMENSIONS: readonly (readonly [LedgerDimension, string])[] = [
  ['holding', 'Holding'],
  ['asset_type', 'Asset type'],
  ['sector', 'Sector'],
  ['currency', 'Currency'],
  ['account', 'Account'],
];

/**
 * The allocation, the targets and the rebalancing plan (XY14, ADR 0194): every real account
 * today by holding, asset type, sector, currency or account, each group's weight against its
 * target; and a plan in whole units with its fees and tax. The plan is a list to read.
 */
export function AllocationTab({ accounts }: { accounts: readonly LedgerAccount[] }) {
  const query = useLedgerAllocation();
  const data = query.data;
  const [picked, setPicked] = useState<LedgerDimension | null>(null);
  const [editing, setEditing] = useState(false);
  const dimension = picked ?? data?.active ?? 'holding';
  const label = DIMENSIONS.find(([d]) => d === dimension)?.[1] ?? 'Holding';
  const rows = data?.dimensions[dimension] ?? [];
  const largest = Math.max(...rows.flatMap((g) => [g.weight, g.target ?? 0]));
  const share = (of: number) => `${String((100 * Math.max(of, 0)) / largest)}%`;
  const saved = data?.targets[dimension];
  const remove = useDeleteTargets();
  const restore = useSaveTargets();
  const named = new Map(accounts.map((a) => [a.id, a.name]));

  return (
    <div aria-label="Allocation">
      <div className={styles.bar}>
        <SegmentedControl
          label="By"
          options={DIMENSIONS.map(([value, text]) => ({ value, label: text }))}
          value={dimension}
          onChange={setPicked}
        />
        <Button
          data-edits=""
          disabled={data === undefined || data.total === 0}
          onClick={() => {
            setEditing(true);
          }}
        >
          Edit targets
        </Button>
        {saved !== undefined && (
          <Button
            data-edits=""
            onClick={() => {
              const active = data?.active === dimension;
              removeWithUndo(
                `Deleted the targets by ${label.toLowerCase()}`,
                () => remove.mutateAsync(dimension),
                () => restore.mutateAsync({ dimension, weights: saved, active }),
              );
            }}
          >
            Delete targets
          </Button>
        )}
      </div>
      <p className={styles.note}>
        Every real account today in shekels, valued as on the Performance tab (a Model portfolio is
        never in it). A fund counts by its basket; cash is a group of its own.
        {data?.active === dimension && ' These targets are the active ones.'}
      </p>
      <Failed error={query.error} />
      {query.isLoading && <Skeleton label="Reading the allocation…" />}
      <Warnings of={data?.warnings} />
      {data !== undefined && data.total === 0 && (
        <p className={styles.note}>Nothing held yet: add a deposit, a trade or a balance.</p>
      )}
      {rows.length > 0 && (
        <section className={styles.section} aria-label="Allocation table">
          <div className={styles.headingRow}>
            <h2 className={styles.heading}>
              By {label.toLowerCase()}: {money(data?.total, 'ILS')}
            </h2>
            <div className={styles.headingTools}>
              <ExportButtons
                name="Allocation"
                file={['allocation', dimension]}
                table={() => allocationTable(rows, dimension)}
              />
            </div>
          </div>
          <table className={planner.table} aria-label={`Allocation by ${label.toLowerCase()}`}>
            <thead>
              <tr>
                <th scope="col">{label}</th>
                <th scope="col" className={styles.num}>
                  Value
                </th>
                <th scope="col" className={styles.num}>
                  Weight
                </th>
                {/* The numbers beside it, drawn. */}
                <td />
                <th scope="col" className={styles.num}>
                  Target
                </th>
                <th scope="col" className={styles.num}>
                  Drift
                </th>
                <th scope="col" className={styles.num}>
                  Off by
                </th>
              </tr>
            </thead>
            <tbody>
              {rows.map((g) => (
                <tr key={g.name}>
                  <th scope="row">{g.name}</th>
                  <td className={styles.num}>{money(g.value, 'ILS')}</td>
                  <td className={styles.num}>{formatFraction(g.weight)}</td>
                  <td>
                    <span
                      className={styles.weightBar}
                      aria-hidden="true"
                      title={`${formatFraction(g.weight)}${g.target === null ? '' : `, the target ${formatFraction(g.target)} at the mark`}`}
                    >
                      <span style={{ width: share(g.weight) }} />
                      {g.target !== null && <i style={{ left: share(g.target) }} />}
                    </span>
                  </td>
                  <td className={styles.num}>{formatFraction(g.target)}</td>
                  <td className={styles.num}>{formatFraction(g.drift)}</td>
                  <td className={styles.num}>{money(g.drift_value, 'ILS')}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </section>
      )}
      {rows.length > 0 && <AllocationOverTime dimension={dimension} label={label} />}
      <ExposureTable />
      {data !== undefined && data.total > 0 && (
        <PlanSection
          key={dimension}
          dimension={dimension}
          ready={saved !== undefined}
          tradable={data.tradable}
          named={named}
        />
      )}
      {/* Over the page's stacking context, as the page's other dialogs. */}
      {editing &&
        createPortal(
          <TargetsDialog
            dimension={dimension}
            label={label}
            groups={rows}
            saved={saved}
            onClose={() => {
              setEditing(false);
            }}
          />,
          document.body,
        )}
    </div>
  );
}

function PlanSection({
  dimension,
  ready,
  tradable,
  named,
}: {
  dimension: LedgerDimension;
  ready: boolean;
  tradable: readonly number[];
  named: ReadonlyMap<number, string>;
}) {
  const [mode, setMode] = useState<LedgerPlanIn['mode']>('new_money');
  const [typed, setTyped] = useState('');
  const [account, setAccount] = useState<number | null>(tradable[0] ?? null);
  const plan = usePlan();
  const amount = typed.trim() === '' ? 0 : Number(typed);
  const valid = Number.isFinite(amount) && amount >= 0 && (amount === 0 || account !== null);
  return (
    <section data-edits="" className={styles.section} aria-label="Rebalancing plan">
      <h2 className={styles.heading}>Rebalancing plan</h2>
      <div className={styles.bar}>
        <SegmentedControl
          label="Plan"
          options={[
            { value: 'new_money', label: 'New money only' },
            { value: 'with_sales', label: 'With sales' },
          ]}
          value={mode}
          onChange={setMode}
        />
        <label className={styles.field}>
          New money (₪)
          <input
            className={styles.small}
            inputMode="decimal"
            data-amount={amountMark(typed)}
            value={typed}
            placeholder="0"
            onChange={(e) => {
              setTyped(e.target.value);
            }}
          />
        </label>
        <label className={styles.field}>
          Into
          <select
            value={account ?? ''}
            disabled={tradable.length === 0}
            onChange={(e) => {
              setAccount(e.target.value === '' ? null : Number(e.target.value));
            }}
          >
            {tradable.map((id) => (
              <option key={id} value={id}>
                {named.get(id)}
              </option>
            ))}
          </select>
        </label>
        <Button
          variant="primary"
          disabled={!ready || !valid || plan.isPending}
          title={ready ? undefined : 'Set the targets first'}
          onClick={() => {
            plan.mutate({ dimension, mode, new_money: amount, account_id: account });
          }}
        >
          Make plan
        </Button>
      </div>
      <p className={styles.note}>
        {ready ? '' : 'Set the targets of this view first. '}A list to read: nothing is sent
        anywhere. Whole units; each trade with the account&apos;s fee (Fees &amp; tax), each sale
        with its capital-gains tax on its first-in lots. Money never moves between accounts.
      </p>
      <Failed error={plan.error} />
      {plan.data !== undefined && (
        <PlanResult plan={plan.data} asked={plan.variables} named={named} />
      )}
    </section>
  );
}

function TradeRows({
  trades,
  named,
  reason = false,
}: {
  trades: readonly LedgerPlanTrade[];
  named: ReadonlyMap<number, string>;
  reason?: boolean;
}) {
  return (
    <tbody>
      {trades.map((t) => (
        <tr key={`${String(t.account_id)}-${t.symbol}-${t.side}`}>
          <td>{named.get(t.account_id)}</td>
          <td>{t.side === 'buy' ? 'Buy' : 'Sell'}</td>
          <th scope="row">{t.symbol}</th>
          <td className={styles.num}>{unitsText(t.units)}</td>
          <td className={styles.num}>{unitPrice(t.price, t.currency)}</td>
          <td className={styles.num}>{money(t.gross, t.currency)}</td>
          <td className={styles.num}>{money(t.fee, t.currency)}</td>
          {reason ? (
            <td>{datesIn(t.reason)}</td>
          ) : (
            <>
              <td className={styles.num}>{t.side === 'sell' ? money(t.taxable, 'ILS') : ''}</td>
              <td className={styles.num}>{t.side === 'sell' ? money(t.tax, 'ILS') : ''}</td>
            </>
          )}
        </tr>
      ))}
    </tbody>
  );
}

function TradeHead({ reason = false }: { reason?: boolean }) {
  return (
    <thead>
      <tr>
        <th scope="col">Account</th>
        <th scope="col">Side</th>
        <th scope="col">Symbol</th>
        <th scope="col" className={styles.num}>
          Units
        </th>
        <th scope="col" className={styles.num}>
          Price
        </th>
        <th scope="col" className={styles.num}>
          Amount
        </th>
        <th scope="col" className={styles.num}>
          Fee
        </th>
        {reason ? (
          <th scope="col">Why not</th>
        ) : (
          <>
            <th scope="col" className={styles.num}>
              Taxable
            </th>
            <th scope="col" className={styles.num}>
              Tax
            </th>
          </>
        )}
      </tr>
    </thead>
  );
}

function PlanResult({
  plan,
  asked,
  named,
}: {
  plan: LedgerPlan;
  asked: LedgerPlanIn;
  named: ReadonlyMap<number, string>;
}) {
  const within = useSettingsStore((s) => s.portfolio.warn_drift_pct);
  const before = new Map(plan.before.map((g) => [g.name, g]));
  return (
    <>
      <Warnings of={plan.warnings} />
      {plan.trades.length === 0 ? (
        <p className={styles.note}>{noTrade(plan, asked, within)}</p>
      ) : (
        <table className={planner.table} aria-label="Planned trades">
          <TradeHead />
          <TradeRows trades={plan.trades} named={named} />
        </table>
      )}
      {plan.conversions.map((c) => (
        <p key={`${String(c.account_id)}-${c.sell}`} className={styles.note}>
          {named.get(c.account_id)}: convert {money(c.amount, c.sell)} to {money(c.received, c.buy)}{' '}
          at the Bank of Israel&apos;s rate (the bank&apos;s spread is not counted).
        </p>
      ))}
      <p className={styles.note} aria-label="Plan cost">
        Fees {money(plan.fees, 'ILS')}, tax {money(plan.tax, 'ILS')}
        {plan.tax_by_account
          .filter((t) => t.tax > 0)
          .map((t) => ` (${named.get(t.account_id) ?? ''} ${money(t.tax, 'ILS')})`)
          .join('')}
        , total cost {money(plan.cost, 'ILS')}. A sale&apos;s tax is what it adds to this
        year&apos;s: your earlier sales and a carried loss are in it.
        {plan.tax < 0 && ' Below 0 it is what the losses save, not money to spend.'}
      </p>
      {plan.unfilled.map((u) => (
        <p key={u.group} className={styles.warning}>
          {u.group}: {money(u.missing, 'ILS')} below its target, and nothing that trades to buy.
        </p>
      ))}
      {plan.dropped.length > 0 && (
        <table className={planner.table} aria-label="Trades left out">
          <TradeHead reason />
          <TradeRows trades={plan.dropped} named={named} reason />
        </table>
      )}
      <table className={planner.table} aria-label="Weights after the plan">
        <thead>
          <tr>
            <th scope="col">Group</th>
            <th scope="col" className={styles.num}>
              Now
            </th>
            <th scope="col" className={styles.num}>
              After
            </th>
            <th scope="col" className={styles.num}>
              Target
            </th>
          </tr>
        </thead>
        <tbody>
          {plan.after.map((g) => (
            <tr key={g.name}>
              <th scope="row">{g.name}</th>
              <td className={styles.num}>{formatFraction(before.get(g.name)?.weight ?? 0)}</td>
              <td className={styles.num}>{formatFraction(g.weight)}</td>
              <td className={styles.num}>{formatFraction(g.target)}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </>
  );
}
