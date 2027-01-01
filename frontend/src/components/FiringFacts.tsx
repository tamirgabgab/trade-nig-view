import type { Firing } from '../api/alerts.ts';
import { useSymbols } from '../api/market.ts';
import { EventTime } from './EventTime.tsx';
import { formatBarTime } from './formatClock.ts';
import { format, plural } from './formatNumber.ts';
import { useDisplayTimeZone } from './useDisplayTimeZone.ts';

/** When an alert rang, at what price and on which bar: a line of the alerts' log, in the side
 *  panel and on the phone's page (PH3). */
export function FiringFacts({ of: f }: { of: Firing }) {
  const zone = useDisplayTimeZone();
  const decimals = useSymbols().data?.find((s) => s.symbol === f.symbol)?.decimals ?? 2;
  return (
    <>
      <EventTime time={Math.round(f.time)} />
      {f.price !== null && ` · ${format(f.price, 'price', { decimals })}`}
      {f.late && f.due !== null && (
        <>
          {' · late, due '}
          <EventTime time={Math.round(f.due)} />
        </>
      )}
      {f.bar !== null && ` · bar ${formatBarTime(f.bar, zone)}`}
      {f.earlier > 0 && ` · and ${plural(f.earlier, 'earlier bar')}`}
    </>
  );
}
