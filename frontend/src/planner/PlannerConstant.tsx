import { keepPreviousData, useQuery } from '@tanstack/react-query';
import { useState } from 'react';

import { fetchConstant, type ConstantRequest, type ScenarioRequest } from '../api/planner.ts';
import { Button } from '../components/Button.tsx';
import { datesIn } from '../components/calendar.ts';
import { useDebounced } from '../components/lab/useDebounced.ts';
import styles from './Planner.module.css';
import { equalAt, whoLeads } from './plannerBreakevens.ts';
import { PlannerCards } from './PlannerCards.tsx';
import {
  axisValue,
  caseOf,
  constantCases,
  type ConstantAxis,
  type Moved,
} from './plannerConstant.ts';
import { PlannerConstantChart } from './PlannerConstantChart.tsx';
import { PlannerError } from './PlannerError.tsx';
import { PlannerFold } from './PlannerFold.tsx';
import { inline, percent, shekels, signedShekels } from './plannerFormat.ts';
import { PlannerLearn } from './PlannerLearn.tsx';
import { problemOf } from './plannerProblem.tsx';
import { PlannerSelect } from './PlannerSelect.tsx';
import { WaterfallChart } from './WaterfallChart.tsx';

const GROUPS = ['Rates', 'Apartment', 'Taxes', 'Account fees', 'Refinancing'] as const;
const BASES = [
  ['plan', 'As planned'],
  ['nominal', 'The nominal gain'],
  ['real', 'The real gain, by the CPI'],
  ['law', 'By the law'],
] as const;
type Base = (typeof BASES)[number][0];

/** An input's slider: its value beside it, and the plan's once it is moved. */
function Slider({
  axis,
  moved,
  onMove,
}: {
  axis: ConstantAxis;
  moved: number | undefined;
  onMove: (value: number) => void;
}) {
  // Held in its range as the answer holds it: another input (the price) may have shortened it.
  const value = Math.min(Math.max(moved ?? axis.value, axis.low), axis.high);
  const text = axisValue(axis.unit, value);
  return (
    <label className={styles.slider}>
      <span>{axis.label}</span>
      <input
        type="range"
        min={axis.low}
        max={axis.high}
        step={axis.step}
        value={value}
        aria-label={axis.label}
        aria-valuetext={text}
        onChange={(event) => {
          onMove(Number(event.target.value));
        }}
      />
      <output>
        {text}
        {moved !== undefined && value !== axis.plan && (
          <span className={styles.foldState}>plan {axisValue(axis.unit, axis.plan)}</span>
        )}
      </output>
    </label>
  );
}

/**
 * The plan's pair with every rate constant (CR2, ADR 0277): it starts from the plan's own average
 * rates, its sliders move any of them for this section alone, and it answers with the parts that
 * add up to the difference and with the difference along one input, with every point the two are
 * equal at. Keyed by the plan, so another run starts from its own numbers.
 */
