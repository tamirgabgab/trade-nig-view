import { useId, type ReactNode } from 'react';

import { Button } from '../../components/Button.tsx';
import panel from '../../components/IndicatorSettingsPanel.module.css';
import {
  MANY_STOCKS,
  rangeOf,
  sharesOf,
  useHindsightStore,
  type HindsightLimits as Limits,
  type HindsightStock,
  type Keep,
  type Split,
} from '../../store/hindsightStore.ts';
import styles from '../Planner.module.css';
import { PlannerField } from '../PlannerField.tsx';
import { PlannerFold } from '../PlannerFold.tsx';
import { PlannerNumber } from '../PlannerNumber.tsx';
import { percent } from '../plannerFormat.ts';
import { PlannerSelect } from '../PlannerSelect.tsx';
import own from './Hindsight.module.css';
import { blocked, limitOf, limitsOn, limitsText, type Limit } from './hindsightClashes.ts';

const SPLITS: readonly (readonly [Split, string])[] = [
  ['one', 'All of it in the best stock'],
  ['range', 'Each stock within a range'],
  ['fixed', 'My own weights'],
  ['best', 'The best fixed weights'],
];
const RANGE_KEEPS: readonly (readonly [Keep, string])[] = [
  ['money', 'Of each purchase: nothing is sold for it'],
  ['always', 'Of the whole account, on every switch day'],
];
const KEEPS: readonly (readonly [Keep, string])[] = [
  ['money', 'With new money only: nothing is sold'],
  ['always', 'On every switch day, by selling and buying'],
  ['band', 'On a switch day, when a weight is off by too much'],
  ['purchase', 'At each purchase only: then every stock drifts'],
];

/** What the choice is held to (MX4, ADR 0283). A limit that cannot be used with the others is
 *  disabled, with the reason and what to change under it. */
export function HindsightLimits() {
  const form = useHindsightStore((s) => s.form);
  const update = useHindsightStore((s) => s.update);
  const { limits, stocks } = form;
  const set = (changes: Partial<Limits>) => {
    update({ limits: { ...limits, ...changes } });
  };
  const text = limitsText(form);
  const { split, keep } = limits;
  const ranged = split === 'range' || split === 'best';
  /** Few stocks are chosen among all, so none may have to be in. */
  const leastOff = split === 'range' ? blocked(form, 'least') : null;
  const room = stocks.reduce((sum, s) => sum + rangeOf(s, limits).most, 0);
  const cannot = (next: Split, by: Keep) => {
    const limit = limitOf(next, by);
    return limit === null ? null : blocked(form, limit);
  };
  /** The way a split would be kept: a range has two of them, and the one of the whole account may
   *  not go with the other limits. */
  const keptBy = (next: Split): Keep =>
    next !== 'range' || (keep === 'always' && cannot('range', 'always') === null) ? keep : 'money';
  const splitOff = SPLITS.map(([next]) => cannot(next, keptBy(next))).find((why) => why !== null);
  const keepOff = split === 'range' ? cannot('range', 'always') : null;
  return (
    <PlannerFold title="Limits" state={text === '' ? 'none' : text} initiallyOpen={false}>
      <div className={styles.grid}>
        <Blockable className={styles.wide} why={splitOff ?? null}>
          <PlannerSelect
            label="How the money is split"
            value={split}
            options={SPLITS}
            off={(next) => cannot(next, keptBy(next)) !== null}
            onChange={(next) => {
              set({ split: next, keep: keptBy(next) });
            }}
          />
        </Blockable>
        {ranged && (
          <>
            <Blockable why={leastOff}>
              <PlannerField
                label="Each stock at least %"
                unit="%"
                value={limits.leastShare}
                max={100}
                disabled={leastOff !== null && limits.leastShare === 0}
                onChange={(leastShare) => {
                  set({ leastShare });
                }}
              />
            </Blockable>
            <PlannerField
              label="Each stock at most %"
              unit="%"
              value={limits.mostShare}
              max={100}
              onChange={(mostShare) => {
                set({ mostShare });
              }}
            />
          </>
        )}
        {split !== 'one' && (
          <Blockable className={styles.wide} why={keepOff}>
            <PlannerSelect
              label={split === 'range' ? 'The range is' : 'The weights are kept'}
              value={keep}
              options={split === 'range' ? RANGE_KEEPS : KEEPS}
              off={(next) => next === 'always' && keepOff !== null}
              onChange={(next) => {
                set({ keep: next });
              }}
            />
          </Blockable>
        )}
        {(split === 'fixed' || split === 'best') && keep === 'band' && (
          <PlannerField
            label="Off by more than, % of the account"
            unit="%"
            value={limits.band}
            max={100}
            onChange={(band) => {
              set({ band });
            }}
          />
        )}
      </div>
      {ranged && stocks.length > 0 && room < 100 && (
        <p className={styles.note}>
          At most {percent(room / 100)} can be in stocks: the rest stays in cash.
        </p>
      )}
      {split !== 'one' && stocks.length > 0 && stocks.length <= MANY_STOCKS && (
        <Shares ranged={ranged} noLeast={leastOff !== null} />
      )}
      <div className={styles.grid}>
        <Limited limit="switches" className={styles.wide}>
          {(off) => (
            <label className={panel.check}>
              <input
                type="checkbox"
                checked={limits.capped}
                disabled={off}
                onChange={(event) => {
                  set({ capped: event.target.checked });
                }}
              />
              Limit the switches
            </label>
          )}
        </Limited>
        {limits.capped && (
          <PlannerField
            label="Switches at most, each of the whole account"
            text="Switches at most"
            kind="count"
            value={limits.switches}
            max={1000}
            onChange={(switches) => {
              set({ switches });
            }}
          />
        )}
        <Limited limit="stocks" className={styles.wide}>
          {(off) => (
            <div className={styles.grid}>
              <PlannerField
                label="Different stocks at most"
                kind="count"
                value={limits.stocks}
                max={60}
                disabled={off}
                onChange={(count) => {
                  set({ stocks: count });
                }}
              />
            </div>
          )}
        </Limited>
        <Limited limit="invested" className={styles.wide}>
          {(off) => (
            <label className={panel.check}>
              <input
                type="checkbox"
                checked={limits.invested}
                disabled={off}
                onChange={(event) => {
                  set({ invested: event.target.checked });
                }}
              />
              Always invested: no waiting in cash
            </label>
          )}
        </Limited>
        <Limited limit="holding" className={styles.wide}>
          {(off) => (
            <div className={styles.grid}>
              <PlannerField
                label="Hold at least (months)"
                kind="count"
                value={limits.least}
                max={1200}
                disabled={off}
                onChange={(least) => {
                  set({ least });
                }}
              />
              <PlannerField
                label="Hold at most (months)"
                kind="count"
                value={limits.most}
                max={1200}
                disabled={off}
                onChange={(most) => {
                  set({ most });
                }}
              />
            </div>
          )}
        </Limited>
      </div>
      <p className={styles.note}>
        0: no limit. The end sells whatever is held. With a limit on, the results show the same plan
        without it.
      </p>
    </PlannerFold>
  );
}

