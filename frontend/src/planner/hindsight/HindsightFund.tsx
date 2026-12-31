import { useMemo } from 'react';

import {
  hindsightFund,
  type HindsightFund as Fund,
  type HindsightSide,
} from '../../api/hindsight.ts';
import { formatDay } from '../../components/calendar.ts';
import { useHindsightStore } from '../../store/hindsightStore.ts';
import { useSettingsStore } from '../../store/settingsStore.ts';
import styles from '../Planner.module.css';
import { PlannerField } from '../PlannerField.tsx';
import { percent, shekels } from '../plannerFormat.ts';
import { PlannerHeading } from '../PlannerHeading.tsx';
import { PlannerLinesChart } from '../PlannerLinesChart.tsx';
import { PlannerTable, type PlannerColumn } from '../PlannerTable.tsx';
import own from './Hindsight.module.css';
import { HindsightComparison } from './HindsightComparison.tsx';
import { HindsightGain } from './HindsightGain.tsx';
import { HindsightTrades } from './HindsightTrades.tsx';
import type { HindsightRun } from './hindsightRun.ts';

const TITLE = 'With a study fund';

/** The run's deposits in a study fund first, up to its yearly ceiling (MX9, ADR 0288). */
export function HindsightFund({ run }: { run: HindsightRun | null }) {
  const typed = useHindsightStore((s) => s.form.fund);
  const update = useHindsightStore((s) => s.update);
  const preset = useSettingsStore((s) => s.planner.study_fund);
  const ceiling = typed.ceiling ?? preset.ceiling;
  const management = typed.management ?? preset.management_pct;
  // Another ceiling or fee is another question: its answer is asked for again.
  const asked = useMemo(
    () => (run === null ? null : { ...run, fund: { ceiling, management } }),
    [run, ceiling, management],
  );
  return (
    <HindsightComparison
      run={asked}
      id="fund"
      title={TITLE}
      about="The same deposits, first into a study fund up to its yearly ceiling and the rest into the account. Nothing is taxed inside the fund, so a switch there costs only its commissions."
      button="Compare with a study fund"
      fields={
        <div className={own.filters}>
          <PlannerField
            label="Ceiling ₪ a year (2026)"
            unit="₪"
            kind="money"
            value={ceiling}
            max={1e7}
            onChange={(next) => {
              update({ fund: { ...typed, ceiling: next } });
            }}
          />
          <PlannerField
            label="The fund’s management fee % a year"
            unit="%"
            value={management}
            max={50}
            step={0.05}
            onChange={(next) => {
              update({ fund: { ...typed, management: next } });
            }}
          />
        </div>
      }
      ask={(request, watch) =>
        hindsightFund(request, { ...preset, ceiling, management_pct: management }, watch)
      }
      heading={(got) => (
        <PlannerHeading csv="hindsight fund" rows={partsOf(got).map(fileRow)} fields={FIELDS}>
          {TITLE}
        </PlannerHeading>
      )}
    >
      {(got) => <Answer got={got} />}
    </HindsightComparison>
  );
}

interface Part {
  name: string;
  side: HindsightSide;
}

/** The plan as it is, then with the fund, whole and by its two parts. */
const partsOf = ({ account, both, fund, rest }: Fund): Part[] => [
  { name: 'All of it in the account', side: account },
  { name: 'With the fund first', side: both },
  ...(rest === null
    ? []
    : [
        { name: 'Of it, in the fund', side: fund },
        { name: 'Of it, in the account', side: rest },
      ]),
];

const FIELDS = [
  'where',
  'deposited',
  'final',
  'profit',
  'taxes',
  'costs',
  'yearly',
  'yearly_real',
] as const;
const fileRow = ({ name, side }: Part) => ({
  where: name,
  deposited: side.deposited,
  final: side.final,
  profit: side.profit,
  taxes: side.taxes,
  costs: side.costs,
  yearly: side.yearly,
  yearly_real: side.yearly_real,
});

const COLUMNS: PlannerColumn<Part>[] = [
  ['Where the money is', (r) => r.name],
  ['Put in', (r) => shekels(r.side.deposited)],
  ['Final sum, net', (r) => shekels(r.side.final)],
  ['Net profit', (r) => <HindsightGain value={r.side.profit} />],
  ['Taxes', (r) => shekels(r.side.taxes)],
  ['Costs', (r) => shekels(r.side.costs)],
  ['Yearly return, net', (r) => percent(r.side.yearly)],
];

function Answer({ got }: { got: Fund }) {
  const { account, both, line } = got;
  const more = both.final - account.final;
  const path = (values: readonly number[]) =>
    line.dates.map((date, k) => ({ date, value: values[k] ?? 0 }));
  return (
    <>
      <PlannerTable label={TITLE} columns={COLUMNS} rows={partsOf(got)} />
      <p className={styles.note}>
        The fund leaves {shekels(Math.abs(more))} {more < 0 ? 'less' : 'more'} than the account
        alone.{' '}
        {got.locked
          ? `The plan ends before ${formatDay(got.exempt_from)}, six years after the fund’s first deposit: until that day its money is not exempt, and the sums here are as if it were.`
          : `The fund’s money is exempt from ${formatDay(got.exempt_from)}, six years after its first deposit.`}
      </p>
      <PlannerLinesChart
        title="The money net, with a study fund and without"
        lines={[
          { name: 'With the fund', path: path(line.both) },
          { name: 'Account alone', path: path(line.account) },
        ]}
      />
      <h3 className={styles.heading}>What was bought and sold in the fund</h3>
      <HindsightTrades label="What was bought and sold in the fund" actions={got.actions} />
      <p className={styles.note}>
        Picking stocks in a study fund takes a self-managed one (IRA). Its rules may hold the stock
        of one company to 10% of it, ETFs aside: no official text of that was found, and it is{' '}
        <strong>not counted here</strong>, so the fund’s route may be one its rules forbid. An
        employee’s deposits come through the salary, most of them from the employer.
      </p>
    </>
  );
}
