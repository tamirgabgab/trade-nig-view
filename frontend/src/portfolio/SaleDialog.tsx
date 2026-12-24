import { useState } from 'react';

import { errorText } from '../api/client.ts';
import {
  useLedgerAccounts,
  useLedgerHoldings,
  useLedgerSale,
  useLedgerTheses,
  useRuleCheck,
  type LedgerSale,
  type LedgerSaleTax,
} from '../api/ledger.ts';
import { Badge } from '../components/Badge.tsx';
import { format } from '../components/formatNumber.ts';
import { useDebounced } from '../components/lab/useDebounced.ts';
import { localToday } from '../components/lessonsView.ts';
import shell from '../components/ModalShell.module.css';
import { ModalShell } from '../components/ModalShell.tsx';
import { SegmentedControl } from '../components/SegmentedControl.tsx';
import { usePresence, type OverlayAttrs } from '../components/usePresence.ts';
import planner from '../planner/Planner.module.css';
import { useSettingsStore } from '../store/settingsStore.ts';
import { useUiStore, type SaleOf } from '../store/uiStore.ts';
import { holdingId, money, nearSale, sellable, sign, unitsText } from './ledgerView.ts';
import { NotComputed } from './NotComputed.tsx';
import styles from './Portfolio.module.css';
import { RulesBroken } from './RulesBroken.tsx';
import { thesisOf } from './rulesView.ts';
import { useTaxKey } from './useTaxKey.ts';

const ils = (v: number) => money(v, 'ILS');
/** A tax, or what a loss saves of it. */
const owed = (tax: number) => (tax < 0 ? `saves ${ils(-tax)}` : ils(tax));

/** The sale simulator (RM1, ADR 0218), over the Portfolio page or the chart. */
export function SaleDialog() {
  const of = useUiStore((s) => (s.modal === 'sale' ? s.sale : null));
  const { shown, attrs, key } = usePresence(of);
  if (shown === null) return null;
  return <SaleForm key={key} of={shown} attrs={attrs} />;
}

/**
 * A holding's sale tried out: units, or the shekels wanted after the fee and the tax, at the last
 * close or a typed price. It shows what stays this year and in January, the lots sold, and for a
 * net amount what the same money takes from every holding. Nothing is sold and nothing is saved.
 */
function SaleForm({ of, attrs }: { of: SaleOf; attrs: OverlayAttrs }) {
  const rows = sellable(useLedgerHoldings().data?.holdings).filter(
    (h) => h.chart_symbol === of.symbol,
  );
  const accounts = new Map((useLedgerAccounts().data ?? []).map((a) => [a.id, a.name]));
  const [picked, setPicked] = useState(of.row);
  const [by, setBy] = useState<'units' | 'net'>('units');
  // Untouched, the whole holding.
  const [units, setUnits] = useState<string | null>(null);
  const [net, setNet] = useState('');
  const [price, setPrice] = useState('');
  const held = rows.find((h) => holdingId(h) === picked) ?? rows[0];
  const amount = by === 'units' ? (units ?? String(held?.units ?? '')) : net;
  const ready =
    held !== undefined && Number(amount) > 0 && (price.trim() === '' || Number(price) > 0);
  const body = useDebounced(
    ready
      ? {
          account_id: held.account_id,
          symbol: held.symbol,
          [by]: Number(amount),
          price: price.trim() === '' ? null : Number(price),
        }
      : null,
  );
  const sale = useLedgerSale(body, useTaxKey());
  return (
    <ModalShell
      title={`Simulate a sale: ${of.symbol}`}
      attrs={attrs}
      className={styles.dialog}
      guide="guide-portfolio#simulating-a-sale"
      onClose={() => {
        useUiStore.getState().closeModal('sale');
      }}
    >
      <form
        className={styles.form}
        onSubmit={(event) => {
          event.preventDefault();
        }}
      >
        {rows.length > 1 && (
          <label className={`${styles.field} ${styles.wide}`}>
            Account
            <select
              className={shell.input}
              value={held === undefined ? '' : holdingId(held)}
              onChange={(e) => {
                setPicked(e.target.value);
                setUnits(null);
                setPrice(''); // it may be in the other currency
              }}
            >
              {rows.map((h) => (
                <option key={holdingId(h)} value={holdingId(h)}>
                  {accounts.get(h.account_id)} ({unitsText(h.units)} units)
                </option>
              ))}
            </select>
          </label>
        )}
        <div className={styles.wide}>
          <SegmentedControl
            label="Sell by"
            options={[
              { value: 'units', label: 'Units' },
              { value: 'net', label: 'Money I need' },
            ]}
            value={by}
            onChange={setBy}
          />
        </div>
        <label className={styles.field}>
          {by === 'units'
            ? `Units (of ${unitsText(held?.units ?? 0)})`
            : 'Needed after the fee and the tax (₪)'}
          <input
            className={shell.input}
            inputMode="decimal"
            value={amount}
            onChange={(e) => {
              (by === 'units' ? setUnits : setNet)(e.target.value);
            }}
          />
        </label>
        <label className={styles.field}>
          Price ({sign(held?.currency ?? 'ILS')}, empty: the last close)
          <input
            className={shell.input}
            inputMode="decimal"
            value={price}
            onChange={(e) => {
              setPrice(e.target.value);
            }}
          />
        </label>
        <div
          className={`${styles.wide} ${styles.preview}`}
          aria-live="polite"
          aria-busy={sale.isFetching}
        >
          {!ready ? (
            <p className={styles.note}>
              Type {by === 'units' ? 'the units' : 'the amount'} above 0.
            </p>
          ) : sale.error !== null ? (
            <p className={styles.error} role="alert">
              {errorText(sale.error)}
            </p>
          ) : sale.data === undefined ? (
            <p className={styles.note}>Computing…</p>
          ) : (
            <Result sale={sale.data} accounts={accounts} />
          )}
        </div>
      </form>
    </ModalShell>
  );
}

