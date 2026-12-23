import type { Interval } from '../api/bars.ts';
import type { SeriesQuery } from '../api/indicators.ts';
import { Button } from './Button.tsx';
import forecast from './ForecastPanel.module.css';
import { showInterval } from './openLanes.ts';
import { symbolName } from './symbolName.ts';
import { barsRead } from './useLogicLanes.ts';

/** The bars a rule that is drawn reads, and the way to them when the chart shows others (LK12). */
export function RuleReads({
  read,
  series,
}: {
  read: { interval: Interval; adjusted: boolean; extended: boolean };
  series: SeriesQuery;
}) {
  const { reads, note } = barsRead(read, read.interval, series);
  return (
    <>
      <p className={forecast.note}>
        {`${symbolName(series.symbol)}, ${reads}${note === null ? '' : ` (${note})`}`}
      </p>
      {read.interval !== series.interval && (
        <p className={forecast.note}>
          This chart shows {series.interval} bars, so the values are those of the rule’s last closed
          bar.{' '}
          <Button
            size="sm"
            onClick={() => {
              showInterval(read.interval);
            }}
          >
            Show {read.interval} bars
          </Button>
        </p>
      )}
    </>
  );
}
