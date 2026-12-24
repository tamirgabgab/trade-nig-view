import { useState } from 'react';

import { useAssistantInfo, type Usage } from '../api/assistant.ts';
import { errorText } from '../api/client.ts';
import { explainResearch, type ResearchResult } from '../api/research.ts';
import type { Strategy } from '../api/strategies.ts';
import { CalcNote } from './CalcNote.tsx';
import { ClaudeOptions } from './ClaudeOptions.tsx';
import { ClaudeMeter } from './ClaudeMeter.tsx';
import { usageText } from './claudeUsage.ts';
import f from './ForecastPanel.module.css';
import { format, formatFraction, formatPercent, formatPrice } from './formatNumber.ts';
import { LuckHistogram } from './LuckHistogram.tsx';
import styles from './StrategyPanel.module.css';
import { datesIn } from './calendar.ts';
import { ClaudeOff } from './ClaudeOff.tsx';
import { Button } from './Button.tsx';
import { symbolName } from './symbolName.ts';
import { useClaudeChoice } from './useClaudeChoice.ts';

/**
 * A research's results (C2): the template summary, then each check as a table, the luck check
 * as a histogram, and Claude's reading of the numbers on request (in English, with its cost).
 */
export function ResearchView({
  result: r,
  strategy,
  explanation,
  onExplained,
}: {
  result: ResearchResult;
  strategy: Strategy;
  explanation: string | null;
  onExplained: (text: string) => void;
}) {
  const info = useAssistantInfo().data;
  const { model, effort, setModel, setEffort } = useClaudeChoice('research');
  const [pending, setPending] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [usage, setUsage] = useState<Usage | null>(null);
  const better = r.variations.filter((v) => v.total_return > r.strategy.total_return).length;
  // With interest on idle cash the profit counted is the part above it (BT1).
  const paid = r.calc.cash_interest && r.calc.risk_free_pct > 0;
  const over = paid ? ' above what idle cash alone earned' : '';
  const label = (id: string) => info?.models.find((m) => m.id === id)?.label ?? id;

  const explain = () => {
    setPending(true);
    setError(null);
    explainResearch({ research: r, strategy, model, effort })
      .then(
        (e) => {
          setUsage(e.usage);
          onExplained(e.text);
        },
        (e: unknown) => {
          setError(errorText(e));
        },
      )
      .finally(() => {
        setPending(false);
      });
  };

  return (
    <section className={styles.answer} aria-label="Research results">
      <p>{datesIn(r.summary)}</p>
      <CalcNote calc={r.calc} />

      <h4 className={styles.subheading}>By year</h4>
      <table className={f.table} aria-label="By year">
        <thead>
          <tr>
            <th scope="col">Year</th>
            <th scope="col">Strategy</th>
            <th scope="col">Buy &amp; hold</th>
            <th scope="col">Trades</th>
          </tr>
        </thead>
        <tbody>
          {r.years.map((y) => (
            <tr key={y.year}>
              <th scope="row">{y.year}</th>
              <td>{formatFraction(y.strategy)}</td>
              <td>{formatFraction(y.buy_and_hold)}</td>
              <td>{y.trades}</td>
            </tr>
          ))}
        </tbody>
      </table>

      <h4 className={styles.subheading}>Costs</h4>
      <table className={f.table} aria-label="Costs">
        <thead>
          <tr>
            <th scope="col">Cost a fill</th>
            <th scope="col">Total return</th>
            <th scope="col">Net annual</th>
          </tr>
        </thead>
        <tbody>
          {r.costs.map((c) => (
            <tr key={c.cost_pct}>
              <th scope="row">{formatPercent(c.cost_pct)}</th>
              <td>{formatFraction(c.total_return)}</td>
              <td>{formatFraction(c.cagr)}</td>
            </tr>
          ))}
        </tbody>
      </table>
      <p className={f.note}>
        {r.break_even_cost_pct === null
          ? `Still profitable${over} at the highest cost tried.`
          : r.break_even_cost_pct === 0
            ? `Not profitable${over} even without commission.`
            : `The profit${over} is gone at about ${format(r.break_even_cost_pct, 'percent')} a fill.`}
      </p>

      <h4 className={styles.subheading}>Variations</h4>
      <p className={f.note}>
        {r.variations.length} variations tried, {better} did better than this run.
      </p>
      <details>
        <summary>All variations</summary>
        <table className={f.table} aria-label="Variations">
          <thead>
            <tr>
              <th scope="col">Number</th>
              <th scope="col">Value</th>
              <th scope="col">Total return</th>
              <th scope="col">Trades</th>
            </tr>
          </thead>
          <tbody>
            {r.variations.map((v) => (
              <tr key={`${v.what} ${String(v.value)}`}>
                <th scope="row">{v.what}</th>
                <td>
                  {formatPrice(v.base, 2)} → {formatPrice(v.value, 2)}
                </td>
                <td>{formatFraction(v.total_return)}</td>
                <td>{v.trades}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </details>

      {r.watchlist.length > 0 && (
        <>
          <h4 className={styles.subheading}>Watchlist</h4>
          <table className={f.table} aria-label="Watchlist">
            <thead>
              <tr>
                <th scope="col">Symbol</th>
                <th scope="col">Net annual</th>
                <th scope="col">Buy &amp; hold</th>
                <th scope="col">Trades</th>
              </tr>
            </thead>
            <tbody>
              {r.watchlist.map((w) => (
                <tr key={w.symbol}>
                  <th scope="row">{symbolName(w.symbol)}</th>
                  {w.note === null || w.note === undefined ? (
                    <>
                      <td>{formatFraction(w.cagr)}</td>
                      <td>{formatFraction(w.buy_and_hold_cagr)}</td>
                      <td>{w.trades}</td>
                    </>
                  ) : (
                    <td colSpan={3}>{w.note}</td>
                  )}
                </tr>
              ))}
            </tbody>
          </table>
        </>
      )}

      <h4 className={styles.subheading}>Market regime when entering</h4>
      <table className={f.table} aria-label="Regimes">
        <thead>
          <tr>
            <th scope="col">Regime</th>
            <th scope="col">Trades</th>
            <th scope="col">Avg trade</th>
            <th scope="col">Of the bars</th>
          </tr>
        </thead>
        <tbody>
          {r.regimes.map((g) => (
            <tr key={g.regime}>
              <th scope="row">{g.regime}</th>
              <td>{g.trades}</td>
              <td>{formatFraction(g.avg_return)}</td>
              <td>{formatFraction(g.share_of_bars)}</td>
            </tr>
          ))}
        </tbody>
      </table>

      {(r.volatility ?? []).length > 0 && (
        <>
          <h4 className={styles.subheading}>Volatility forecast when entering</h4>
          <table className={f.table} aria-label="Volatility">
            <thead>
              <tr>
                <th scope="col">Tercile</th>
                <th scope="col">Trades</th>
                <th scope="col">Avg trade</th>
                <th scope="col">Of the bars</th>
              </tr>
            </thead>
            <tbody>
              {(r.volatility ?? []).map((g) => (
                <tr key={g.tercile}>
                  <th scope="row">{g.tercile}</th>
                  <td>{g.trades}</td>
                  <td>{formatFraction(g.avg_return)}</td>
                  <td>{formatFraction(g.share_of_bars)}</td>
                </tr>
              ))}
            </tbody>
          </table>
          <p className={f.note}>
            The HAR forecast of the volatility at the bar each entry was decided on; the terciles
            split the forecasts of the bars traded.
          </p>
        </>
      )}

      <h4 className={styles.subheading}>Luck check</h4>
      {r.luck ? <LuckHistogram luck={r.luck} /> : <p className={f.note}>{r.luck_note}</p>}

      <h4 className={styles.subheading}>In words</h4>
      {explanation !== null && <p className={styles.explanation}>{explanation}</p>}
      {info?.enabled === false ? (
        <ClaudeOff to="explain it in words" />
      ) : (
        <div className={styles.actions}>
          <ClaudeOptions
            models={info?.models ?? []}
            model={model}
            effort={effort}
            onModel={setModel}
            onEffort={setEffort}
          />
          <Button size="sm" disabled={pending} onClick={explain}>
            Explain in words
          </Button>
        </div>
      )}
      {info?.enabled === true && <ClaudeMeter pending={pending} />}
      {pending && (
        <p className={f.note} role="status">
          Claude is reading the numbers…
        </p>
      )}
      {error !== null && (
        <p className={styles.error} role="alert">
          {error}
        </p>
      )}
      {usage !== null && <p className={f.note}>{usageText(usage, label(usage.model))}</p>}
    </section>
  );
}