/** A limit's field, disabled with the reason while another one is on; never while it is on itself,
 *  or two of them could hold each other. */
export function Limited({
  limit,
  className,
  children,
}: {
  limit: Limit;
  className?: string | undefined;
  children: (off: boolean) => ReactNode;
}) {
  const why = useHindsightStore((s) => blocked(s.form, limit));
  const on = useHindsightStore((s) => limitsOn(s.form).has(limit));
  return (
    <Blockable why={why} className={className}>
      {children(why !== null && !on)}
    </Blockable>
  );
}

/** A field with why it cannot be used under it. */
export function Blockable({
  why,
  className,
  children,
}: {
  why: string | null;
  className?: string | undefined;
  children: ReactNode;
}) {
  const id = useId();
  return (
    <div
      role="group"
      aria-describedby={why === null ? undefined : id}
      className={[own.limit, className].filter(Boolean).join(' ')}
    >
      {children}
      {why !== null && (
        <p id={id} className={styles.note}>
          {why}
        </p>
      )}
    </div>
  );
}

/** A stock with every field but its own range. */
function withoutRange({ symbol, currency, dividendYield, withheld, share }: HindsightStock) {
  return { symbol, currency, dividendYield, withheld, ...(share === undefined ? {} : { share }) };
}

/** A row a stock: its own range, or its weight. */
function Shares({ ranged, noLeast }: { ranged: boolean; noLeast: boolean }) {
  const { stocks, limits } = useHindsightStore((s) => s.form);
  const update = useHindsightStore((s) => s.update);
  const set = (symbol: string, changes: Partial<HindsightStock>) => {
    update({ stocks: stocks.map((s) => (s.symbol === symbol ? { ...s, ...changes } : s)) });
  };
  const field = (
    stock: HindsightStock,
    label: string,
    key: 'least' | 'most' | 'share',
    off = false,
  ) => (
    <PlannerNumber
      label={label}
      unit="%"
      value={key === 'share' ? (stock.share ?? 0) : rangeOf(stock, limits)[key]}
      max={100}
      step={key === 'share' ? 0.01 : 1}
      disabled={off}
      onChange={(next) => {
        set(stock.symbol, { [key]: next });
      }}
    />
  );
  if (ranged) {
    const some = stocks.filter((s) => s.least !== undefined || s.most !== undefined).length;
    return (
      <details className={own.shares}>
        <summary>
          A range of its own for a stock
          {some > 0 && ` (${String(some)} of ${String(stocks.length)})`}
        </summary>
        <div className={own.share} aria-hidden="true">
          <span />
          <span>At least</span>
          <span>At most</span>
        </div>
        {stocks.map((stock) => (
          <div key={stock.symbol} className={own.share}>
            <span>{stock.symbol}</span>
            {field(
              stock,
              `${stock.symbol} at least %`,
              'least',
              noLeast && rangeOf(stock, limits).least === 0,
            )}
            {field(stock, `${stock.symbol} at most %`, 'most')}
          </div>
        ))}
        {some > 0 && (
          <Button
            size="sm"
            onClick={() => {
              update({ stocks: stocks.map(withoutRange) });
            }}
          >
            Same range for every stock
          </Button>
        )}
      </details>
    );
  }
  const whole = sharesOf(stocks);
  return (
    <div className={own.shares}>
      {stocks.map((stock) => (
        <div key={stock.symbol} className={own.share}>
          <span>{stock.symbol}</span>
          {field(stock, `${stock.symbol} weight %`, 'share')}
        </div>
      ))}
      <p className={styles.note}>
        {whole > 100
          ? `${percent(whole / 100)} together: at most 100%.`
          : `${percent(whole / 100)} in stocks, ${percent(1 - whole / 100)} stays in cash.`}{' '}
        <Button
          size="sm"
          onClick={() => {
            const even = Math.floor(1e4 / stocks.length) / 100;
            update({ stocks: stocks.map((s) => ({ ...s, share: even })) });
          }}
        >
          Split evenly
        </Button>
      </p>
    </div>
  );
}