export function PlannerConstant({
  request,
  names,
}: {
  request: ScenarioRequest;
  names: [string, string];
}) {
  const [moved, setMoved] = useState<Moved>({});
  const [axis, setAxis] = useState<ConstantAxis['id']>('market');
  const [base, setBase] = useState<Base>('plan');
  const [refinance, setRefinance] = useState(false);
  const [surtax, setSurtax] = useState(false);
  const asked = useDebounced<ConstantRequest>({
    ...request,
    values: moved,
    axis,
    tax_base: base === 'plan' ? null : base,
    refinance,
    surtax,
  });
  const { data, error } = useQuery({
    queryKey: ['planner', 'constant', asked],
    queryFn: () => fetchConstant(asked),
    placeholderData: keepPreviousData,
  });
  const cases = data === undefined ? [] : constantCases(data.axes);
  // Without the inputs of a part that is off: they wait for it, and move nothing now.
  const live = Object.fromEntries(
    Object.entries(moved).filter(([id]) => data?.axes.some((a) => a.id === id)),
  );
  const parts = base !== 'plan' || refinance || surtax;
  const current = parts ? null : caseOf(cases, live);
  const along = data?.axes.find((a) => a.id === data.axis);
  const [x, y] = names;
  const minus = `${x} minus ${inline(y)}`;
  const only = (inputs: Moved) => {
    setMoved(inputs);
    setBase('plan');
    setRefinance(false);
    setSurtax(false);
  };
  const inGroup = (group: string) => data?.axes.filter((a) => a.group === group) ?? [];
  const show = (value: number) => (along === undefined ? '' : axisValue(along.unit, value));
  return (
    <>
      <h2 className={styles.heading}>At constant rates</h2>
      <p className={styles.note}>
        The same plan with every rate constant, starting from its own yearly averages. The sliders
        change this section only.
      </p>
      {error !== null && <PlannerError problem={problemOf(error)} />}
      {data !== undefined && along !== undefined && (
        <>
          <PlannerCards
            cards={[
              [
                `${minus}, at these rates`,
                shekels(data.difference),
                `In shekels of the first day: ${shekels(data.difference_real)}`,
                data.difference === 0 ? undefined : `${data.difference > 0 ? x : y} ahead`,
              ],
              ...([['x', x] as const, ['y', y] as const] as const).map(
                ([side, name]): [string, string, string, string] => [
                  `${name}, at these rates`,
                  shekels(data[side].wealth),
                  `Real: ${shekels(data[side].wealth_real)}`,
                  `${percent(data[side].xirr)} a year`,
                ],
              ),
              [`${along.label} that makes them equal`, equalAt(data, show)],
              ...(data.refinance_gain === null
                ? []
                : [
                    [
                      'The refinancing alone',
                      signedShekels(data.refinance_gain),
                      `What it adds to ${inline(minus)}`,
                    ] as [string, string, string],
                  ]),
            ]}
          />
          <div className={styles.grid}>
            <PlannerSelect
              label="Difference against"
              value={data.axis}
              options={data.axes.map((a) => [a.id, a.label] as const)}
              onChange={setAxis}
            />
            <PlannerSelect
              label="Case"
              value={current?.id ?? 'moved'}
              options={[
                ...cases.map((c) => [c.id, c.name] as const),
                ...(current === null ? [['moved', 'Moved by hand'] as const] : []),
              ]}
              onChange={(id) => {
                only(cases.find((c) => c.id === id)?.moved ?? moved);
              }}
            />
          </div>
          <PlannerConstantChart result={data} axis={along} names={names} />
          <p className={styles.note}>
            By {inline(along.label)}: {whoLeads(data.ranges, names, show)}.
          </p>
          <WaterfallChart
            rows={[
              ...data.parts.map((p) => ({
                label: p.label,
                amounts: [p.value],
                tone: p.value > 0 ? ('a2' as const) : ('b2' as const),
              })),
              {
                label: minus,
                amounts: [data.difference],
                total: true,
                tone: data.difference > 0 ? 'a2' : 'b2',
              },
            ]}
            names={[minus]}
            title={`What makes ${inline(minus)}`}
            label={`What adds up to ${inline(minus)}, at constant rates`}
            money={shekels}
            signedMoney={signedShekels}
            written
          />
          <p className={styles.note}>
            Every shekel the apartment paid or gave is grown at the market’s return to the last day;
            the fees and taxes are what each account lost to them, there too. The comparison’s own
            day-by-day engine gives {shekels(data.engine)} at these rates
            {(refinance || surtax) &&
              `, without the refinancing and the surtax (${shekels(data.plain)} here)`}
            , and {shekels(data.own)} on the plan’s own paths.
          </p>
          {GROUPS.map((group) => {
            const axes = inGroup(group);
            if (
              axes.length === 0 &&
              (group !== 'Refinancing' || inGroup('Rates').every((a) => a.id !== 'loan_rate'))
            )
              return null;
            const count = axes.filter((a) => moved[a.id] !== undefined).length;
            return (
              <PlannerFold
                key={group}
                title={group}
                state={count === 0 ? '' : `${String(count)} moved`}
                initiallyOpen={group === 'Rates'}
              >
                {group === 'Taxes' && (
                  <div className={styles.grid}>
                    <PlannerSelect
                      label="Gains tax on"
                      value={base}
                      options={BASES}
                      onChange={setBase}
                    />
                    <label>
                      <input
                        type="checkbox"
                        checked={surtax}
                        onChange={(event) => {
                          setSurtax(event.target.checked);
                        }}
                      />
                      Surtax in the year of the sale
                    </label>
                  </div>
                )}
                {group === 'Refinancing' && (
                  <label className={styles.inline}>
                    <span>
                      <input
                        type="checkbox"
                        checked={refinance}
                        onChange={(event) => {
                          setRefinance(event.target.checked);
                        }}
                      />{' '}
                      Refinance the loan on the way
                    </span>
                  </label>
                )}
                {axes.map((a) => (
                  <Slider
                    key={a.id}
                    axis={a}
                    moved={moved[a.id]}
                    onMove={(value) => {
                      setMoved({ ...moved, [a.id]: value });
                    }}
                  />
                ))}
              </PlannerFold>
            );
          })}
          {[...data.warnings, ...data.assumptions].map((text) => (
            <p key={text} className={styles.note}>
              {datesIn(text)}
            </p>
          ))}
        </>
      )}
      <Button
        disabled={!parts && Object.keys(moved).length === 0}
        onClick={() => {
          only({});
        }}
      >
        Reset to the plan
      </Button>
      <PlannerLearn page="constant-rates">Constant rates</PlannerLearn>
    </>
  );
}
