import { X } from 'lucide-react';
import { useState } from 'react';

import { useHindsightLists } from '../../api/hindsight.ts';
import { useSymbols } from '../../api/market.ts';
import { useShownWatchlists } from '../../api/watchlists.ts';
import { Button } from '../../components/Button.tsx';
import { Card } from '../../components/Card.tsx';
import { format } from '../../components/formatNumber.ts';
import panel from '../../components/IndicatorSettingsPanel.module.css';
import {
  MOST_STOCKS,
  TYPED_STOCKS,
  useHindsightStore,
  type HindsightStock,
} from '../../store/hindsightStore.ts';
import styles from '../Planner.module.css';
import { percent } from '../plannerFormat.ts';
import own from './Hindsight.module.css';
import { HindsightPicker } from './HindsightPicker.tsx';

/** As many as the free price source gives in a minute (`YahooProvider`: 2 a second). */
const STOCKS_A_MINUTE = 100;

/** What was copied from Market with the stock, said beside its name: nothing is hidden. */
function terms(stock: HindsightStock): string {
  const parts = [
    ...(stock.dividendYield > 0 ? [`yield ${percent(stock.dividendYield / 100)}`] : []),
    ...(stock.withheld > 0 ? [`${percent(stock.withheld / 100)} withheld abroad`] : []),
  ];
  return parts.length === 0 ? '' : ` (${parts.join(', ')})`;
}

/** The stocks and ETFs one could have chosen from: typed, a whole list or group at once (MX3a), or
 *  picked by name from an index (MX7). */
export function HindsightStocks() {
  const stocks = useHindsightStore((s) => s.form.stocks);
  const update = useHindsightStore((s) => s.update);
  const [typed, setTyped] = useState('');
  const [left, setLeft] = useState(0);
  const lists = useShownWatchlists() ?? [];
  const universe = useSymbols().data ?? [];
  // An index has a day it was read on; the other lists are the groups below.
  const indexes = useHindsightLists().data?.filter((l) => l.as_of !== null) ?? [];
  const groups = [...new Set(universe.map((s) => s.group))].filter((g) => g !== '');
  const add = (symbols: readonly string[]) => {
    const have = new Set(stocks.map((s) => s.symbol));
    const wanted = [...new Set(symbols.map((s) => s.trim().toUpperCase()))].filter(
      (s) => s !== '' && !have.has(s),
    );
    const room = MOST_STOCKS - stocks.length;
    setLeft(Math.max(wanted.length - room, 0));
    update({
      stocks: [
        ...stocks,
        ...wanted.slice(0, room).map((symbol) => ({
          symbol,
          // A Tel Aviv ticker is priced in shekels (the backend treats it so too).
          currency: symbol.endsWith('.TA') ? ('ILS' as const) : ('USD' as const),
          dividendYield: 0,
          withheld: 0,
        })),
      ],
    });
  };
  const addTyped = () => {
    add(typed.split(/[\s,;]+/));
    setTyped('');
  };
  return (
    <Card title="Stocks and ETFs" className={styles.section}>
      <div className={own.add}>
        <input
          className={panel.control}
          aria-label="Tickers to add"
          placeholder="e.g. AAPL, SPY, TEVA.TA"
          spellCheck={false}
          maxLength={2000}
          value={typed}
          onChange={(event) => {
            setTyped(event.target.value);
          }}
          onKeyDown={(event) => {
            // Enter adds what is typed; Ctrl+Enter runs, as in every field.
            if (event.key !== 'Enter' || event.ctrlKey || typed.trim() === '') return;
            event.preventDefault();
            addTyped();
          }}
        />
        <Button disabled={typed.trim() === ''} onClick={addTyped}>
          Add stocks
        </Button>
      </div>
      <label className={styles.inline}>
        Add a whole list
        <select
          className={panel.control}
          aria-label="Add a whole list"
          value=""
          onChange={(event) => {
            const [kind, name = ''] = event.target.value.split(/:(.*)/s);
            const members =
              kind === 'list'
                ? lists.find((l) => l.name === name)?.sections.flatMap((s) => s.symbols)
                : (kind === 'index'
                    ? indexes.find((l) => l.name === name)?.members
                    : universe.filter((s) => s.group === name)
                  )?.map((s) => s.symbol);
            add(members ?? []);
          }}
        >
          <option value="">Choose an index, a watchlist, holdings or a group</option>
          <optgroup label="Every stock of an index, as it is today">
            {indexes.map((list) => (
              <option key={list.name} value={`index:${list.name}`}>
                {list.name} ({format(list.members.length, 'count')})
              </option>
            ))}
          </optgroup>
          <optgroup label="Watchlists and holdings">
            {lists.map((list) => (
              <option key={list.name} value={`list:${list.name}`}>
                {list.name}
              </option>
            ))}
          </optgroup>
          <optgroup label="Groups">
            {groups.map((group) => (
              <option key={group} value={`group:${group}`}>
                {group}
              </option>
            ))}
          </optgroup>
        </select>
      </label>
      <HindsightPicker
        picked={stocks.map((s) => s.symbol)}
        onAdd={add}
        onRemove={(symbol) => {
          setLeft(0);
          update({ stocks: stocks.filter((s) => s.symbol !== symbol) });
        }}
      />
      {stocks.length === 0 ? (
        <p className={styles.note}>No stock yet: add the ones to choose from.</p>
      ) : (
        <>
          <ul className={own.chips} aria-label="The stocks to choose from">
            {stocks.map((stock) => (
              <li key={stock.symbol}>
                {stock.symbol}
                {terms(stock)}
                <button
                  type="button"
                  className={styles.remove}
                  aria-label={`Remove ${stock.symbol}`}
                  onClick={() => {
                    setLeft(0);
                    update({ stocks: stocks.filter((s) => s !== stock) });
                  }}
                >
                  <X size={14} aria-hidden="true" />
                </button>
              </li>
            ))}
          </ul>
          <p className={styles.note}>
            {format(stocks.length, 'count')} of at most {format(MOST_STOCKS, 'count')}.
            {left > 0 && ` ${format(left, 'count')} more did not fit.`}{' '}
            <Button
              size="sm"
              onClick={() => {
                setLeft(0);
                update({ stocks: [] });
              }}
            >
              Clear the stocks
            </Button>
          </p>
          {stocks.length > TYPED_STOCKS && (
            <p className={styles.note}>
              The first run of a day reads the prices of all of them, about{' '}
              {format(Math.ceil(stocks.length / STOCKS_A_MINUTE), 'count')} minutes. A stock with no
              prices is left out, and the run says which.
            </p>
          )}
        </>
      )}
    </Card>
  );
}
