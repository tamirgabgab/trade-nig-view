import type { MarketSummary } from '../api/planner.ts';
import { formatDay } from '../components/calendar.ts';
import type { Headline } from '../store/plannerBaselineStore.ts';
import { useSettingsStore } from '../store/settingsStore.ts';
import type { PlannerCard } from './PlannerCards.tsx';
import { PlannerHeadline } from './PlannerHeadline.tsx';
import {
  cardShekels,
  cardSince,
  fxSourceNote,
  percent,
  pointsSince,
  shekels,
  shekelsSince,
} from './plannerFormat.ts';

/** The totals of a run: what went in, what it is worth, and what is left after fees and tax.
 * `end` is the day it was sold (from the run, not the form). */
export function PlannerSummary({
  summary,
  before,
  end,
  rate,
  fxSource,
}: {
  summary: MarketSummary;
  /** The headline of the run before this one (UI1). */
  before: Headline | null;
  end?: string | undefined;
  /** The run's last ₪ per $: the cards' totals in the home currency (DEF5). */
  rate?: number | null | undefined;
  /** Where the run's dollar rate came from (DEF5). */
  fxSource?: 'boi' | 'yahoo' | 'official' | null | undefined;
}) {
  const card = (value: number) => cardShekels(value, rate);
  const home = useSettingsStore((s) => s.currency.home);
  const cardChange = (now: number, then: number, thenRate: number | null) =>
    cardSince(home, [now, rate], [then, thenRate]);
  const fees = summary.deposit_fees + summary.commissions + summary.account_fees;
  const label = end === undefined ? 'Net value' : `Net value on ${formatDay(end)}`;
  const note = fxSourceNote(fxSource, rate);
  const lead: PlannerCard =
    note === undefined ? [label, card(summary.net_value)] : [label, card(summary.net_value), note];
  return (
    <PlannerHeadline
      tab="market"
      numbers={[
        [lead, summary.net_value, cardChange],
        [['Net gain', card(summary.net_gain)], summary.net_gain, cardChange],
        [
          ['Yearly return, net', percent(summary.xirr_net), 'XIRR after tax'],
          summary.xirr_net,
          pointsSince,
        ],
        [
          [
            'Net value, real',
            shekels(summary.net_value_real),
            'In shekels of the first deposit’s day',
          ],
          summary.net_value_real,
          shekelsSince,
        ],
      ]}
      rate={rate}
      before={before}
      groups={[
        [
          'Money',
          [
            ['Deposited', card(summary.deposited)],
            ['Value at the end', card(summary.value)],
            [
              'Gross gain',
              card(summary.gross_gain),
              'After fees and the sell commission, before tax',
            ],
          ],
        ],
        [
          'Costs',
          [
            [
              'Capital-gains tax',
              card(summary.tax),
              `On a gain of ${shekels(summary.taxable_gain)}`,
            ],
            ['Fees paid', card(fees), 'Deposit fees, commissions and account fees'],
            [
              'Dividend tax',
              card(summary.dividend_tax),
              summary.foreign_tax > 0
                ? `Of it ${shekels(summary.foreign_tax)} withheld abroad`
                : 'Taken from dividends before reinvesting',
            ],
          ],
        ],
        [
          'Returns',
          [
            [
              'Yearly return, gross',
              percent(summary.xirr_gross),
              'XIRR: money-weighted, before tax',
            ],
            [
              'Yearly return, net, real',
              percent(summary.xirr_net_real),
              `After inflation of ${percent(summary.inflation_yearly)} a year`,
            ],
          ],
        ],
      ]}
    />
  );
}
