import { useState } from 'react';

import { useRisk, type RiskQuery } from '../api/risk.ts';
import type { RiskDefaults } from '../api/settings.ts';
import { DEFAULT_UNIT_VOLATILITY } from '../api/unitVolatility.ts';
import { barSeconds } from '../chart/visibleRange.ts';
import { useChartStore } from '../store/chartStore.ts';
import { useMyDefaults } from '../store/myDefaultsStore.ts';
import { useReplayStore } from '../store/replayStore.ts';
import { useSettingsStore } from '../store/settingsStore.ts';
import { Fold } from './Fold.tsx';
import { formatBarTime } from './formatClock.ts';
import styles from './ForecastPanel.module.css';
import { LearnLink } from './LearnLink.tsx';
import { MyDefaultButtons } from './MyDefaultButtons.tsx';
import { NumberField } from './NumberField.tsx';
import { RiskControls } from './RiskControls.tsx';
import { RiskDetails } from './RiskDetails.tsx';
import { DEFAULT_RISK_VIEW, nearestLevel, resolveRiskView, riskHorizons } from './riskView.ts';
import { Skeleton } from './Skeleton.tsx';
import { symbolName } from './symbolName.ts';
import { UnitVolatilitySelect } from './UnitVolatilitySelect.tsx';
import { useDisplayTimeZone } from './useDisplayTimeZone.ts';
import { VerdictCard } from './VerdictCard.tsx';
import { riskVerdict } from './verdicts.ts';
import { useChartCurrency } from './useChartCurrency.ts';

const DEFAULT_POSITION = 10_000;
const pickMine = (mine: RiskDefaults | null) => ({
  side: mine?.side ?? DEFAULT_RISK_VIEW.side,
  level: mine?.level ?? DEFAULT_RISK_VIEW.level,
});

/**
 * The Risk tab (P3 R2): VaR and ES of the chart's symbol for the next bar, week and month by four
 * methods, with the backtests; at the last bar or, while replaying, at the cursor. It opens on the
 * VaR picked (G2), the tables folded under it; position, side and confidence open on my defaults
 * (DEF0) when saved.
 */
export function RiskPanel() {
  const zone = useDisplayTimeZone();
  const symbol = useChartStore((s) => s.symbol);
  const interval = useChartStore((s) => s.interval);
  const adjusted = useChartStore((s) => s.adjusted);
  const replaying = useReplayStore((s) => s.mode === 'on' && s.symbol === symbol);
  const cursor = useReplayStore((s) => s.cursor);
  const mine = useMyDefaults((s) => s.risk);
  const levels = useSettingsStore((s) => s.calculations.var_levels);
  const [position, setPosition] = useState(mine?.position ?? DEFAULT_POSITION);
  const [volatility, setVolatility] = useState(DEFAULT_UNIT_VOLATILITY);
  const [picked, setView] = useState({ ...DEFAULT_RISK_VIEW, ...pickMine(mine) });
  // My default changed (read from the server, edited in Settings, reset here): the form follows;
  // the horizon is not part of it and stays.
  const [seen, setSeen] = useState(mine);
  if (seen !== mine) {
    setSeen(mine);
    setPosition(mine?.position ?? DEFAULT_POSITION);
    setView((v) => ({ ...v, ...pickMine(mine) }));
  }
  const query: RiskQuery = {
    symbol,
    interval,
    adjusted,
    origin: replaying && cursor !== null ? barSeconds(cursor) : null,
    volatility,
    levels,
  };
  const result = useRisk(query);
  const risk = result.data;
  const currency = useChartCurrency();
  const chosen = { ...picked, level: nearestLevel(levels, picked.level) };
  const view = risk === undefined ? chosen : resolveRiskView(risk, chosen);
  const verdict = risk === undefined ? null : riskVerdict(risk, view, position, currency);

  return (
    <div className={styles.panel}>
      <div className={styles.settings}>
        <NumberField
          label="Position"
          kind="money"
          unit={currency}
          value={position}
          above={0}
          max={1e12}
          step={1000}
          onCommit={setPosition}
        />
        <UnitVolatilitySelect value={volatility} onChange={setVolatility} />
        <RiskControls
          view={view}
          levels={levels}
          horizons={risk === undefined ? [view.horizon] : riskHorizons(risk)}
          onChange={setView}
        />
        <MyDefaultButtons form="risk" values={{ position, side: view.side, level: view.level }} />
      </div>
      {result.isError ? (
        <p className={styles.empty} role="alert">
          No VaR: {result.error.message}
        </p>
      ) : risk === undefined ? (
        <Skeleton label="Measuring the tails and backtesting…" />
      ) : (
        <>
          {verdict === null ? (
            <h3 className={`${styles.heading} ${styles.section}`}>
              {symbolName(risk.symbol)} at {formatBarTime(risk.lastTime, zone)}
            </h3>
          ) : (
            <VerdictCard
              title={`${symbolName(risk.symbol)} at ${formatBarTime(risk.lastTime, zone)}`}
              verdict={verdict}
            />
          )}
          <Fold id="risk">
            <RiskDetails risk={risk} position={position} currency={currency} view={view} />
          </Fold>
          <p className={`${styles.note} ${styles.section}`}>
            From past bars only (<LearnLink target="value-at-risk">how it is measured</LearnLink>).
            A research tool, not investment advice.
          </p>
        </>
      )}
    </div>
  );
}
