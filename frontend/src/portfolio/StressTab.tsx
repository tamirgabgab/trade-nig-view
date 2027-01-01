import { useState } from 'react';

import { useLedgerStress, type LedgerStress, type LedgerStressHolding } from '../api/ledger.ts';
import { Button } from '../components/Button.tsx';
import { datesIn, formatDay } from '../components/calendar.ts';
import { DateField } from '../components/DateField.tsx';
import panel from '../components/ForecastPanel.module.css';
import { format, formatFraction } from '../components/formatNumber.ts';
import { Gain } from '../components/Gain.tsx';
import { useDebounced } from '../components/lab/useDebounced.ts';
import { localToday } from '../components/lessonsView.ts';
import { NumberInput } from '../components/NumberInput.tsx';
import { Skeleton } from '../components/Skeleton.tsx';
import planner from '../planner/Planner.module.css';
import { ApartmentSelect } from './ApartmentSelect.tsx';
import { money, partText } from './ledgerView.ts';
import { Failed } from './Failed.tsx';
import { Warnings } from './Warnings.tsx';
import styles from './Portfolio.module.css';
import { ReverseStress } from './ReverseStress.tsx';
import { LOSS, lossOf } from './riskView.ts';
import { StandInDialog } from './StandInDialog.tsx';
import { useNetWorth } from './useNetWorth.ts';
import { ASSET_KINDS, valueOn } from './worthView.ts';
import { useEmployer } from './useEmployer.ts';

const ils = (v: number | null | undefined) => money(v, 'ILS');

type Episode = LedgerStress['episodes'][number];
type Played = NonNullable<Episode['played']>;
type Shock = NonNullable<LedgerStress['shock']>;

/** Each holding's part of an episode. */
function EpisodeHoldings({ name, played }: { name: string; played: Played }) {
  return (
    <section className={styles.section} aria-label={`Holdings in ${name}`}>
      <h3 className={styles.heading}>{name}: each holding</h3>
      <table className={planner.table} aria-label={`Holdings in ${name}`}>
        <thead>
          <tr>
            <th scope="col">Holding</th>
            <th scope="col" className={styles.num}>
              Value today
            </th>
            <th scope="col" className={styles.num}>
              Change
            </th>
            <th scope="col" className={styles.num}>
              Change (₪)
            </th>
            <th scope="col">Stood for by</th>
          </tr>
        </thead>
        <tbody>
          {played.lines.map((x) => (
            <tr key={x.name}>
              <th scope="row">{x.name}</th>
              <td className={styles.num}>{ils(x.value)}</td>
              <td className={styles.num}>
                <Gain value={x.change} text={formatFraction(x.change)} />
              </td>
              <td className={styles.num}>
                <Gain value={x.value * x.change} text={ils(x.value * x.change)} />
              </td>
              <td>{x.stand_ins.map(partText).join('; ') || '—'}</td>
            </tr>
          ))}
        </tbody>
      </table>
      {played.missing.length > 0 && (
        <p className={styles.warning}>No price then, left out: {played.missing.join(', ')}.</p>
      )}
    </section>
  );
}

