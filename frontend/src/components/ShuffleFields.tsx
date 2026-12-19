import { useSymbols } from '../api/market.ts';
import {
  isSynthetic,
  RESAMPLE_INTERVALS,
  RESAMPLE_METHODS,
  type ResampleMethod,
  type ShuffleDefinition,
} from '../api/synthetic.ts';
import { useTradingDays } from '../api/tradingDays.ts';
import { DateField } from './DateField.tsx';
import panel from './IndicatorSettingsPanel.module.css';
import { ShufflePreview } from './ShufflePreview.tsx';
import { FIRST_DAY, MAX_BLOCK_DAYS, shuffleProblem, today } from './syntheticChecks.ts';
import styles from './SyntheticSymbolDialog.module.css';
import { NumberInput } from './NumberInput.tsx';

/** A copy's source (a market symbol), range and draw (K3, TY5: the method, the unit, the block,
 *  a rescale), and what they draw. Picking a source asks for its whole range (`onSource`); the
 *  dates can then be narrowed. */
export function ShuffleFields({
  def,
  onChange,
  onSource,
}: {
  def: ShuffleDefinition;
  onChange: (change: Partial<ShuffleDefinition>) => void;
  onSource: (source: string) => void;
}) {
  const symbols = (useSymbols().data ?? []).filter((info) => !isSynthetic(info));
  const groups = [...new Set(symbols.map((info) => info.group))];
  const problem = shuffleProblem(def, today());
  const source = symbols.find((info) => info.symbol === def.source);
  // The calendar offers the source's days with bars.
  const days = useTradingDays(def.source === '' ? null : def.source);
  const method = RESAMPLE_METHODS.find((m) => m.id === def.method) ?? RESAMPLE_METHODS[0];
  const unit = RESAMPLE_INTERVALS.find((i) => i.id === def.interval) ?? RESAMPLE_INTERVALS[0];
  const rescaled = def.rescaleMeanPct !== null || def.rescaleVolPct !== null;
  return (
    <>
      <div className={styles.field}>
        <label htmlFor="synthetic-source">Source</label>
        <select
          id="synthetic-source"
          className={panel.control}
          value={def.source}
          onChange={(event) => {
            onSource(event.target.value);
          }}
        >
          <option value="">Pick a symbol…</option>
          {groups.map((group) => (
            <optgroup key={group} label={group}>
              {symbols
                .filter((info) => info.group === group)
                .map((info) => (
                  <option key={info.symbol} value={info.symbol}>
                    {info.display} · {info.name}
                  </option>
                ))}
            </optgroup>
          ))}
        </select>
      </div>
      <div className={styles.field}>
        <label htmlFor="synthetic-start">From</label>
        <DateField
          id="synthetic-start"
          label="From"
          className={panel.control}
          value={def.start}
          min={FIRST_DAY}
          max={today()}
          days={days}
          onChange={(start) => {
            onChange({ start });
          }}
        />
      </div>
      <div className={styles.field}>
        <label htmlFor="synthetic-end">To</label>
        <DateField
          id="synthetic-end"
          label="To"
          className={panel.control}
          value={def.end}
          min={FIRST_DAY}
          max={today()}
          days={days}
          onChange={(end) => {
            onChange({ end });
          }}
        />
      </div>
      <div className={styles.field}>
        <label htmlFor="synthetic-method">Method</label>
        <select
          id="synthetic-method"
          className={panel.control}
          value={def.method}
          onChange={(event) => {
            const next = event.target.value as ResampleMethod;
            // iid hides the block: one that is not valid goes back to the unit's default.
            const valid =
              Number.isInteger(def.blockDays) && def.blockDays >= 1 && def.blockDays <= 1000;
            onChange(
              valid || next !== 'iid' ? { method: next } : { method: next, blockDays: unit.block },
            );
          }}
        >
          {RESAMPLE_METHODS.map((m) => (
            <option key={m.id} value={m.id}>
              {m.label}
            </option>
          ))}
        </select>
      </div>
      <p className={styles.hint}>{method.hint}</p>
      <div className={styles.field}>
        <label htmlFor="synthetic-interval">Unit</label>
        <select
          id="synthetic-interval"
          className={panel.control}
          value={def.interval}
          onChange={(event) => {
            const next = RESAMPLE_INTERVALS.find((i) => i.id === event.target.value);
            // A block of 21 days is a block of 4 weeks or 3 months: the unit's own default.
            if (next) onChange({ interval: next.id, blockDays: next.block });
          }}
        >
          {RESAMPLE_INTERVALS.map((i) => (
            <option key={i.id} value={i.id}>
              {i.label}
            </option>
          ))}
        </select>
      </div>
      {def.method !== 'iid' && (
        <div className={styles.field}>
          <label htmlFor="synthetic-block">Block</label>
          <NumberInput
            id="synthetic-block"
            className={panel.control}
            boxClassName={panel.control}
            kind="count"
            min={1}
            max={MAX_BLOCK_DAYS}
            step={1}
            value={def.blockDays}
            onChange={(event) => {
              onChange({ blockDays: event.target.valueAsNumber });
            }}
          />
        </div>
      )}
      <p className={styles.hint}>
        {def.interval === 'day'
          ? 'A unit is a day’s bar.'
          : `A unit is a calendar ${def.interval}’s bars, kept in their order.`}{' '}
        {def.method !== 'iid' &&
          `The block counts ${unit.units}${def.method === 'stationary' ? ', on average' : ''}: short blocks break trends, long ones keep them.`}
      </p>
      <div className={styles.field}>
        <label htmlFor="synthetic-rescale">Rescale</label>
        <select
          id="synthetic-rescale"
          className={panel.control}
          value={rescaled ? 'yes' : 'no'}
          onChange={(event) => {
            onChange(
              event.target.value === 'yes'
                ? { rescaleMeanPct: 7, rescaleVolPct: 18 }
                : { rescaleMeanPct: null, rescaleVolPct: null },
            );
          }}
        >
          <option value="no">No: the source’s own returns</option>
          <option value="yes">To a mean and σ</option>
        </select>
      </div>
      {rescaled && (
        <>
          <div className={styles.field}>
            <label htmlFor="synthetic-rescale-mean">Rescaled mean (% a year)</label>
            <NumberInput
              id="synthetic-rescale-mean"
              className={panel.control}
              boxClassName={panel.control}
              kind="count"
              min={-50}
              max={100}
              step={0.5}
              value={def.rescaleMeanPct ?? Number.NaN}
              onChange={(event) => {
                onChange({ rescaleMeanPct: event.target.valueAsNumber });
              }}
            />
          </div>
          <div className={styles.field}>
            <label htmlFor="synthetic-rescale-vol">Rescaled σ (% a year)</label>
            <NumberInput
              id="synthetic-rescale-vol"
              className={panel.control}
              boxClassName={panel.control}
              kind="count"
              min={1}
              max={100}
              step={0.5}
              value={def.rescaleVolPct ?? Number.NaN}
              onChange={(event) => {
                onChange({ rescaleVolPct: event.target.valueAsNumber });
              }}
            />
          </div>
          <p className={styles.hint}>
            The history’s shape, your mean: the copy’s daily returns are shifted and scaled so its
            own yearly mean and σ are these exactly, on the source’s bars a year.
          </p>
        </>
      )}
      <ShufflePreview
        request={
          problem === null
            ? {
                source: def.source,
                start: def.start,
                end: def.end,
                method: def.method,
                interval: def.interval,
                blockDays: def.blockDays,
                rescaleMeanPct: def.rescaleMeanPct,
                rescaleVolPct: def.rescaleVolPct,
                seed: def.seed,
              }
            : null
        }
        sourceName={source?.display ?? def.source}
      />
      {problem !== null && def.source !== '' && (
        <p className={styles.hint}>No preview: {problem}</p>
      )}
    </>
  );
}
