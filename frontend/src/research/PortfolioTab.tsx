import { useState } from 'react';

import { errorText } from '../api/client.ts';
import {
  usePortfolio,
  type ConstrainedPoint,
  type PortfolioName,
  type PortfolioPoint,
} from '../api/sectors.ts';
import { datesIn } from '../components/calendar.ts';
import { format } from '../components/formatNumber.ts';
import { LearnLink } from '../components/LearnLink.tsx';
import { useSettingsStore } from '../store/settingsStore.ts';
import { CONSTRAINED_NAMES } from './methodNames.ts';
import { ESTIMATORS } from '../store/quantSettings.ts';
import { FrontierChart } from './FrontierChart.tsx';
import { GroupSelect } from './GroupSelect.tsx';
import styles from './Research.module.css';
import { Survivorship } from './Survivorship.tsx';

const NAMES: Record<PortfolioName, string> = {
  equal: '1/N',
  min_variance: 'Minimum variance',
  optimum: 'Mean-variance',
  tangency: 'Tangency',
  erc: 'Equal risk (ERC)',
  hrp: 'Hierarchical (HRP)',
};
const LEVELS = [0.95, 0.99];

/** Against 1/N net of costs, in words. */
function versusNet(p: ConstrainedPoint): string {
  if (p.name === 'equal') return 'The benchmark';
  const beats = p.walked?.beats_equal;
  if (p.walked === null) return p.name === 'mad' ? 'In the ETF lab' : 'Not enough data';
  return beats === true ? 'Beats 1/N' : beats === false ? 'Does not beat 1/N' : 'Not enough data';
}

/** Against 1/N out of sample, in words: never by colour alone. */
function versus(p: PortfolioPoint): string {
  const beats = p.walked?.beats_equal;
  if (p.name === 'equal') return 'The benchmark';
  return beats === true ? 'Beats 1/N' : beats === false ? 'Does not beat 1/N' : 'Not enough data';
}

/**
 * Optimal weights (QB2a, ADR 0143): the sector ETFs with the market, or one group, on Settings ›
 * Quant's covariance: the in-sample frontier with 1/N, minimum variance, the mean-variance
 * optimum, tangency, ERC and HRP; each one's numbers in sample and walked forward against 1/N; its
 * weights and each holding's part of the VaR and the ES. Candidates for study, not trades.
 */