/** Today's holdings through the past crises, and a period of the user's own. */
function Episodes({
  data,
  start,
  end,
  onStart,
  onEnd,
}: {
  data: LedgerStress;
  start: string;
  end: string;
  onStart: (day: string) => void;
  onEnd: (day: string) => void;
}) {
  const [shown, setShown] = useState<string | null>(null);
  const rows = data.period === null ? data.episodes : [...data.episodes, data.period];
  const open = rows.find((e) => e.id === shown);
  return (
    <section className={styles.section} aria-label="Past episodes">
      <h2 className={styles.heading}>Past episodes on today&apos;s holdings</h2>
      <p className={styles.note}>
        Today&apos;s portfolio, held untouched through each episode by the real daily moves, in
        shekels: no sale, deposit or tax, and shekel cash earns nothing. It shows what such days
        would do to what you hold now, not what comes next. The percents are of the value measured.
      </p>
      <div className={styles.bar}>
        <div className={styles.field}>
          <span>Your period from</span>
          <DateField
            label="Your period from"
            value={start}
            max={localToday()}
            onChange={onStart}
            optional
          />
        </div>
        <div className={styles.field}>
          <span>To</span>
          <DateField
            label="Your period to"
            value={end}
            max={localToday()}
            onChange={onEnd}
            optional
          />
        </div>
      </div>
      {start !== '' && end !== '' && start >= end && (
        <p className={styles.error} role="alert">
          Your period ends before it starts: choose a later end.
        </p>
      )}
      <div className={styles.preview}>
        <table className={planner.table} aria-label="Past episodes">
          <thead>
            <tr>
              <th scope="col">Episode</th>
              <th scope="col">Dates</th>
              <th scope="col" className={styles.num}>
                At its end
              </th>
              <th scope="col" className={styles.num}>
                At its end (₪)
              </th>
              <th scope="col" className={styles.num}>
                Deepest fall
              </th>
              <th scope="col">On</th>
              <th scope="col" className={styles.num}>
                Measured
              </th>
              <th scope="col" className={styles.num}>
                On stand-ins
              </th>
              <th scope="col" />
            </tr>
          </thead>
          <tbody>
            {rows.map((e) => (
              <tr key={e.id}>
                <th scope="row">{e.name}</th>
                <td>
                  {formatDay(e.start)}–{formatDay(e.end)}
                </td>
                {e.played === null ? (
                  <td colSpan={7}>
                    Not computed: less than half of your securities has prices from its start
                  </td>
                ) : (
                  <>
                    <td className={styles.num}>
                      <Gain value={e.played.change} text={formatFraction(e.played.change)} />
                    </td>
                    <td className={styles.num}>
                      <Gain
                        value={e.played.change * e.played.covered}
                        text={ils(e.played.change * e.played.covered)}
                      />
                    </td>
                    <td className={styles.num}>
                      <Gain value={e.played.low} text={formatFraction(e.played.low)} />
                    </td>
                    <td>{formatDay(e.played.low_day)}</td>
                    <td className={styles.num}>{formatFraction(e.played.covered / data.total)}</td>
                    <td className={styles.num}>
                      {formatFraction(e.played.stood_in / e.played.covered)}
                    </td>
                    <td>
                      <Button
                        size="sm"
                        aria-label={`Each holding in ${e.name}`}
                        aria-expanded={shown === e.id}
                        onClick={() => {
                          setShown(shown === e.id ? null : e.id);
                        }}
                      >
                        Each holding
                      </Button>
                    </td>
                  </>
                )}
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      <p className={styles.note}>
        {data.starts !== null && `Your securities can be measured from ${formatDay(data.starts)}. `}
        The deepest fall is from the highest value before it. Measured: the share of the portfolio
        with prices then. On stand-ins: the share of that measured by another security&apos;s
        prices. The Tel Aviv indices have no dividends in them.
      </p>
      {open?.played && <EpisodeHoldings name={open.name} played={open.played} />}
    </section>
  );
}

/** What the shocked month does, by all the months and by the market's worst ones. */
function ShockResult({ data, shock }: { data: LedgerStress; shock: Shock }) {
  const worst = new Map(data.worst?.lines.map((x) => [x.name, x.change]));
  const measured = new Set(shock.lines.map((x) => x.name));
  const young = data.holdings.filter((h) => h.parts.length > 0 && !measured.has(h.symbol));
  return (
    <>
      <div className={styles.section}>
        <table className={planner.table} aria-label="The month">
          <thead>
            <tr>
              <th scope="col">Estimated by</th>
              <th scope="col" className={styles.num}>
                SPY
              </th>
              <th scope="col" className={styles.num}>
                Dollar
              </th>
              <th scope="col" className={styles.num}>
                Portfolio
              </th>
              <th scope="col" className={styles.num}>
                Portfolio (₪)
              </th>
              <th scope="col" className={styles.num}>
                Measured
              </th>
            </tr>
          </thead>
          <tbody>
            {(
              [
                ['All months', shock],
                ['SPY’s worst fifth of months', data.worst],
              ] as const
            ).map(
              ([name, s]) =>
                s && (
                  <tr key={name}>
                    <th scope="row">{name}</th>
                    <td className={styles.num}>
                      <Gain value={s.spy} text={formatFraction(s.spy)} />
                    </td>
                    <td className={styles.num}>
                      <Gain value={s.dollar} text={formatFraction(s.dollar)} />
                    </td>
                    <td className={styles.num}>
                      <Gain value={s.change} text={formatFraction(s.change)} />
                    </td>
                    <td className={styles.num}>
                      <Gain value={s.change * s.covered} text={ils(s.change * s.covered)} />
                    </td>
                    <td className={styles.num}>{formatFraction(s.covered / data.total)}</td>
                  </tr>
                ),
            )}
          </tbody>
        </table>
      </div>
      <table className={planner.table} aria-label="Each holding in the month">
        <thead>
          <tr>
            <th scope="col">Holding</th>
            <th scope="col" className={styles.num}>
              Value today
            </th>
            <th scope="col" className={styles.num}>
              Change
            </th>
            <th scope="col" className={styles.num}>
              Change (₪)
            </th>
            {data.worst !== null && (
              <th scope="col" className={styles.num}>
                By the worst months
              </th>
            )}
          </tr>
        </thead>
        <tbody>
          {shock.lines.map((x) => (
            <tr key={x.name}>
              <th scope="row">{x.name}</th>
              <td className={styles.num}>{ils(x.value)}</td>
              <td className={styles.num}>
                <Gain value={x.change} text={formatFraction(x.change)} />
              </td>
              <td className={styles.num}>
                <Gain value={x.value * x.change} text={ils(x.value * x.change)} />
              </td>
              {data.worst !== null && (
                <td className={styles.num}>
                  <Gain value={worst.get(x.name)} text={formatFraction(worst.get(x.name))} />
                </td>
              )}
            </tr>
          ))}
        </tbody>
      </table>
      {young.length > 0 && (
        <p className={styles.warning}>
          Less than two years of prices, left out: {young.map((h) => h.symbol).join(', ')}.
        </p>
      )}
    </>
  );
}

/** Net worth after each scenario, with an apartment that stays or moves by a typed percent. */
function WithApartment({ data }: { data: LedgerStress }) {
  const { choice, setChoice, scenarios, worth, bare, error } = useNetWorth();
  const [text, setText] = useState('0');
  const change = text.trim() === '' ? 0 : Number(text) / 100;
  const now = worth?.apartment;
  // What is typed in Net worth, less its loans: no scenario moves it.
  const rest =
    worth === undefined
      ? 0
      : [...ASSET_KINDS, 'loans' as const].reduce((sum, g) => sum + valueOn(worth, g, -1), 0);
  const rows = [
    ...[...data.episodes, ...(data.period ? [data.period] : [])].map(
      (e) => [e.name, e.played] as const,
    ),
    ['The shocked month', data.shock] as const,
  ];
  return (
    <section className={styles.section} aria-label="With an apartment">
      <h2 className={styles.heading}>With an apartment</h2>
      <p className={styles.note}>
        Net worth after each of them. The apartment has no daily prices, so it moves only by the
        percent typed here; the mortgage&apos;s balance does not change, and what could not be
        measured stays at its value.
      </p>
      <div className={styles.bar}>
        <ApartmentSelect choice={choice} onChange={setChoice} scenarios={scenarios} />
        <label className={styles.field}>
          Apartment’s change
          <NumberInput
            unit="%"
            min={-100}
            step="any"
            value={text}
            onChange={(e) => {
              setText(e.target.value);
            }}
          />
        </label>
      </div>
      <Failed error={error} />
      {now != null && <Warnings of={worth?.warnings.filter((w) => !data.warnings.includes(w))} />}
      {bare && <p className={styles.warning}>This scenario has no apartment.</p>}
      {now != null && (
        <table className={planner.table} aria-label="Net worth after">
          <thead>
            <tr>
              <th scope="col">After</th>
              {[
                'Portfolio',
                'Apartment',
                'Mortgage balance',
                ...(rest === 0 ? [] : ['Other assets less loans']),
                'Net worth',
                'Change',
              ].map((h) => (
                <th key={h} scope="col" className={styles.num}>
                  {h}
                </th>
              ))}
            </tr>
          </thead>
          <tbody>
            {[['Today', { change: 0, covered: 0 }] as const, ...rows].map(([name, s], k) => {
              if (s === null) return null;
              const portfolio = data.total + s.change * s.covered;
              const flat = now.value * (k === 0 ? 1 : 1 + change);
              const before = data.total + now.value - now.balance + rest;
              const after = portfolio + flat - now.balance + rest;
              return (
                <tr key={name}>
                  <th scope="row">{name}</th>
                  <td className={styles.num}>{ils(portfolio)}</td>
                  <td className={styles.num}>{ils(flat)}</td>
                  <td className={styles.num}>{ils(-now.balance)}</td>
                  {rest !== 0 && <td className={styles.num}>{ils(rest)}</td>}
                  <td className={styles.num}>{ils(after)}</td>
                  <td className={styles.num}>
                    {k === 0 ? '—' : formatFraction(before > 0 ? after / before - 1 : null)}
                  </td>
                </tr>
              );
            })}
          </tbody>
        </table>
      )}
    </section>
  );
}

/** The dollar's part of the variance, and what hedging it would do. */
function Hedging({ data }: { data: LedgerStress }) {
  if (data.hedge === null) return null;
  return (
    <section className={styles.section} aria-label="Hedging the dollar">
      <h2 className={styles.heading}>Hedging the dollar</h2>
      <p className={styles.note}>
        The volatility a year, in shekels, with the dollar&apos;s move and with it hedged away, from{' '}
        {format(data.months, 'count')} overlapping months. A dollar&apos;s part below 0 softened the
        falls, so hedging it adds risk. What a hedge costs is not counted.
      </p>
      <table className={planner.table} aria-label="Hedging the dollar">
        <thead>
          <tr>
            <th scope="col">Holding</th>
            {[
              'Value today',
              'In dollars',
              'Not hedged',
              'All hedged',
              'Dollar’s part of the variance',
              'Least at a hedge of',
              'Its volatility',
            ].map((h) => (
              <th key={h} scope="col" className={styles.num}>
                {h}
              </th>
            ))}
          </tr>
        </thead>
        <tbody>
          {[{ ...data.hedge, name: 'The portfolio' }, ...data.hedges].map((h) => (
            <tr key={h.name}>
              <th scope="row">{h.name}</th>
              <td className={styles.num}>{ils(h.value)}</td>
              {[h.dollars, h.none, h.full, h.dollar_share, h.best, h.least].map((v, k) => (
                <td key={k} className={styles.num}>
                  {formatFraction(v)}
                </td>
              ))}
            </tr>
          ))}
        </tbody>
      </table>
    </section>
  );
}

/** Whose prices each holding's path takes, and a button to change what stands for it. */
function StandIns({
  data,
  onChange,
}: {
  data: LedgerStress;
  onChange: (holding: LedgerStressHolding) => void;
}) {
  return (
    <section className={styles.section} aria-label="Stand-ins">
      <h2 className={styles.heading}>What stands for a young holding</h2>
      <p className={styles.note}>
        Before a holding had prices, another security&apos;s moves stand for it: the index a fund
        tracks, a US share&apos;s sector, or an index at the holding&apos;s beta to it.
      </p>
      <table className={planner.table} aria-label="Stand-ins">
        <thead>
          <tr>
            <th scope="col">Holding</th>
            <th scope="col">Its own moves from</th>
            <th scope="col">Before them</th>
            <th scope="col">Chosen by</th>
            <th scope="col" />
          </tr>
        </thead>
        <tbody>
          {data.holdings.map((h) => {
            const before = h.parts.filter((p) => p.how !== null);
            return (
              <tr key={h.symbol}>
                <th scope="row" title={h.name ?? undefined}>
                  {h.symbol}
                </th>
                <td>{formatDay(h.parts.find((p) => p.how === null)?.first ?? '') || '—'}</td>
                <td>{before.map(partText).join('; ') || 'Nothing'}</td>
                <td>{h.chosen !== null ? 'You' : before.length > 0 ? 'Suggested' : '—'}</td>
                <td>
                  <Button
                    data-edits=""
                    size="sm"
                    aria-label={`Change the stand-in of ${h.symbol}`}
                    onClick={() => {
                      onChange(h);
                    }}
                  >
                    Change
                  </Button>
                </td>
              </tr>
            );
          })}
        </tbody>
      </table>
      {data.excluded.length > 0 && (
        <>
          <h3 className={styles.heading}>Left out of this tab</h3>
          <ul className={styles.list}>
            {data.excluded.map((e) => (
              <li key={`${e.name}-${e.reason}`}>
                {e.name} ({ils(e.value)}): {datesIn(e.reason)}
              </li>
            ))}
          </ul>
        </>
      )}
    </section>
  );
}

/** A percent as the API takes it: undefined when empty, null when it cannot be. */
function percent(text: string): number | undefined | null {
  if (text.trim() === '') return undefined;
  const v = Number(text);
  return Number.isFinite(v) && v > -100 && v <= 1000 ? v : null;
}
const PROBLEM = 'More than −100, up to 1,000';

/**
 * What a crisis would do to the real portfolio (RM5, ADR 0232): past episodes on today's
 * holdings, a month's shock of SPY and the dollar, hedging the dollar, and net worth after each;
 * and the likeliest way to lose a typed amount (RM6, ADR 0236).
 * An estimate: it advises nothing, and Claude does not read it.
 */
export function StressTab() {
  const [spy, setSpy] = useState('-20');
  const [dollar, setDollar] = useState('');
  const [together, setTogether] = useState(true);
  const [start, setStart] = useState('');
  const [end, setEnd] = useState('');
  const awards = useEmployer().data?.awards ?? [];
  const [employer, setEmployer] = useState(false);
  const [changing, setChanging] = useState<LedgerStressHolding | null>(null);
  const [loss, setLoss] = useState(LOSS);
  const [spyPct, usdPct] = [percent(spy), percent(dollar)];
  const whole = start !== '' && end !== '' && start < end;
  const query = useLedgerStress(
    useDebounced({
      spy_pct: spyPct ?? undefined,
      usd_pct: usdPct ?? undefined,
      together,
      loss: lossOf(loss) ?? undefined,
      loss_unit: loss.unit,
      over: loss.over,
      ...(employer && awards.length > 0 && { employer: true }),
      ...(whole && { start, end }),
    }),
  );
  // The last answer stays under an error: the fields to correct are in it.
  const [last, setLast] = useState<LedgerStress>();
  if (query.data !== undefined && query.data !== last) setLast(query.data);
  const data = query.data ?? last;
  return (
    <div aria-label="Stress">
      {awards.length > 0 && (
        <>
          <label className={panel.check}>
            <input
              type="checkbox"
              checked={employer}
              onChange={(e) => {
                setEmployer(e.target.checked);
              }}
            />
            With your employer’s shares
          </label>
          <p className={styles.note}>Only what vested, before the tax of selling it.</p>
        </>
      )}
      <Failed error={query.error} />
      {query.isLoading && <Skeleton label="Reading the stress tests…" />}
      <Warnings of={data?.warnings} />
      {data !== undefined && data.holdings.length === 0 && (
        <p className={styles.note}>No security held: add a trade or an opening lot.</p>
      )}
      {data !== undefined && data.holdings.length > 0 && (
        <>
          <Episodes data={data} start={start} end={end} onStart={setStart} onEnd={setEnd} />
          <section className={styles.section} aria-label="A shock">
            <h2 className={styles.heading}>A month&apos;s shock</h2>
            <p className={styles.note}>
              A month in which SPY (in dollars) or the dollar (in shekels) moves this much, each
              holding as it did on average in such months of the last 20 years. The second row reads
              only SPY&apos;s worst fifth of months, and can come out milder.
            </p>
            <div className={styles.bar}>
              <label className={styles.field}>
                SPY moves
                <NumberInput
                  unit="%"
                  step="any"
                  value={spy}
                  problem={spyPct === null ? PROBLEM : null}
                  onChange={(e) => {
                    setSpy(e.target.value);
                  }}
                />
              </label>
              <label className={styles.field}>
                Dollar moves
                <NumberInput
                  unit="%"
                  step="any"
                  value={dollar}
                  problem={usdPct === null ? PROBLEM : null}
                  onChange={(e) => {
                    setDollar(e.target.value);
                  }}
                />
              </label>
              <label className={panel.check}>
                <input
                  type="checkbox"
                  checked={together}
                  onChange={(e) => {
                    setTogether(e.target.checked);
                  }}
                />
                The one left empty follows the other
              </label>
            </div>
            {data.shock === null ? (
              <p className={styles.note}>
                {spyPct == null && usdPct == null
                  ? 'Type a move of SPY, of the dollar or of both.'
                  : 'Not computed: too little history of SPY, the dollar or your holdings.'}
              </p>
            ) : (
              <ShockResult data={data} shock={data.shock} />
            )}
          </section>
          <ReverseStress data={data} loss={loss} onLoss={setLoss} />
          <WithApartment data={data} />
          <Hedging data={data} />
          <StandIns data={data} onChange={setChanging} />
        </>
      )}
      {changing !== null && (
        <StandInDialog
          holding={changing}
          onClose={() => {
            setChanging(null);
          }}
        />
      )}
    </div>
  );
}
