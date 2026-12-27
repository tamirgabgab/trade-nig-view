import { useState } from 'react';

import type { HindsightAction, HindsightResult, HindsightStockRow } from '../../api/hindsight.ts';
import { datesIn, formatDay } from '../../components/calendar.ts';
import { format } from '../../components/formatNumber.ts';
import panel from '../../components/IndicatorSettingsPanel.module.css';
import { PlannerCards } from '../PlannerCards.tsx';
import { sum } from '../plannerColumns.ts';
import {
  cardShekels,
  fx,
  fxSourceNote,
  percent,
  plainPercent,
  price,
  shekels,
  signedShekels,
} from '../plannerFormat.ts';
import { PlannerHeading } from '../PlannerHeading.tsx';
import { PlannerSelect } from '../PlannerSelect.tsx';
import { PlannerStory } from '../PlannerStory.tsx';
import { PlannerTable, type PlannerColumn } from '../PlannerTable.tsx';
import { WaterfallChart } from '../WaterfallChart.tsx';
import styles from '../Planner.module.css';
import own from './Hindsight.module.css';
import {
  certainty,
  FILE_FIELDS,
  fileRow,
  held,
  hindsightStory,
  MEASURES,
  shown,
  wayRows,
  what,
  type Kinds,
  type Measure,
} from './hindsightRows.ts';

const KINDS: readonly (readonly [Kinds, string])[] = [
  ['all', 'Everything'],
  ['deposits', 'Deposits'],
  ['buys', 'Purchases'],
  ['sales', 'Sales'],
  ['cash', 'Cash'],
];
const STOCK_FIELDS = [
  'name', 'purchases', 'days_held', 'price', 'dollar', 'income', 'costs', 'taxes', 'total',
] as const; // prettier-ignore

const gain = (value: number) => (
  <span className={value < 0 ? styles.bad : undefined}>{signedShekels(value)}</span>
);
const cost = (value: number) => (value === 0 ? '' : shekels(value));

const ACTIONS: PlannerColumn<HindsightAction>[] = [
  ['Date', (a) => formatDay(a.date)],
  ['What', what, (rows) => `${format(rows.length, 'count')} rows`],
  ['Stock', (a) => a.symbols.join(', ')],
  ['Units', (a) => (a.units == null ? '' : format(a.units, 'quantity'))],
  ['Price', (a) => (a.price == null ? '' : price(a.price))],
  ['₪/$', (a) => (a.rate == null ? '' : fx(a.rate))],
  ['Amount', (a) => (a.amount == null ? '' : shekels(a.amount))],
  ['Costs', (a) => cost(a.costs), (rows) => shekels(sum(rows, (a) => a.costs))],
  ['Tax', (a) => cost(a.tax), (rows) => shekels(sum(rows, (a) => a.tax))],
  [
    'Net profit',
    (a) => (a.profit == null ? '' : gain(a.profit)),
    (rows) => gain(sum(rows, (a) => a.profit ?? 0)),
  ],
  ['Cash after', (a) => shekels(a.cash), (rows) => shekels(rows.at(-1)?.cash)],
  ['Net after', (a) => shekels(a.net), (rows) => shekels(rows.at(-1)?.net)],
  [
    'Best stock meanwhile',
    (a) =>
      a.instead == null
        ? ''
        : `${a.instead.symbol} ${format(a.instead.change, 'fraction', { signed: true })} by ${formatDay(a.instead.until)}`,
  ],
];

/** A run's answer (MX3a): the sum and how sure it is, the way to it from the deposits, the final
 *  numbers beside an equal split and the S&P 500, what each stock made and what was done by date. */