export function PortfolioTab({ onEtfs }: { onEtfs: () => void }) {
  const quant = useSettingsStore((s) => s.quant);
  const [group, setGroup] = useState('');
  const [others, setOthers] = useState(false);
  const [level, setLevel] = useState(0.95);
  const [picked, setPicked] = useState<PortfolioName>('min_variance');
  const query = usePortfolio({
    group,
    others,
    window: quant.cov_window,
    estimator: quant.cov_estimator,
    lambda: quant.ewma_lambda,
    riskAversion: quant.risk_aversion,
    mean: quant.mean,
    level,
    limits: {
      cap: quant.cap,
      l1_limit: quant.l1_limit,
      l2: quant.l2,
      turnover_cost: quant.turnover_cost,
    },
  });
  const data = query.data;
  const period = data?.grid === 'weekly' ? 'week' : 'day';
  const shown = data?.points.find((p) => p.name === picked && p.weights !== null);
  const winners = data?.points.filter((p) => p.walked?.beats_equal === true) ?? [];
  const judged = data?.points.filter((p) => p.walked?.beats_equal != null) ?? [];

  return (
    <>
      <div className={styles.bar}>
        <GroupSelect
          label="Set"
          all="The sector ETFs and the market"
          value={group}
          onChange={setGroup}
        />
        {group === '' && (
          <label className={styles.field}>
            <input
              type="checkbox"
              checked={others}
              onChange={(event) => {
                setOthers(event.target.checked);
              }}
            />
            Add the other markets&apos; indexes
          </label>
        )}
        <label className={styles.field}>
          VaR level
          <select
            value={level}
            onChange={(event) => {
              setLevel(Number(event.target.value));
            }}
          >
            {LEVELS.map((l) => (
              <option key={l} value={l}>
                {format(l, 'fraction')}
              </option>
            ))}
          </select>
        </label>
      </div>
      <div className={styles.page}>
        {query.isError && (
          <p className={styles.error} role="alert">
            {errorText(query.error)}
          </p>
        )}
        {data !== undefined && (
          <>
            {data.missing.length > 0 && (
              <p className={styles.note} role="status">
                Still downloading: {data.missing.join(', ')}.
              </p>
            )}
            {data.failed.length > 0 && (
              <p className={styles.error} role="alert">
                No daily bars could be loaded for {data.failed.join(', ')}.
              </p>
            )}
            <p className={styles.warning} role="note">
              <strong>In sample:</strong> the frontier and every portfolio&apos;s first numbers are
              fitted to the same returns they are scored on, so they look better than they will be.
              The walked-forward columns estimate on the past window only and hold the next month;
              those are the ones to compare with 1/N. Candidates to study, not a recommendation to
              buy.
            </p>
            {data.survivorship && <Survivorship onEtfs={onEtfs} />}
            {data.ill_conditioned && (
              <p className={styles.warning} role="note">
                <strong>Unstable:</strong> the covariance&apos;s condition number is{' '}
                {format(data.condition, 'count')}, so a small change in the returns moves the
                optimal weights a lot. Try Ledoit-Wolf, a longer window or fewer symbols.
              </p>
            )}
            {data.grid === 'weekly' && (
              <p className={styles.note} role="note">
                Weekly returns: this set mixes exchanges that trade on different days, so each
                symbol&apos;s last close of the week is compared.
              </p>
            )}
            {data.note !== null ? (
              <p className={styles.note}>{data.note}.</p>
            ) : (
              <>
                <FrontierChart
                  vol={data.frontier_vol}
                  mean={data.frontier_mean}
                  marks={data.points.flatMap((p) =>
                    p.in_sample?.vol != null && p.in_sample.mean != null
                      ? [{ name: NAMES[p.name], vol: p.in_sample.vol, mean: p.in_sample.mean }]
                      : [],
                  )}
                  label={`The in-sample efficient frontier of ${format(data.symbols.length, 'count')} symbols over ${format(data.periods, 'count')} ${period}s, with 1/N, minimum variance, the mean-variance optimum, tangency, ERC and HRP`}
                />
                <p className={styles.note} role="status">
                  {judged.length === 0
                    ? 'Too few returns yet to walk any portfolio forward against 1/N.'
                    : winners.length === 0
                      ? `Out of sample none of the ${format(judged.length, 'count')} methods beat 1/N's Sharpe ratio over this window.`
                      : `Out of sample ${winners.map((p) => NAMES[p.name]).join(', ')} beat 1/N's Sharpe ratio; ${format(judged.length - winners.length, 'count')} of ${format(judged.length, 'count')} did not. Gross of costs, over one history.`}
                </p>
                <div
                  className={styles.matrixFrame}
                  tabIndex={0}
                  role="region"
                  aria-label="Portfolios"
                >
                  <table className={styles.table} aria-label="Portfolios against 1/N">
                    <thead>
                      <tr>
                        <td />
                        <th scope="colgroup" colSpan={3}>
                          In sample
                        </th>
                        <th scope="colgroup" colSpan={4}>
                          Walked forward, gross of costs
                        </th>
                        <th scope="colgroup" colSpan={2}>
                          Normal, a {period}
                        </th>
                        <th scope="colgroup" colSpan={2}>
                          Filtered historical
                        </th>
                      </tr>
                      <tr>
                        <th scope="col">Portfolio</th>
                        <th scope="col">Return/yr</th>
                        <th scope="col">Vol/yr</th>
                        <th scope="col">Sharpe</th>
                        <th scope="col">Return/yr</th>
                        <th scope="col">Vol/yr</th>
                        <th scope="col">Sharpe</th>
                        <th scope="col">Against 1/N</th>
                        <th scope="col">VaR</th>
                        <th scope="col">ES</th>
                        <th scope="col">VaR</th>
                        <th scope="col">ES</th>
                      </tr>
                    </thead>
                    <tbody>
                      {data.points.map((p) => (
                        <tr key={p.name}>
                          <th scope="row">
                            {p.weights === null ? (
                              NAMES[p.name]
                            ) : (
                              <button
                                type="button"
                                className={styles.link}
                                aria-pressed={p.name === picked}
                                onClick={() => {
                                  setPicked(p.name);
                                }}
                              >
                                {NAMES[p.name]}
                              </button>
                            )}
                          </th>
                          {p.weights === null ? (
                            <td colSpan={11} className={styles.note}>
                              Undefined: no portfolio on the frontier has a positive Sharpe ratio
                              (the minimum variance&apos;s mean is not above zero).
                            </td>
                          ) : (
                            <>
                              <td>{format(p.in_sample?.mean, 'fraction')}</td>
                              <td>{format(p.in_sample?.vol, 'fraction')}</td>
                              <td>{format(p.in_sample?.sharpe, 'ratio')}</td>
                              <td>{format(p.walked?.mean, 'fraction')}</td>
                              <td>{format(p.walked?.vol, 'fraction')}</td>
                              <td>{format(p.walked?.sharpe, 'ratio')}</td>
                              <td>{versus(p)}</td>
                              <td>{format(p.normal?.var, 'fraction')}</td>
                              <td>{format(p.normal?.es, 'fraction')}</td>
                              <td>{format(p.historical?.var, 'fraction')}</td>
                              <td>{format(p.historical?.es, 'fraction')}</td>
                            </>
                          )}
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
                {data.constrained.length > 0 && (
                  <>
                    <h3 className={styles.subhead}>Under constraints, net of costs</h3>
                    <div
                      className={styles.matrixFrame}
                      tabIndex={0}
                      role="region"
                      aria-label="Constrained portfolios"
                    >
                      <table
                        className={styles.table}
                        aria-label="Constrained portfolios against 1/N"
                      >
                        <thead>
                          <tr>
                            <td />
                            <th scope="colgroup" colSpan={4}>
                              In sample
                            </th>
                            <th scope="colgroup" colSpan={6}>
                              Walked forward, net of costs
                            </th>
                          </tr>
                          <tr>
                            <th scope="col">Portfolio</th>
                            <th scope="col">Return/yr</th>
                            <th scope="col">Vol/yr</th>
                            <th scope="col">Sharpe</th>
                            <th scope="col">Holdings</th>
                            <th scope="col">Return/yr</th>
                            <th scope="col">Vol/yr</th>
                            <th scope="col">Sharpe</th>
                            <th scope="col">Turnover/yr</th>
                            <th scope="col">Costs/yr</th>
                            <th scope="col">Against 1/N</th>
                          </tr>
                        </thead>
                        <tbody>
                          {data.constrained.map((p) => (
                            <tr key={p.name}>
                              <th scope="row">
                                {CONSTRAINED_NAMES[p.name]}
                                {p.walked?.ruined && ' · Ruined'}
                              </th>
                              <td>{format(p.in_sample.mean, 'fraction')}</td>
                              <td>{format(p.in_sample.vol, 'fraction')}</td>
                              <td>{format(p.in_sample.sharpe, 'ratio')}</td>
                              <td>{format(p.holdings, 'ratio')}</td>
                              <td>{format(p.walked?.mean, 'fraction')}</td>
                              <td>{format(p.walked?.vol, 'fraction')}</td>
                              <td>{format(p.walked?.sharpe, 'ratio')}</td>
                              <td>{format(p.walked?.turnover, 'fraction')}</td>
                              <td>{format(p.walked?.cost, 'fraction')}</td>
                              <td>{versusNet(p)}</td>
                            </tr>
                          ))}
                        </tbody>
                      </table>
                    </div>
                    <div
                      className={styles.matrixFrame}
                      tabIndex={0}
                      role="region"
                      aria-label="Constrained weights"
                    >
                      <table
                        className={styles.table}
                        aria-label="The constrained portfolios' weights"
                      >
                        <thead>
                          <tr>
                            <th scope="col">Symbol</th>
                            {data.constrained.map((p) => (
                              <th key={p.name} scope="col">
                                {CONSTRAINED_NAMES[p.name]}
                              </th>
                            ))}
                          </tr>
                        </thead>
                        <tbody>
                          {data.symbols.map((s, i) => (
                            <tr key={s.symbol}>
                              <th scope="row">{s.display}</th>
                              {data.constrained.map((p) => (
                                <td key={p.name}>{format(p.weights[i], 'fraction')}</td>
                              ))}
                            </tr>
                          ))}
                        </tbody>
                      </table>
                    </div>
                    <p className={styles.note}>
                      Each walk pays Settings › Backtests&apos; commission and slippage,{' '}
                      {format(data.cost, 'fraction')} of every trade&apos;s value, and{' '}
                      {format(data.borrow, 'fraction')} a year on the short legs (a book whose value
                      reaches zero is Ruined: −100%, flat after), as the weights are re-estimated
                      each month and drift between; holdings are 1/Σw², the effective number of
                      symbols held. The limits are Settings › Quant&apos;s; every setting at once,
                      judged by the deflated Sharpe, is in the ETF lab.{' '}
                      <LearnLink target="constrained-portfolios">Constrained portfolios</LearnLink>
                    </p>
                  </>
                )}
                {shown?.weights != null && (
                  <div
                    className={styles.matrixFrame}
                    tabIndex={0}
                    role="region"
                    aria-label="Holdings"
                  >
                    <table
                      className={styles.table}
                      aria-label={`${NAMES[shown.name]}: weights and each holding's part of the risk`}
                    >
                      <thead>
                        <tr>
                          <th scope="col">{NAMES[shown.name]}</th>
                          <th scope="col">Weight</th>
                          <th scope="col">Part of the VaR</th>
                          <th scope="col">Part of the ES</th>
                          <th scope="col">Part of the FHS VaR</th>
                          <th scope="col">Part of the FHS ES</th>
                        </tr>
                      </thead>
                      <tbody>
                        {data.symbols.map((s, i) => (
                          <tr key={s.symbol}>
                            <th scope="row">{s.display}</th>
                            <td>{format(shown.weights?.[i], 'fraction')}</td>
                            <td>{format(shown.normal?.component[i], 'fraction')}</td>
                            <td>{format(shown.normal?.component_es[i], 'fraction')}</td>
                            <td>{format(shown.historical?.component[i], 'fraction')}</td>
                            <td>{format(shown.historical?.component_es[i], 'fraction')}</td>
                          </tr>
                        ))}
                      </tbody>
                    </table>
                  </div>
                )}
                <p className={styles.note}>
                  {ESTIMATORS.find(([id]) => id === data.estimator)?.[1]}
                  {data.estimator === 'hybrid' &&
                    data.grid === 'weekly' &&
                    ' (on weekly returns its volatilities are close-to-close, so this is Ledoit-Wolf)'}{' '}
                  covariance of {format(data.periods, 'count')} {data.grid} returns to{' '}
                  {data.as_of === null ? '—' : datesIn(data.as_of)}
                  {data.shrinkage !== null &&
                    `, shrunk ${format(data.shrinkage, 'fraction')} toward constant correlation`}
                  ; condition number {format(data.condition, 'count')}. The mean is{' '}
                  {data.mean_shrinkage === null
                    ? "the sample's"
                    : `Bayes-Stein's, ${format(data.mean_shrinkage, 'fraction')} of the way to the minimum variance portfolio's`}
                  . Tangency&apos;s in-sample Sharpe ratio a year is{' '}
                  {format(data.sharpe_max, 'ratio')}
                  {data.sharpe_max !== null &&
                    `; less its bias (Kan and Zhou, a guide with a shrunk mean or covariance) ${data.sharpe_unbiased === null ? 'nothing is left' : `about ${format(data.sharpe_unbiased, 'ratio')}`}`}
                  . The VaR and the ES are a {period}&apos;s loss at{' '}
                  {format(data.level, 'fraction')}, normal and by filtered historical simulation;
                  each holding&apos;s parts add up to them. Explained, with the formulas, in{' '}
                  <LearnLink target="portfolio-optimization">Portfolio optimization</LearnLink>.
                </p>
              </>
            )}
          </>
        )}
      </div>
    </>
  );
}
