import { chainOf, known, useSettingsStatus, waitsForRestart } from '../api/dataSettings.ts';
import {
  FIRST_YEAR,
  FX_SOURCES,
  PROVIDERS,
  QUOTE_SECONDS,
  RANGES,
  type MarketData,
  type ProviderId,
} from '../store/dataSettings.ts';
import { useSettingsStore } from '../store/settingsStore.ts';
import { Button } from './Button.tsx';
import { formatDay } from './calendar.ts';
import { format } from './formatNumber.ts';
import panel from './IndicatorSettingsPanel.module.css';
import { NumberField } from './NumberField.tsx';
import { SettingChoice } from './SettingChoice.tsx';
import styles from './SettingsDialog.module.css';

const NAMES: Record<ProviderId, string> = { yahoo: 'Yahoo', alpaca: 'Alpaca', tiingo: 'Tiingo' };
const QUOTES = QUOTE_SECONDS.map(String);
const QUOTE_NAMES = Object.fromEntries(
  QUOTE_SECONDS.map((q) => [String(q), `${format(q, 'count')} seconds`]),
);
/** `.env`'s value in a field's unit: whole, at least the field's least. */
const whole = (value: number, least: number) => Math.max(least, Math.round(value));
/** A number of minutes or hours as `.env` gives it (it may hold a part of one). */
const amount = (value: number) => format(value, Number.isInteger(value) ? 'count' : 'number');
const FX_NAMES: Record<MarketData['fx_source'], string> = {
  boi: 'Bank of Israel (Yahoo after its last day)',
  yahoo: 'Yahoo (Bank of Israel before Yahoo’s first day)',
};
const SOURCE_NAMES = { boi: 'Bank of Israel', yahoo: 'Yahoo' } as const;

/**
 * Settings › Market data (DEF5, ADR 0129): where the bars come from and how fresh they are
 * kept. Each provider's key is shown as set or not (never the key); one without a key stays off.
 * The providers and Offline apply after a restart, every other field at once.
 */