type Line = readonly [string, (t: LedgerSaleTax) => string];

/** What stays, today beside January; the tax not known (a lot with no shekel cost), neither is it. */
function WhatStays({ sale }: { sale: LedgerSale }) {
  const { now, january } = sale;
  if (now === null || january === null) {
    return (
      <p className={styles.note}>
        Proceeds {ils(sale.gross_ils)}, fee {ils(sale.fee_ils)}. The tax is not known, so what stays
        is not either.
      </p>
    );
  }
  const years = [now, january];
  // The tax's parts, when it has more than the gains' own.
  const parts: readonly (readonly [string, (t: LedgerSaleTax) => number])[] = [
    ['Of it, on the gains', (t) => t.gains],
    ['Of it, dividend tax no longer returned', (t) => t.dividends],
    ['Of it, the surtax', (t) => t.surtax ?? 0],
  ];
  const split = years.some((t) => t.dividends !== 0 || (t.surtax ?? 0) !== 0);
  const used = parts.filter(([, part]) => split && years.some((t) => part(t) !== 0));
  const counted = sale.bought_back !== 'exclude';
  const near = nearSale(sale.bought_back_days);
  const risk: Line[] = counted
    ? [
        [`Loss at risk: bought again ${near}`, (t) => ils(t.at_risk)],
        ['Tax it adds if that loss is refused', (t) => owed(t.tax_without)],
      ]
    : [[`Loss not counted: bought again ${near}`, (t) => ils(t.at_risk)]];
  const lines: readonly Line[] = [
    ['Proceeds', () => ils(sale.gross_ils)],
    ['Fee', () => ils(sale.fee_ils)],
    ['Tax it adds', (t) => owed(t.tax)],
    ...used.map(([label, part]) => [label, (t: LedgerSaleTax) => owed(part(t))] as const),
    ...(years.some((t) => t.at_risk > 0) ? risk : []),
    ['What stays', (t) => ils(t.net)],
    ['Loss left to carry on', (t) => ils(t.carried_out)],
  ];
  const more = january.net - now.net;
  return (
    <>
      {sale.short > 0 && (
        <p className={styles.warning}>
          Selling all of it leaves {ils(now.net)}: {ils(sale.short)} short.
        </p>
      )}
      <table className={planner.table} aria-label="What stays">
        <thead>
          <tr>
            <td />
            <th scope="col" className={styles.num}>
              Today ({now.year})
            </th>
            <th scope="col" className={styles.num}>
              January {january.year}
            </th>
          </tr>
        </thead>
        <tbody>
          {lines.map(([label, text]) => (
            <tr key={label}>
              <th scope="row">{label}</th>
              {years.map((t) => (
                <td key={t.year} className={styles.num}>
                  {label === 'What stays' ? <strong>{text(t)}</strong> : text(t)}
                </td>
              ))}
            </tr>
          ))}
        </tbody>
      </table>
      <p className={styles.note}>
        {sale.exempt
          ? 'This account pays no capital-gains tax (Fees & tax).'
          : `The tax is what this sale adds to the year’s, with your other sales and the carried loss in it${
              years.some((t) => t.tax < 0) ? '; what a loss saves is not in what stays' : ''
            }.`}{' '}
        {Math.abs(more) >= 0.005 &&
          `In January the same sale leaves ${ils(Math.abs(more))} ${more > 0 ? 'more' : 'less'}. `}
        January is at the same price, dollar rate and index, with this year’s unused loss.
      </p>
      {!sale.exempt && (
        <p className={styles.note}>
          {sale.lots.some((lot) => (lot.taxable ?? 0) < 0) &&
            sale.bought_back !== 'count' &&
            `Buying ${sale.symbol} again ${near} ${
              counted ? 'puts its loss at risk' : 'leaves its loss out'
            } too. `}
          {sale.late &&
            'A sale today may settle only in January: ask your bank which year it reports it in.'}
        </p>
      )}
    </>
  );
}

