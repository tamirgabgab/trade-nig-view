import { useMemo, useState } from 'react';

import type { Alert } from '../api/alerts.ts';
import { barSeconds } from '../chart/visibleRange.ts';
import type { Bar } from '../api/bars.ts';
import type { SeriesQuery } from '../api/indicators.ts';
import { type MachineBody, useMachine } from '../api/machine.ts';
import { useSettingsStore } from '../store/settingsStore.ts';
import forecast from './ForecastPanel.module.css';
import { formatBarTime } from './formatClock.ts';
import { MachineCoverage } from './MachineCoverage.tsx';
import { MachineDiagram } from './MachineDiagram.tsx';
import { fromMachine, nameOf, type StateMachine } from './machineDraft.ts';
import type { Part } from './machineLayout.ts';
import { aboutPart, standingAt } from './machineText.ts';
import { RuleReads } from './RuleReads.tsx';
import styles from './SchematicPanel.module.css';
import { symbolName } from './symbolName.ts';
import { useDisplayTimeZone } from './useDisplayTimeZone.ts';

/**
 * A watcher's state machine in the Schematic tab (LK15, ADR 0243): where it stood after the bar
 * under the crosshair closed, else after the last one, on its drawing with the counts of the
 * history, and what followed each state. The bar still forming has no state of its own: there it
 * stands where the last closed one left it.
 */
export function RuleMachine({
  watcher,
  machine,
  body,
  hovered,
  live,
  series,
  decimals,
}: {
  watcher: Alert;
  machine: StateMachine;
  /** What is asked for on the chart's bars (null: they are not in yet). */
  body: MachineBody | null;
  /** The chart's bar under the crosshair, on the machine's own interval (null: the last one). */
  hovered: Bar | null;
  live: boolean;
  series: SeriesQuery;
  decimals: number;
}) {
  const zone = useDisplayTimeZone();
  const planned = useSettingsStore((s) => s.notifications.follow_up.plan.side);
  const draft = useMemo(() => fromMachine(machine), [machine]);
  const [picked, setPicked] = useState<Part | null>(null);
  const { data, error, isFetching, isPlaceholderData } = useMachine(body, live);
  const read = body === null ? undefined : data;

  const time = read?.time ?? [];
  const exact = hovered === null ? time.length - 1 : time.indexOf(hovered.time);
  // The machine may lack a bar of the chart (the one forming, extended hours): it stands where the
  // bar before it left it. An answer for other bars says nothing of this one.
  const at =
    exact >= 0 || hovered === null || isPlaceholderData
      ? exact
      : time.findLastIndex((t) => barSeconds(t) <= barSeconds(hovered.time));
  const bar = time[at];
  const stands =
    read === undefined || bar === undefined ? null : standingAt(read, draft, at, decimals);
  const cover = read?.coverage.states ?? null;
  const { rule, follow_up: plan } = watcher.body;

  return (
    <>
      <div className={forecast.section}>
        {read === undefined && error !== null ? (
          <p className={forecast.note} role="alert">
            {error.message}
          </p>
        ) : (
          <div className={styles.step}>
            <p className={styles.bar}>
              <strong>
                {bar !== undefined
                  ? formatBarTime(bar, zone)
                  : isFetching || body === null
                    ? 'Reading this bar…'
                    : 'No such bar in the rule'}
              </strong>
              {stands !== null &&
                ` · ${stands.state === null ? 'not known' : nameOf(draft, stands.state)}`}
            </p>
            <p className={forecast.note}>{stands?.step}</p>
          </div>
        )}
        {read !== undefined && <RuleReads read={read} series={series} />}
        <MachineDiagram
          draft={draft}
          label={`State machine on ${symbolName(series.symbol)}`}
          cover={cover}
          stands={stands}
          picked={picked}
          onPick={setPicked}
        />
        <p className={styles.readout} aria-live="polite">
          {picked === null
            ? 'The number beside a row: how many times it moved the machine on. Click a line to read it whole.'
            : aboutPart(draft, picked, cover)}
        </p>
      </div>
      {rule.kind === 'watcher' && (
        <MachineCoverage
          symbol={series.symbol}
          of={body?.of ?? null}
          replay={body?.replay ?? null}
          coverage={read?.coverage ?? null}
          scope={rule.scope ?? {}}
          side={plan?.side ?? planned}
        />
      )}
    </>
  );
}
