import panel from '../components/IndicatorSettingsPanel.module.css';
import { usePlannerStore, type DepositRuleForm } from '../store/plannerStore.ts';
import styles from './Planner.module.css';
import { PlannerNumber } from './PlannerNumber.tsx';
import { Card } from '../components/Card.tsx';

const KINDS: { value: DepositRuleForm['kind']; label: string }[] = [
  { value: 'as_typed', label: 'As typed' },
  { value: 'value_averaging', label: 'Value averaging: each deposit fills the gap to a path' },
  { value: 'dip', label: 'Buy the dip: the savings wait in cash for a fall' },
];

/** How the deposits are bought, and a glide path from today's weights (TY4, ADR 0205). */
export function PlannerDepositRule() {
  const rule = usePlannerStore((s) => s.form.rule);
  const assets = usePlannerStore((s) => s.form.assets);
  const yearly = usePlannerStore((s) => s.form.taxes.timing === 'yearly');
  const update = usePlannerStore((s) => s.update);
  const set = (changes: Partial<DepositRuleForm>) => {
    update({ rule: { ...rule, ...changes } });
  };
  const number = (
    key: 'returnPct' | 'mostTimes' | 'fallPct' | 'sharePct' | 'spreadPct' | 'interestTaxPct',
    label: string,
    bounds: { min?: number; max: number; step: number; unit?: string },
  ) => (
    <label>
      {label}
      <PlannerNumber
        label={label}
        value={rule[key]}
        {...bounds}
        onChange={(value) => {
          set({ [key]: value });
        }}
      />
    </label>
  );
  return (
    <Card title="Deposit rule" className={styles.section}>
      <div className={styles.grid}>
        <label className={styles.wide}>
          Each deposit is bought
          <select
            className={panel.control}
            value={rule.kind}
            onChange={(event) => {
              const kind = KINDS.find((k) => k.value === event.target.value)?.value;
              if (kind !== undefined) set({ kind });
            }}
          >
            {KINDS.map((k) => (
              <option key={k.value} value={k.value}>
                {k.label}
              </option>
            ))}
          </select>
        </label>
        {rule.kind === 'value_averaging' && (
          <>
            {number('returnPct', 'Path return % a year', {
              min: -49,
              max: 50,
              step: 0.5,
              unit: '%',
            })}
            <label className={panel.check}>
              <input
                type="checkbox"
                checked={rule.real}
                onChange={(event) => {
                  set({ real: event.target.checked });
                }}
              />
              Above the CPI (real)
            </label>
            {number('mostTimes', 'At most, times the typed amount', { max: 100, step: 0.5 })}
            <label className={panel.check}>
              <input
                type="checkbox"
                checked={yearly && rule.sell}
                disabled={!yearly}
                onChange={(event) => {
                  set({ sell: event.target.checked });
                }}
              />
              Sell above the path (with the tax by year)
            </label>
          </>
        )}
        {rule.kind === 'dip' && (
          <>
            {number('fallPct', 'Fall from the peak %', { max: 99, step: 1, unit: '%' })}
            {number('sharePct', 'Share of the cash that buys %', {
              min: 1,
              max: 100,
              step: 5,
              unit: '%',
            })}
            {number('spreadPct', 'Cash earns the BoI rate less % a year', {
              max: 20,
              step: 0.1,
              unit: '%',
            })}
            {number('interestTaxPct', 'Tax on the cash’s interest %', {
              max: 100,
              step: 1,
              unit: '%',
            })}
          </>
        )}
      </div>
      {rule.kind === 'value_averaging' && (
        <p className={styles.note}>
          The path is the typed deposits grown at its return. Each recurring deposit buys the gap
          between the path and the account, from 0 up to the most (0: no ceiling); one-off deposits
          are bought as typed.
        </p>
      )}
      {rule.kind === 'dip' && (
        <p className={styles.note}>
          A fall is the mix’s total return in shekels against its peak since its data begin, on the
          last close before each saving day. One-off deposits are bought as typed; the cash left on
          the sale day counts in the value.
        </p>
      )}
      <label className={panel.check}>
        <input
          type="checkbox"
          checked={rule.glide}
          onChange={(event) => {
            set({ glide: event.target.checked });
          }}
        />
        Glide to other weights by the sale day
      </label>
      {rule.glide && (
        <>
          <div className={styles.grid} role="group" aria-label="Weights on the sale day">
            {assets.map((asset, index) =>
              asset.symbol.trim() === '' ? null : (
                <label key={index}>
                  {`${asset.symbol}: weight on the sale day`}
                  <PlannerNumber
                    label={`${asset.symbol} weight on the sale day`}
                    value={asset.glide ?? asset.weight}
                    max={100_000}
                    onChange={(glide) => {
                      update({
                        assets: assets.map((a, i) => (i === index ? { ...a, glide } : a)),
                      });
                    }}
                  />
                </label>
              ),
            )}
          </div>
          <label className={panel.check}>
            <input
              type="checkbox"
              checked={rule.steps}
              onChange={(event) => {
                set({ steps: event.target.checked });
              }}
            />
            In yearly steps
          </label>
          <p className={styles.note}>
            Each deposit buys its day’s weights, moving from the mix’s to these; the yearly
            rebalance goes to its year’s.
          </p>
        </>
      )}
    </Card>
  );
}
