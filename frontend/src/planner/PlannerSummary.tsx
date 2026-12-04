import type { MarketSummary } from '../api/planner.ts';
import { formatDay } from '../components/calendar.ts';
import type { PlannerCard } from './PlannerCards.tsx';
import { PlannerHeadline } from './PlannerHeadline.tsx';
import { percent, shekels } from './plannerFormat.ts';

/** The totals of a run: what went in, what it is worth, and what is left after fees and tax.
 * `end` is the day it was sold (from the run, not the form). */
export function PlannerSummary({
  summary,
  end,
}: {
  summary: MarketSummary;
  end?: string | undefined;
}) {
  const fees = summary.deposit_fees + summary.commissions + summary.account_fees;
  const lead: PlannerCard = [
    end === undefined ? 'Net value' : `Net value on ${formatDay(end)}`,
    shekels(summary.net_value),
  ];
  const beside: PlannerCard[] = [
    ['Net gain', shekels(summary.net_gain)],
    ['Yearly return, net', percent(summary.xirr_net), 'XIRR after tax'],
    ['Net value, real', shekels(summary.net_value_real), 'In shekels of the first deposit’s day'],
  ];
  return (
    <PlannerHeadline
      lead={lead}
      beside={beside}
      groups={[
        [
          'Money',
          [
            ['Deposited', shekels(summary.deposited)],
            ['Value at the end', shekels(summary.value)],
            [
              'Gross gain',
              shekels(summary.gross_gain),
              'After fees and the sell commission, before tax',
            ],
          ],
        ],
        [
          'Costs',
          [
            [
              'Capital-gains tax',
              shekels(summary.tax),
              `On a gain of ${shekels(summary.taxable_gain)}`,
            ],
            ['Fees paid', shekels(fees), 'Deposit fees, commissions and account fees'],
            [
              'Dividend tax',
              shekels(summary.dividend_tax),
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