export function HindsightResults({ result }: { result: HindsightResult }) {
  const { route, even, index } = result;
  const rate = result.usd_ils_last;
  const card = (value: number) => cardShekels(value, rate);
  const best = index === null ? null : route.final - index.final;
  const columns: PlannerColumn<Measure>[] = [
    ['Measure', (m) => <span title={m.note}>{m.label}</span>],
    ['Best route', (m) => m.text(route)],
    ['Equal split', (m) => m.text(even)],
    ...(index === null
      ? []
      : [['S&P 500', (m: Measure) => m.text(index)] satisfies PlannerColumn<Measure>]),
  ];
  const profit = route.profit;
  const stocks: PlannerColumn<HindsightStockRow>[] = [
    ['Stock', (s) => s.name],
    ['Bought', (s) => (s.kind === 'stock' ? format(s.purchases, 'count') : '')],
    ['Held', (s) => (s.kind === 'stock' ? held(s.days_held) : '')],
    ['Prices', (s) => (s.kind === 'stock' ? gain(s.price) : '')],
    ['The dollar', (s) => (s.kind === 'stock' ? gain(s.dollar) : '')],
    ['Dividends or interest', (s) => gain(s.income)],
    ['Costs', (s) => gain(s.costs)],
    ['Taxes', (s) => gain(s.taxes)],
    ['Net', (s) => gain(s.total)],
    ['Of the profit', (s) => (profit > 0 ? plainPercent(s.total / profit) : '—')],
  ];
  return (
    <>
      <PlannerStory
        tab="hindsight"
        sentence={hindsightStory(result.first, result.end, route)}
        warnings={result.warnings}
        assumptions={result.assumptions}
      />
      <PlannerCards
        cards={[
          [
            'Final sum, net',
            card(route.final),
            fxSourceNote(result.fx_source, rate),
            `${card(route.profit)} of it profit`,
          ],
          [
            'Yearly return, net',
            percent(route.yearly),
            'The one fixed yearly return that leaves the same sum on the same deposits',
            `${percent(route.yearly_real)} real`,
          ],
          ['Above an equal split', card(route.final - even.final)],
          ...(best === null
            ? []
            : ([['Above the S&P 500', card(best)]] satisfies [string, string][])),
        ]}
      />
      <p className={styles.note} role="note">
        <strong>{certainty(result.exact, result.bound, route.final)}</strong> Computed with prices
        nobody knew: a ceiling, not a forecast.
      </p>
      <WaterfallChart
        rows={wayRows(result.steps, route)}
        names={['Best route']}
        title="From the deposits to the final sum"
        label="From the deposits to the final sum"
        money={shekels}
        signedMoney={signedShekels}
        written
      />
      <h2 className={styles.heading}>The final numbers</h2>
      <p className={styles.note}>
        On the same deposits, costs and tax. Equal split: every deposit is split evenly between the
        stocks and held. S&P 500: every deposit in {result.index_symbol}, held. Both buy on each
        deposit’s own day, so they can pass a route whose deposits wait long for a decision.
      </p>
      <PlannerTable label="The final numbers" columns={columns} rows={MEASURES} />
      <PlannerHeading csv="hindsight stocks" rows={result.stocks} fields={STOCK_FIELDS}>
        What each stock made
      </PlannerHeading>
      <PlannerTable label="What each stock made" columns={stocks} rows={result.stocks} />
      <Actions result={result} />
    </>
  );
}

/** What was done, by date, with its filters and its file. */
function Actions({ result }: { result: HindsightResult }) {
  const [kinds, setKinds] = useState<Kinds>('all');
  const [picked, setName] = useState('');
  const [kept, setKept] = useState(false);
  const names = [...new Set(result.actions.flatMap((a) => a.symbols))].sort();
  // Another run may not hold the stock picked.
  const name = names.includes(picked) ? picked : '';
  const rows = shown(result.actions, { kinds, name, kept });
  const still = result.actions.some((a) => a.kind === 'kept');
  return (
    <>
      <PlannerHeading csv="hindsight actions" rows={rows.map(fileRow)} fields={FILE_FIELDS}>
        What was done, by date
      </PlannerHeading>
      <div className={own.filters}>
        <PlannerSelect label="Show" value={kinds} options={KINDS} onChange={setKinds} />
        <PlannerSelect
          label="Of"
          value={name}
          options={[['', 'Every stock'], ...names.map((n) => [n, n] as const)]}
          onChange={setName}
        />
        {still && (
          <label className={panel.check}>
            <input
              type="checkbox"
              checked={kept}
              onChange={(event) => {
                setKept(event.target.checked);
              }}
            />
            Decisions that changed nothing
          </label>
        )}
      </div>
      {rows.length === 0 ? (
        <p className={styles.note}>Nothing of this kind was done.</p>
      ) : (
        <PlannerTable
          label="What was done, by date"
          columns={ACTIONS}
          rows={rows}
          scroll
          dayOf={(a) => a.date}
          yearNote={datesIn(
            'A row a year, which opens: its costs, tax and net profit, and what was left on its last row.',
          )}
        />
      )}
    </>
  );
}