export function MarketDataSettings() {
  const status = useSettingsStatus();
  const md = useSettingsStore((s) => s.marketData);
  const setAll = useSettingsStore((s) => s.set);
  const set = (patch: Partial<MarketData>) => {
    setAll({ marketData: { ...md, ...patch } });
  };
  const s = status.data;
  if (s === undefined) {
    return (
      <p className={styles.hint} role="status">
        {status.isError ? 'Could not read the providers’ status.' : 'Reading the providers…'}
      </p>
    );
  }
  const chain = chainOf(md, s);
  const keyOf = (id: ProviderId) => s.providers.find((p) => p.id === id);
  const move = (at: number, by: -1 | 1) => {
    const next = [...chain];
    const [moved] = next.splice(at, 1);
    if (moved === undefined) return;
    next.splice(at + by, 0, moved);
    set({ providers: next });
  };
  const toggle = (id: ProviderId, on: boolean) => {
    set({ providers: on ? [...chain, id] : chain.filter((p) => p !== id) });
  };
  const ordered = [...chain, ...PROVIDERS.filter((p) => !chain.includes(p))];
  const rate = s.usd_ils;
  const year = new Date().getFullYear();

  return (
    <>
      {waitsForRestart(md, s) && (
        <p className={`${styles.hint} ${styles.notice}`} role="status">
          The providers and Offline apply after a restart of ChartLab.
        </p>
      )}
      <fieldset className={styles.group}>
        <legend className={panel.label}>Providers, in order</legend>
        <ol className={styles.providers} aria-label="Providers">
          {ordered.map((id) => {
            const p = keyOf(id);
            const at = chain.indexOf(id);
            const missing = p?.key === 'not set';
            return (
              <li key={id}>
                <label className={panel.check}>
                  <input
                    type="checkbox"
                    checked={at >= 0}
                    // One provider at least; one without a key stays off.
                    disabled={(at >= 0 && chain.length === 1) || (at < 0 && missing)}
                    onChange={(event) => {
                      toggle(id, event.target.checked);
                    }}
                  />
                  {NAMES[id]}
                </label>
                <span className={styles.hint}>
                  {p?.key === 'none' ? 'No key needed' : p?.key === 'set' ? 'Key set' : 'No key: '}
                  {missing && p.command !== null && <code>{p.command}</code>}
                </span>
                {at >= 0 && (
                  <span className={styles.actions}>
                    <Button
                      variant="ghost"
                      aria-label={`Move ${NAMES[id]} up`}
                      disabled={at === 0}
                      onClick={() => {
                        move(at, -1);
                      }}
                    >
                      ↑
                    </Button>
                    <Button
                      variant="ghost"
                      aria-label={`Move ${NAMES[id]} down`}
                      disabled={at === chain.length - 1}
                      onClick={() => {
                        move(at, 1);
                      }}
                    >
                      ↓
                    </Button>
                  </span>
                )}
              </li>
            );
          })}
        </ol>
        {md.providers !== null && (
          <Button
            variant="ghost"
            onClick={() => {
              set({ providers: null });
            }}
          >
            Use .env’s order (
            {known(s.defaults.providers)
              .map((id) => NAMES[id])
              .join(', ')}
            )
          </Button>
        )}
      </fieldset>
      <label className={panel.check}>
        <input
          type="checkbox"
          checked={md.offline || s.offline_forced}
          disabled={s.offline_forced}
          onChange={(event) => {
            set({ offline: event.target.checked });
          }}
        />
        Offline (the committed fixtures only)
      </label>
      {s.offline_forced && (
        <p className={styles.hint}>
          <code>OFFLINE=1</code> is set in the environment, so Offline is on whatever this says.
        </p>
      )}
      <fieldset className={styles.group}>
        <legend className={panel.label}>Freshness</legend>
        <SettingChoice
          id="market-quotes"
          label="Watchlist prices every"
          value={String(md.quotes_s)}
          all={QUOTES}
          names={QUOTE_NAMES}
          onChange={(q) => {
            const quotes = QUOTE_SECONDS.find((x) => String(x) === q);
            if (quotes !== undefined) set({ quotes_s: quotes });
          }}
        />
        <div className={styles.fields}>
          <NumberField
            label="Minute bars cached (seconds)"
            text="Minute bars cached"
            unit="s"
            kind="count"
            value={md.minute_cache_s}
            min={RANGES.minute_cache_s[0]}
            max={RANGES.minute_cache_s[1]}
            step={10}
            onCommit={(v) => {
              set({ minute_cache_s: Math.round(v) });
            }}
          />
          <NumberField
            label="Other bars cached (minutes)"
            text="Other bars cached"
            unit="min"
            kind="count"
            value={md.bars_cache_min ?? whole(s.defaults.refresh_s / 60, RANGES.bars_cache_min[0])}
            min={RANGES.bars_cache_min[0]}
            max={RANGES.bars_cache_min[1]}
            step={1}
            onCommit={(v) => {
              set({ bars_cache_min: Math.round(v) });
            }}
          />
          <NumberField
            label="Bank of Israel series kept (hours)"
            text="Bank of Israel series kept"
            unit="h"
            kind="count"
            value={md.macro_hours ?? whole(s.defaults.macro_s / 3600, RANGES.macro_hours[0])}
            min={RANGES.macro_hours[0]}
            max={RANGES.macro_hours[1]}
            step={1}
            onCommit={(v) => {
              set({ macro_hours: Math.round(v) });
            }}
          />
          <NumberField
            label="Headlines every (minutes)"
            text="Headlines every"
            unit="min"
            kind="count"
            value={md.news_min}
            min={RANGES.news_min[0]}
            max={RANGES.news_min[1]}
            step={1}
            onCommit={(v) => {
              set({ news_min: Math.round(v) });
            }}
          />
          <NumberField
            label="Background checks every (minutes)"
            text="Background checks every"
            unit="min"
            kind="count"
            value={md.background_min}
            min={RANGES.background_min[0]}
            max={RANGES.background_min[1]}
            step={1}
            onCommit={(v) => {
              set({ background_min: Math.round(v) });
            }}
          />
        </div>
        {md.bars_cache_min !== null && (
          <Button
            variant="ghost"
            onClick={() => {
              set({ bars_cache_min: null });
            }}
          >
            Use .env’s ({amount(s.defaults.refresh_s / 60)} min)
          </Button>
        )}
        {md.macro_hours !== null && (
          <Button
            variant="ghost"
            onClick={() => {
              set({ macro_hours: null });
            }}
          >
            Use .env’s ({amount(s.defaults.macro_s / 3600)} h)
          </Button>
        )}
      </fieldset>
      <fieldset className={styles.group}>
        <legend className={panel.label}>Backfill from</legend>
        <div className={styles.fields}>
          {(['h1', 'm5', 'm1'] as const).map((k) => (
            <NumberField
              key={k}
              label={`${k === 'h1' ? '1h' : k === 'm5' ? '5m' : '1m'} bars from`}
              kind="year"
              value={md.backfill_from[k]}
              min={FIRST_YEAR}
              max={year}
              step={1}
              onCommit={(v) => {
                set({ backfill_from: { ...md.backfill_from, [k]: Math.round(v) } });
              }}
            />
          ))}
        </div>
        <p className={styles.hint}>
          The first year the backfill reaches for; bars already kept stay.
        </p>
      </fieldset>
      <fieldset className={styles.group}>
        <legend className={panel.label}>Dollar rate</legend>
        <SettingChoice
          id="market-fx"
          label="Dollar rate source"
          value={md.fx_source}
          all={FX_SOURCES}
          names={FX_NAMES}
          onChange={(fx_source) => {
            set({ fx_source });
          }}
        />
        <p className={styles.hint} role="status">
          {rate === null
            ? 'USD/ILS: no rate kept yet.'
            : `USD/ILS ${format(rate.rate, 'fx')} on ${formatDay(rate.day)} (${SOURCE_NAMES[rate.source]})`}
        </p>
        <p className={styles.hint}>
          A plan never edited follows it; a plan takes it on its first edit and keeps it (one saved
          before keeps the source it had: Reset the plan to follow this). Paper accounts and
          Evaluation keep the Bank of Israel’s official rate.
        </p>
      </fieldset>
    </>
  );
}
