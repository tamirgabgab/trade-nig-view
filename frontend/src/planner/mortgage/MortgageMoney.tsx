import { useLedgerAccounts, useLedgerHoldings } from '../../api/ledger.ts';
import { Card } from '../../components/Card.tsx';
import panel from '../../components/IndicatorSettingsPanel.module.css';
import { holdingId, sellable, sign } from '../../portfolio/ledgerView.ts';
import { useMortgageStore } from '../../store/mortgageStore.ts';
import styles from '../Planner.module.css';
import { PlannerField } from '../PlannerField.tsx';
import { PlannerSelect } from '../PlannerSelect.tsx';

const FROM = [
  ['new', 'New money, not invested yet'],
  ['holding', 'A sale of one of my holdings'],
] as const;

/** Where the money comes from: a holding's is counted after its sale's fee and tax. */
export function MortgageMoney() {
  const { money, holding, ownPrice, price } = useMortgageStore((s) => s.form);
  const update = useMortgageStore((s) => s.update);
  const rows = sellable(useLedgerHoldings().data?.holdings);
  const accounts = new Map((useLedgerAccounts().data ?? []).map((a) => [a.id, a.name]));
  const id = holding === null ? '' : holdingId({ account_id: holding.account, ...holding });
  const held = rows.find((h) => holdingId(h) === id);
  return (
    <Card title="The money" className={styles.section}>
      <div className={styles.grid}>
        <PlannerSelect
          className={styles.wide}
          label="It comes from"
          value={money}
          options={FROM}
          onChange={(from) => {
            update({ money: from });
          }}
        />
        {money === 'holding' && rows.length > 0 && (
          <>
            <PlannerSelect
              className={styles.wide}
              label="Holding"
              value={held === undefined ? '' : id}
              options={[
                ...(held === undefined ? [['', 'Pick one'] as const] : []),
                ...rows.map((h) => {
                  const account = accounts.get(h.account_id);
                  const name = account === undefined ? h.symbol : `${h.symbol}, ${account}`;
                  return [holdingId(h), name] as const;
                }),
              ]}
              onChange={(next) => {
                const h = rows.find((row) => holdingId(row) === next);
                if (h === undefined) return;
                // Another holding has another price.
                update({ holding: { account: h.account_id, symbol: h.symbol }, ownPrice: false });
              }}
            />
            <label className={panel.check}>
              <input
                type="checkbox"
                checked={!ownPrice}
                onChange={(event) => {
                  update({ ownPrice: !event.target.checked });
                }}
              />
              Sold at the last close
            </label>
            <PlannerField
              label="Price"
              unit={held === undefined ? undefined : sign(held.currency)}
              value={price}
              min={0.0001}
              max={1e12}
              step={0.01}
              disabled={!ownPrice}
              onChange={(next) => {
                update({ price: next });
              }}
            />
          </>
        )}
      </div>
      {money === 'holding' && (
        <p className={styles.note}>
          {rows.length === 0
            ? 'The ledger has no holding to sell: add one in Portfolio.'
            : 'The units that leave the repayment and its fee after the sale’s fee and tax, against the same units kept. Nothing is sold.'}
        </p>
      )}
    </Card>
  );
}