/** What the user wrote of the symbol, and their rules selling it today breaks (RM9). */
function OwnWords({ sale }: { sale: LedgerSale }) {
  const theses = useLedgerTheses(useSettingsStore((s) => s.portfolio.thesis_months)).data;
  const [thesis] = thesisOf(theses, sale.symbol);
  const broken = useRuleCheck({
    account_id: sale.account_id,
    kind: 'sell',
    day: localToday(),
    currency: sale.currency,
    symbol: sale.symbol,
    units: sale.units,
    amount: sale.gross,
    fee: sale.fee,
    tax: 0,
    note: '',
  });
  return (
    <>
      {thesis !== undefined && (
        <p className={styles.note} aria-label="Your thesis" dir="auto">
          You bought {sale.symbol} because: {thesis.why}
          {thesis.sell_when !== '' && (
            <>
              <br />
              You wrote that this would make you sell: {thesis.sell_when}
            </>
          )}
        </p>
      )}
      <RulesBroken broken={broken} />
    </>
  );
}

function Result({ sale, accounts }: { sale: LedgerSale; accounts: ReadonlyMap<number, string> }) {
  return (
    <>
      <OwnWords sale={sale} />
      <p className={styles.note} aria-label="The sale">
        {unitsText(sale.units)} of {unitsText(sale.held)} units at{' '}
        {money(sale.price, sale.currency)}
        {sale.price_day !== null && ` (the close of ${sale.price_day})`}{' '}
        <Badge tone="warning">Estimated</Badge>
      </p>
      {sale.warnings.map((w) => (
        <p key={w} className={styles.warning}>
          {w}
        </p>
      ))}
      <WhatStays sale={sale} />
      <details>
        <summary className={styles.note}>
          Lots sold, first in first out ({format(sale.lots.length, 'count')})
        </summary>
        <table className={planner.table} aria-label="Lots sold">
          <thead>
            <tr>
              <th scope="col">Bought</th>
              <th scope="col" className={styles.num}>
                Units
              </th>
              <th scope="col" className={styles.num}>
                Cost
              </th>
              <th scope="col" className={styles.num}>
                Proceeds less the fee
              </th>
              <th scope="col" className={styles.num}>
                Taxable (₪)
              </th>
            </tr>
          </thead>
          <tbody>
            {sale.lots.map((lot, i) => (
              <tr key={`${lot.buy_day}-${String(i)}`}>
                <th scope="row">{lot.buy_day}</th>
                <td className={styles.num}>{unitsText(lot.units)}</td>
                <td className={styles.num}>{money(lot.cost, sale.currency)}</td>
                <td className={styles.num}>{money(lot.proceeds, sale.currency)}</td>
                <td className={styles.num}>{money(lot.taxable, 'ILS')}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </details>
      {sale.others.length > 1 && (
        <>
          <h3 className={styles.heading}>The same money from each holding</h3>
          <table className={planner.table} aria-label="The same money from each holding">
            <thead>
              <tr>
                <th scope="col">Account</th>
                <th scope="col">Symbol</th>
                <th scope="col" className={styles.num}>
                  Units
                </th>
                <th scope="col" className={styles.num}>
                  Fee
                </th>
                <th scope="col" className={styles.num}>
                  Tax it adds
                </th>
                <th scope="col" className={styles.num}>
                  What stays
                </th>
              </tr>
            </thead>
            <tbody>
              {sale.others.map((o) => (
                <tr key={`${String(o.account_id)}-${o.symbol}`}>
                  <td>{accounts.get(o.account_id)}</td>
                  <th scope="row">{o.symbol}</th>
                  <td className={styles.num}>{unitsText(o.units)}</td>
                  <td className={styles.num}>{ils(o.fee_ils)}</td>
                  <td className={styles.num}>{owed(o.tax)}</td>
                  <td className={styles.num}>
                    {ils(o.net)}
                    {o.short > 0 && ` (${ils(o.short)} short)`}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
          <p className={styles.note}>
            Each alone, in the ledger’s order: a list to read, not a recommendation.
          </p>
        </>
      )}
      <NotComputed items={sale.not_modelled} />
      <p className={styles.note}>Nothing is sold and nothing is saved. Not tax advice.</p>
    </>
  );
}
