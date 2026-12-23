import { useState } from 'react';

import { barSeconds } from '../chart/visibleRange.ts';
import { type SchematicBody, useSchematic } from '../api/schematic.ts';
import { useChartDataStore } from '../store/chartDataStore.ts';
import { useReplayStore } from '../store/replayStore.ts';
import { useSchematicStore } from '../store/schematicStore.ts';
import forecast from './ForecastPanel.module.css';
import { formatBarTime } from './formatClock.ts';
import { RuleEdit } from './RuleEdit.tsx';
import { RuleMachine } from './RuleMachine.tsx';
import { RuleOptions } from './RuleOptions.tsx';
import { RuleReads } from './RuleReads.tsx';
import { RuleSchematic } from './RuleSchematic.tsx';
import { idOf, readRule, targetOf, useRules } from './ruleTarget.ts';
import styles from './SchematicPanel.module.css';
import { inWords, valueOf } from './schematicText.ts';
import { Skeleton } from './Skeleton.tsx';
import { useDisplayTimeZone } from './useDisplayTimeZone.ts';

/** The chart's bars asked for at once: the crosshair moves inside them without another request. */
const CHUNK = 512;

/**
 * The Schematic tab (LK12, ADR 0233): a watcher's rule or an Expression indicator's as gates and
 * wires, with every value on the bar under the chart's crosshair, else on the last one (a bar
 * replay's: its cursor). A rule on another interval shows its last closed bar. A state machine
 * (LK15) is drawn as its states.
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
  // While another symbol's bars load, a machine's panel stays: what it measures goes on.
  const [charted, setCharted] = useState(series);
  if (series !== null && series !== charted) setCharted(series);

  const last = bars.length - 1;
  const hovered = hoverIndex !== null && hoverIndex <= last ? hoverIndex : null;
  const chunk = Math.floor((last - (hovered ?? last)) / CHUNK);
  const newest = bars[last];
  const to = same ? bars[last - chunk * CHUNK] : newest;
  // By their time: the rule may have more bars than the chart between two of its (extended hours).
  const from = same ? bars[Math.max(last - (chunk + 1) * CHUNK + 1, 0)] : undefined;
  const body: SchematicBody | null =
    series === null || rule?.of == null || to === undefined
      ? null
      : {
          symbol: series.symbol,
          of: rule.of,
          to: { time: barSeconds(to.time), interval: series.interval },
          ...(from === undefined ? {} : { start: Math.max(barSeconds(from.time), 0) }),
        };
  const watcher =
    target?.kind === 'watcher' ? rules.watchers.find((a) => a.id === target.alertId) : undefined;
  const machine =
    watcher?.body.rule.kind === 'watcher' ? (watcher.body.rule.machine ?? null) : null;
  const { data: read, error, isFetching } = useSchematic(machine === null ? body : null, !replay);
  const drawn = body === null ? undefined : read;
  const message = rule?.missing ?? (drawn === undefined ? error?.message : undefined);

  const time = drawn?.time ?? [];
  const at =
    same && hovered !== null ? time.findIndex((t) => t === bars[hovered]?.time) : time.length - 1;
  const bar = time[at];
  const root = drawn?.blocks[drawn.root];
  const result = root === undefined ? '' : inWords(valueOf(root, at, decimals));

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
      {machine !== null && watcher !== undefined && charted !== null ? (
        <RuleMachine
          key={watcher.id}
          watcher={watcher}
          machine={machine}
          body={
            body === null
              ? null
              : {
                  ...body,
                  symbol: charted.symbol,
                  of: { kind: 'watcher', alert_id: watcher.id },
                  // In a replay nothing after its bar is counted.
                  ...(replay && newest !== undefined
                    ? { replay: { time: barSeconds(newest.time), interval: charted.interval } }
                    : {}),
                }
          }
          hovered={same && hovered !== null ? (bars[hovered] ?? null) : null}
          live={!replay}
          series={charted}
          decimals={decimals}
        />
      ) : message !== undefined ? (
        <p className={forecast.empty} role="alert">
          {message}
        </p>
      ) : drawn === undefined || series === null ? (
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
          <RuleReads read={drawn} series={series} />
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
