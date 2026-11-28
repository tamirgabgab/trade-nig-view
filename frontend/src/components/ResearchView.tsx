import { useState } from 'react';

import { useAssistantInfo, type Effort, type ModelId, type Usage } from '../api/assistant.ts';
import { errorText } from '../api/client.ts';
import { explainResearch, type ResearchResult } from '../api/research.ts';
import type { Strategy } from '../api/strategies.ts';
import f from './ForecastPanel.module.css';
import { formatPercent, formatPrice } from './formatNumber.ts';
import { LuckHistogram } from './LuckHistogram.tsx';
import styles from './StrategyPanel.module.css';

const pct = (v: number | null | undefined) =>
  v === null || v === undefined ? '—' : formatPercent(v * 100);
const EFFORTS: Effort[] = ['low', 'medium', 'high'];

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
  const [model, setModel] = useState<ModelId>('claude-opus-5-5');
  const [effort, setEffort] = useState<Effort>('medium');
  const [pending, setPending] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [usage, setUsage] = useState<Usage | null>(null);
  const better = r.variations.filter((v) => v.total_return > r.strategy.total_return).length;

  const explain = () => {
    setPending(true);
    setError(null);
    explainResearch({ research: r, strategy, model, effort }).then(
      (e) => {
        setUsage(e.usage);
        onExplained(e.text);
        setPending(false);
      },
      (e: unknown) => {
        setError(errorText(e));
        setPending(false);
      },
    );
  };

  return (
    <section className={styles.answer} aria-label="Research results">
      <p>{r.summary}</p>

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
              <td>{pct(y.strategy)}</td>
              <td>{pct(y.buy_and_hold)}</td>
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
              <th scope="row">{formatPrice(c.cost_pct, 2)}%</th>
              <td>{pct(c.total_return)}</td>
              <td>{pct(c.cagr)}</td>
            </tr>
          ))}
        </tbody>
      </table>
      <p className={f.note}>
        {r.break_even_cost_pct === null
          ? 'Still profitable at the highest cost tried.'
          : r.break_even_cost_pct === 0
            ? 'Not profitable even without costs.'
            : `The profit is gone at about ${formatPrice(r.break_even_cost_pct, 3)}% a fill.`}
      </p>

      <h4 className={styles.subheading}>Variations</h4>
      <p className={f.note}>
        {r.variations.length} variations tried (each number moved by 10%, 25% and 50%), {better} did
        better than this run.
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
                <td>{pct(v.total_return)}</td>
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
                  <th scope="row">{w.symbol}</th>
                  {w.note === null || w.note === undefined ? (
                    <>
                      <td>{pct(w.cagr)}</td>
                      <td>{pct(w.buy_and_hold_cagr)}</td>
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
              <th scope="row">{g.regime.replace('_', ' ')}</th>
              <td>{g.trades}</td>
              <td>{pct(g.avg_return)}</td>
              <td>{pct(g.share_of_bars)}</td>
            </tr>
          ))}
        </tbody>
      </table>

      <h4 className={styles.subheading}>Luck check</h4>
      {r.luck ? <LuckHistogram luck={r.luck} /> : <p className={f.note}>{r.luck_note}</p>}

      <h4 className={styles.subheading}>In words</h4>
      {explanation !== null && <p className={styles.explanation}>{explanation}</p>}
      {info?.enabled === false ? (
        <p className={f.note}>Claude is off: put ANTHROPIC_API_KEY in .env to have it explained.</p>
      ) : (
        <div className={styles.actions}>
          <label className={f.field}>
            Model
            <select
              className={f.select}
              value={model}
              onChange={(event) => {
                setModel(info?.models.find((m) => m.id === event.target.value)?.id ?? model);
              }}
            >
              {info?.models.map((m) => (
                <option key={m.id} value={m.id}>
                  {m.label}
                </option>
              ))}
            </select>
          </label>
          <label className={f.field}>
            Effort
            <select
              className={f.select}
              value={effort}
              onChange={(event) => {
                setEffort(EFFORTS.find((e) => e === event.target.value) ?? effort);
              }}
            >
              {EFFORTS.map((e) => (
                <option key={e} value={e}>
                  {e}
                </option>
              ))}
            </select>
          </label>
          <button type="button" className={f.button} disabled={pending} onClick={explain}>
            Explain in words
          </button>
        </div>
      )}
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
      {usage !== null && (
        <p className={f.note}>
          {formatPrice(usage.input_tokens, 0)} in · {formatPrice(usage.output_tokens, 0)} out
          {usage.cost_usd === null
            ? ''
            : usage.cost_usd < 0.01
              ? ' · under $0.01'
              : ` · about $${formatPrice(usage.cost_usd, 2)}`}
        </p>
      )}
    </section>
  );
}
