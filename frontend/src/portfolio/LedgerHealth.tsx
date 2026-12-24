import { useLedgerHealth, type LedgerAccount, type LedgerIssue } from '../api/ledger.ts';
import { Button } from '../components/Button.tsx';
import { formatDay } from '../components/calendar.ts';
import { format, plural } from '../components/formatNumber.ts';
import { useChartStore } from '../store/chartStore.ts';
import { useSettingsStore } from '../store/settingsStore.ts';
import { useUiStore } from '../store/uiStore.ts';
import { SHARES_ID, sign } from './ledgerView.ts';
import { Failed } from './Failed.tsx';
import styles from './Portfolio.module.css';
import type { TransactionSeed } from './TransactionDialog.tsx';

/** What the page opens to fix an issue: the symbol's prices, or a transaction to add. */
export type Fix = { prices: string; currency: 'ILS' | 'USD' } | TransactionSeed;

/** An issue in words, and its fix: the button's label and what it opens. */
function described(
  i: LedgerIssue,
  account: string,
  onFix: (fix: Fix) => void,
): [text: string, label: string, fix: () => void] {
  const symbol = i.symbol ?? '';
  const day = i.day === null ? '' : formatDay(i.day);
  const currency = i.currency ?? 'ILS';
  const prices = () => {
    onFix({ prices: symbol, currency });
  };
  const add = (seed: Partial<TransactionSeed>) => () => {
    onFix({ account_id: i.account_id ?? 0, currency, ...seed });
  };
  switch (i.kind) {
    case 'no_price':
      return [`${symbol} has no price: it counts at its cost.`, 'Type a price', prices];
    case 'typed_price':
      return [`The price you typed for ${symbol} is of ${day}.`, 'Type a price', prices];
    case 'stale_price':
      return [
        `${symbol}’s last close is of ${day}.`,
        'Open data quality',
        () => {
          useChartStore.getState().setSymbol(symbol);
          useUiStore.getState().setView('chart');
          useUiStore.getState().openSidebar('quality');
        },
      ];
    case 'split':
      return [
        `Yahoo has a split of ${symbol}, ${format(i.ratio, 'ratio')} for 1 on ${day}, that ${account} does not.`,
        'Add split',
        add({ kind: 'split', symbol, day: i.day ?? '', ratio: i.ratio ?? 1 }),
      ];
    case 'award_split':
      return [
        `Yahoo has a split of ${symbol}, ${format(i.ratio, 'ratio')} for 1 on ${day}, that your employer’s shares may not count.`,
        'Show the shares',
        () => {
          document.getElementById(SHARES_ID)?.scrollIntoView({ block: 'start' });
        },
      ];
    case 'cash':
      return [
        `${account}’s ${sign(currency)} cash is below 0: a deposit or a conversion is missing.`,
        'Add deposit',
        add({ kind: 'deposit' }),
      ];
    case 'balance':
      return [`${account}’s last balance is of ${day}.`, 'Add balance', add({ kind: 'balance' })];
  }
}

/**
 * The ledger's health (RM4, ADR 0228): what in it makes the other numbers wrong, each with the
 * way to fix it. The splits are Yahoo's as the last daily check read them. One line that opens
 * (QW4): how many things there are to fix.
 */
export function LedgerHealth({
  accounts,
  onFix,
}: {
  accounts: ReadonlyMap<number, LedgerAccount>;
  onFix: (fix: Fix) => void;
}) {
  const query = useLedgerHealth(useSettingsStore((s) => s.portfolio.typed_days));
  const data = query.data;
  const count = data?.issues.length ?? 0;
  return (
    <section className={styles.section} aria-label="Ledger health" aria-busy={query.isFetching}>
      <Failed error={query.error} />
      {(data !== undefined || query.error === null) && (
        <details>
          <summary className={styles.fold} data-warn={count > 0 ? '' : undefined}>
            Ledger health:{' '}
            {data === undefined
              ? 'checking…'
              : count === 0
                ? 'nothing to fix'
                : `${plural(count, 'thing')} to fix`}
          </summary>
          {data !== undefined && (
            <>
              <p className={styles.note}>
                {data.checked === null
                  ? 'Splits are read from Yahoo by the daily check, which has not run yet.'
                  : `Splits as Yahoo had them at the check of ${formatDay(data.checked)}.`}
              </p>
              <ul className={styles.list}>
                {data.issues.map((i) => {
                  const account = accounts.get(i.account_id ?? 0)?.name ?? '';
                  const [text, label, fix] = described(i, account, onFix);
                  return (
                    <li key={[i.kind, i.account_id, i.symbol, i.currency, i.day].join('|')}>
                      {text}{' '}
                      <Button
                        size="sm"
                        aria-label={`${label}: ${i.symbol ?? account}`}
                        onClick={fix}
                      >
                        {label}
                      </Button>
                    </li>
                  );
                })}
              </ul>
            </>
          )}
        </details>
      )}
    </section>
  );
}
