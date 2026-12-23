import { barSeconds } from '../chart/visibleRange.ts';
import { type SchematicBody, useSchematic } from '../api/schematic.ts';
import { useChartDataStore } from '../store/chartDataStore.ts';
import { useReplayStore } from '../store/replayStore.ts';
import { useSchematicStore } from '../store/schematicStore.ts';
import { Button } from './Button.tsx';
import forecast from './ForecastPanel.module.css';
import { formatBarTime } from './formatClock.ts';
import { showInterval } from './openLanes.ts';
import { RuleEdit } from './RuleEdit.tsx';
import { RuleOptions } from './RuleOptions.tsx';
import { idOf, readRule, targetOf, useRules } from './ruleTarget.ts';
import { RuleSchematic } from './RuleSchematic.tsx';
import styles from './SchematicPanel.module.css';
import { inWords, valueOf } from './schematicText.ts';
import { Skeleton } from './Skeleton.tsx';
import { useDisplayTimeZone } from './useDisplayTimeZone.ts';
import { barsRead } from './useLogicLanes.ts';

/** The chart's bars asked for at once: the crosshair moves inside them without another request. */
const CHUNK = 512;

/**
 * The Schematic tab (LK12, ADR 0233): a watcher's rule or an Expression indicator's as gates and
 * wires, with every value on the bar under the chart's crosshair, else on the last one (a bar
 * replay's: its cursor). A rule on another interval shows its last closed bar.
 */
export function SchematicPanel() {
  const zone = useDisplayTimeZone();
  const data = useChartDataStore((s) => s.data);
  const hoverIndex = useChartDataStore((s) => s.hoverIndex);
  const picked = useSchematicStore((s) => s.target);
  const show = useSchematicStore((s) => s.show);
  const rules = useRules();
  const series = data?.series ?? null;
  const replay = useReplayStore((s) => s.mode === 'on' && s.symbol === series?.symbol);
  const bars = data?.bars ?? [];
  const decimals = data?.decimals ?? 2;

  const [own, first] = [rules.expressions[0], rules.watchers[0]];
  const target =
    picked ??
    (own !== undefined
      ? ({ kind: 'expression', uid: own.uid } as const)
      : first !== undefined
        ? ({ kind: 'watcher', alertId: first.id } as const)
        : null);
  const rule = target === null || series === null ? null : readRule(target, rules, series);
  const same = rule?.interval === series?.interval;

  const last = bars.length - 1;
  const hovered = hoverIndex !== null && hoverIndex <= last ? hoverIndex : null;
  const chunk = Math.floor((last - (hovered ?? last)) / CHUNK);
  const newest = bars[last];
  const to = same ? bars[last - chunk * CHUNK] : newest;
  // By their time: the rule may have more bars than the chart between two of its (extended hours).
  const from = same ? bars[Math.max(last - (chunk + 1) * CHUNK + 1, 0)] : undefined;
  const body: SchematicBody | null =
    series === null || rule?.of == null || to === undefined || newest === undefined
      ? null
      : {
          symbol: series.symbol,
          of: rule.of,
          to: { time: barSeconds(to.time), interval: series.interval },
          ...(from === undefined ? {} : { start: Math.max(barSeconds(from.time), 0) }),
          ...(replay
            ? { replay: { time: barSeconds(newest.time), interval: series.interval } }
            : {}),
        };
  const { data: read, error, isFetching } = useSchematic(body, !replay);
  const drawn = body === null ? undefined : read;
  const message = rule?.missing ?? (drawn === undefined ? error?.message : undefined);

  const time = drawn?.time ?? [];
  const at =
    same && hovered !== null ? time.findIndex((t) => t === bars[hovered]?.time) : time.length - 1;
  const bar = time[at];
  const root = drawn?.blocks[drawn.root];
  const result = root === undefined ? '' : inWords(valueOf(root, at, decimals));
  const reads =
    drawn === undefined || series === null ? null : barsRead(drawn, drawn.interval, series);

  if (target === null)
    return (
      <p className={forecast.empty}>
        {rules.loaded
          ? 'No rule to draw yet. Add an Expression indicator to the chart, or a watcher in Alerts.'
          : 'Reading your rules…'}
      </p>
    );
  return (
    <div className={forecast.panel}>
      <div className={`${forecast.settings ?? ''} ${styles.settings ?? ''}`}>
        <label className={forecast.field}>
          Rule
          <select
            value={idOf(target)}
            onChange={(event) => {
              show(targetOf(event.target.value));
            }}
          >
            <RuleOptions rules={rules} />
            {rule?.missing != null && <option value={idOf(target)}>Not found</option>}
          </select>
        </label>
        {series !== null && (
          <RuleEdit key={idOf(target)} target={target} rules={rules} interval={series.interval} />
        )}
      </div>
      {message !== undefined ? (
        <p className={forecast.empty} role="alert">
          {message}
        </p>
      ) : drawn === undefined || reads === null || series === null ? (
        <Skeleton label="Drawing the rule…" />
      ) : (
        <div className={forecast.section}>
          <p className={styles.bar}>
            <strong>
              {bar !== undefined
                ? formatBarTime(bar, zone)
                : isFetching
                  ? 'Reading this bar…'
                  : 'No such bar in the rule'}
            </strong>
            {result !== '' && ` · ${result}`}
            {at >= drawn.closed && ' · still forming'}
          </p>
          <p className={forecast.note}>
            {`${series.symbol}, ${reads.reads}${reads.note === null ? '' : ` (${reads.note})`}`}
          </p>
          {!same && (
            <p className={forecast.note}>
              This chart shows {series.interval} bars, so the values are those of the rule’s last
              closed bar.{' '}
              <Button
                size="sm"
                onClick={() => {
                  showInterval(drawn.interval);
                }}
              >
                Show {drawn.interval} bars
              </Button>
            </p>
          )}
          <RuleSchematic
            key={`${idOf(target)} ${drawn.lines.join('\n')}`}
            drawn={drawn}
            at={at < 0 ? undefined : at}
            decimals={decimals}
            symbol={series.symbol}
          />
        </div>
      )}
    </div>
  );
}
