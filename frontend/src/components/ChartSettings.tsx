import { useLedgerAccounts } from '../api/ledger.ts';
import { INTERVALS } from '../api/bars.ts';
import { instanceLabel, useIndicatorList } from '../api/indicators.ts';
import { CHART_TYPES, LINE_SOURCES, SCALE_MODES } from '../chart/chartTypes.ts';
import { readChartTheme } from '../chart/theme.ts';
import {
  BARS_AT_OPEN,
  CHART_DEFAULTS,
  CROSSHAIRS,
  GRID_LINES,
  LANE_STYLES,
  LEGEND_VALUES,
  RIGHT_MARGIN,
  SMALL_HEIGHT,
  SMALL_WIDTH,
  SPLIT,
  type ChartDefaults,
  PROFILE_ROWS_RANGE,
  PROFILE_WIDTH_RANGE,
  VALUE_AREA_RANGE,
  type DefaultChart,
  type MarkSwitch,
} from '../store/chartDefaults.ts';
import { useSettingsStore } from '../store/settingsStore.ts';
import { Button } from './Button.tsx';
import { resetDefaultChart, saveDefaultChart } from './defaultChartActions.ts';
import panel from './IndicatorSettingsPanel.module.css';
import { NumberField } from './NumberField.tsx';
import { SettingChoice } from './SettingChoice.tsx';
import styles from './SettingsDialog.module.css';
import { useTerminal } from './useShownTheme.ts';

const names = <T extends string>(list: readonly { id: T; label: string }[]) =>
  Object.fromEntries(list.map((t) => [t.id, t.label])) as Record<T, string>;

/**
 * Settings › Chart: how every chart looks (the candle colours, the last-price line, the volume,
 * and DEF4's grid, crosshair, legend values, view, session breaks and countdown), the grid of
 * charts, and what a new chart opens with (ETH, ADJ and the default chart, ADR 0125).
 */
/** LP2's markers: the calendar's events of the symbol, and your trades in it. */
const MARKS: [MarkSwitch, string][] = [
  ['earnings', 'Earnings (E)'],
  ['dividends', 'Dividends, on the ex-date (D)'],
  ['splits', 'Splits (S)'],
  ['halfDays', 'Half days (H)'],
  ['journal', 'My journal’s fills and exits'],
  ['paper', 'The paper accounts’ entries and exits'],
  ['alerts', 'Alert lines'],
  ['ledger', 'My real trades and average cost'],
];

export function ChartSettings() {
  const settings = useSettingsStore();
  const chart = settings.chart;
  // XY16: a switch per real account (a Model portfolio is not on the chart)
  const realAccounts = (useLedgerAccounts().data ?? []).filter((a) => a.kind !== 'model');
  const small = chart.smallChart;
  const theme = readChartTheme();
  const terminal = useTerminal();
  const edit = (change: Partial<ChartDefaults>) => {
    settings.set({ chart: { ...chart, ...change } });
  };
  return (
    <>
      <div className={styles.colors}>
        <span className={panel.label}>Candles</span>
        <label className={styles.color}>
          <input
            type="color"
            className={panel.color}
            disabled={terminal}
            value={(settings.upColor ?? theme.candleUp).toLowerCase()}
            onChange={(event) => {
              settings.set({ upColor: event.target.value });
            }}
          />
          Up
        </label>
        <label className={styles.color}>
          <input
            type="color"
            className={panel.color}
            disabled={terminal}
            value={(settings.downColor ?? theme.candleDown).toLowerCase()}
            onChange={(event) => {
              settings.set({ downColor: event.target.value });
            }}
          />
          Down
        </label>
        <Button
          disabled={terminal || (settings.upColor === null && settings.downColor === null)}
          onClick={() => {
            settings.set({ upColor: null, downColor: null });
          }}
        >
          Reset colors
        </Button>
      </div>
      {terminal && (
        <p className={styles.hint}>
          Terminal mode draws the candles in amber (Appearance); these come back when it is off.
        </p>
      )}
      <label className={panel.check}>
        <input
          type="checkbox"
          checked={settings.lastPriceLine}
          onChange={(event) => {
            settings.set({ lastPriceLine: event.target.checked });
          }}
        />
        Last price line
      </label>
      <label className={panel.check}>
        <input
          type="checkbox"
          checked={settings.volume}
          onChange={(event) => {
            settings.set({ volume: event.target.checked });
          }}
        />
        Volume
      </label>
      <label className={panel.check}>
        <input
          type="checkbox"
          checked={settings.quietVolume}
          disabled={!settings.volume}
          onChange={(event) => {
            settings.set({ quietVolume: event.target.checked });
          }}
        />
        Quiet volume (lower and fainter)
      </label>
      <SettingChoice
        id="chart-grid"
        label="Grid lines"
        value={chart.grid}
        all={GRID_LINES}
        names={{ both: 'Both', horizontal: 'Horizontal', vertical: 'Vertical', off: 'Off' }}
        onChange={(grid) => {
          edit({ grid });
        }}
      />
      <SettingChoice
        id="chart-crosshair"
        label="Crosshair"
        value={chart.crosshair}
        all={CROSSHAIRS}
        names={{ free: 'Free', close: 'Magnet to close', ohlc: 'Magnet to OHLC' }}
        onChange={(crosshair) => {
          edit({ crosshair });
        }}
      />
      <SettingChoice
        id="chart-legend"
        label="Legend values"
        value={chart.legend}
        all={LEGEND_VALUES}
        names={{ both: 'Prices and change', ohlc: 'Prices only', change: 'Change only' }}
        onChange={(legend) => {
          edit({ legend });
        }}
      />
      <div className={styles.fields}>
        <NumberField
          label="Bars at opening"
          kind="count"
          value={chart.barsAtOpen}
          min={BARS_AT_OPEN[0]}
          max={BARS_AT_OPEN[1]}
          step={10}
          inline
          onCommit={(v) => {
            edit({ barsAtOpen: Math.round(v) });
          }}
        />
        <NumberField
          label="Right margin (bars)"
          kind="count"
          value={chart.rightMargin}
          min={RIGHT_MARGIN[0]}
          max={RIGHT_MARGIN[1]}
          step={1}
          inline
          onCommit={(v) => {
            edit({ rightMargin: Math.round(v) });
          }}
        />
      </div>
      <label className={panel.check}>
        <input
          type="checkbox"
          checked={chart.sessionBreaks}
          onChange={(event) => {
            edit({ sessionBreaks: event.target.checked });
          }}
        />
        Session breaks (intraday)
      </label>
      <label className={panel.check}>
        <input
          type="checkbox"
          checked={chart.countdown}
          onChange={(event) => {
            edit({ countdown: event.target.checked });
          }}
        />
        Countdown to the bar’s close
      </label>
      <label className={panel.check}>
        <input
          type="checkbox"
          checked={chart.navigator}
          onChange={(event) => {
            edit({ navigator: event.target.checked });
          }}
        />
        Navigator under the chart
      </label>
      <SettingChoice
        id="chart-lanes"
        label="Logic analyzer lanes"
        value={chart.laneStyle}
        all={LANE_STYLES}
        names={{ wave: 'Waveform line', filled: 'Filled blocks' }}
        onChange={(laneStyle) => {
          edit({ laneStyle });
        }}
      />
      <fieldset className={styles.group}>
        <legend className={panel.label}>Markers on the bars</legend>
        {MARKS.map(([key, label]) => (
          <label key={key} className={panel.check}>
            <input
              type="checkbox"
              checked={chart.marks[key]}
              onChange={(event) => {
                edit({ marks: { ...chart.marks, [key]: event.target.checked } });
              }}
            />
            {label}
          </label>
        ))}
        {chart.marks.ledger &&
          realAccounts.map((a) => (
            <label key={a.id} className={`${panel.check} ${styles.indent}`}>
              <input
                type="checkbox"
                checked={!chart.marks.ledgerOff.includes(a.id)}
                onChange={(event) => {
                  const others = chart.marks.ledgerOff.filter((id) => id !== a.id);
                  const ledgerOff = event.target.checked ? others : [...others, a.id];
                  edit({ marks: { ...chart.marks, ledgerOff } });
                }}
              />
              {a.name}
            </label>
          ))}
      </fieldset>
      <fieldset className={styles.group}>
        <legend className={panel.label}>Grid of charts</legend>
        <div className={styles.fields}>
          <NumberField
            label="Split, columns %"
            text="Split, columns"
            unit="%"
            kind="count"
            value={chart.split.columns / 10}
            min={SPLIT[0] / 10}
            max={SPLIT[1] / 10}
            step={1}
            inline
            onCommit={(v) => {
              edit({ split: { ...chart.split, columns: Math.round(v * 10) } });
            }}
          />
          <NumberField
            label="Split, rows %"
            text="Split, rows"
            unit="%"
            kind="count"
            value={chart.split.rows / 10}
            min={SPLIT[0] / 10}
            max={SPLIT[1] / 10}
            step={1}
            inline
            onCommit={(v) => {
              edit({ split: { ...chart.split, rows: Math.round(v * 10) } });
            }}
          />
        </div>
        <label className={panel.check}>
          <input
            type="checkbox"
            checked={chart.smallChart !== null}
            onChange={(event) => {
              edit({ smallChart: event.target.checked ? CHART_DEFAULTS.smallChart : null });
            }}
          />
          Small chart (a one-line legend, no watermark)
        </label>
        {small !== null && (
          <div className={styles.fields}>
            <NumberField
              label="Small chart under width (px)"
              kind="count"
              value={small.width}
              min={SMALL_WIDTH[0]}
              max={SMALL_WIDTH[1]}
              step={10}
              inline
              onCommit={(v) => {
                edit({ smallChart: { ...small, width: Math.round(v) } });
              }}
            />
            <NumberField
              label="Small chart under height (px)"
              kind="count"
              value={small.height}
              min={SMALL_HEIGHT[0]}
              max={SMALL_HEIGHT[1]}
              step={10}
              inline
              onCommit={(v) => {
                edit({ smallChart: { ...small, height: Math.round(v) } });
              }}
            />
          </div>
        )}
      </fieldset>
      <fieldset className={styles.group}>
        <legend className={panel.label}>Volume profile</legend>
        <NumberField
          label="Profile rows"
          kind="count"
          value={chart.profile.rows}
          min={PROFILE_ROWS_RANGE[0]}
          max={PROFILE_ROWS_RANGE[1]}
          step={1}
          inline
          onCommit={(v) => {
            edit({ profile: { ...chart.profile, rows: Math.round(v) } });
          }}
        />
        <NumberField
          label="Value area %"
          text="Value area"
          unit="%"
          kind="percent"
          value={chart.profile.valueAreaPct}
          min={VALUE_AREA_RANGE[0]}
          max={VALUE_AREA_RANGE[1]}
          step={1}
          inline
          onCommit={(v) => {
            edit({ profile: { ...chart.profile, valueAreaPct: Math.round(v) } });
          }}
        />
        <NumberField
          label="Visible range profile width %"
          text="Visible range profile width"
          unit="%"
          kind="percent"
          value={chart.profile.widthPct}
          min={PROFILE_WIDTH_RANGE[0]}
          max={PROFILE_WIDTH_RANGE[1]}
          step={1}
          inline
          onCommit={(v) => {
            edit({ profile: { ...chart.profile, widthPct: Math.round(v) } });
          }}
        />
        <p className={styles.hint}>
          The visible range&apos;s and the sessions&apos; profiles, and a new Volume profile
          drawing&apos;s (a drawing keeps its own, on its settings).
        </p>
      </fieldset>
      <fieldset className={styles.group}>
        <legend className={panel.label}>New chart</legend>
        <label className={panel.check}>
          <input
            type="checkbox"
            checked={chart.extended}
            onChange={(event) => {
              edit({ extended: event.target.checked });
            }}
          />
          Extended hours (ETH)
        </label>
        <label className={panel.check}>
          <input
            type="checkbox"
            checked={chart.adjusted}
            onChange={(event) => {
              edit({ adjusted: event.target.checked });
            }}
          />
          Adjusted for dividends (ADJ)
        </label>
      </fieldset>
      <DefaultChartEntry
        dc={chart.defaultChart}
        onChange={(defaultChart) => {
          edit({ defaultChart });
        }}
      />
    </>
  );
}

/** The default chart: what it holds, editable, with Save as default chart and Reset. */
function DefaultChartEntry({
  dc,
  onChange,
}: {
  dc: DefaultChart | null;
  onChange: (dc: DefaultChart) => void;
}) {
  const registry = useIndicatorList().data;
  const label = (i: DefaultChart['indicators'][number]) => {
    const spec = registry?.find((s) => s.id === i.id);
    return spec === undefined ? i.id : instanceLabel(spec, i.params);
  };
  return (
    <>
      <h3 className={`${panel.label} ${styles.subhead}`}>Default chart</h3>
      {dc === null ? (
        <p className={styles.hint}>
          No default chart: a new chart opens like the active one, with no indicators. Set up a
          chart and click Save as default chart (here, in the chart’s right-click menu or the Layout
          menu).
        </p>
      ) : (
        <>
          <SettingChoice
            id="default-chart-interval"
            label="Default chart interval"
            value={dc.interval}
            all={INTERVALS}
            onChange={(interval) => {
              onChange({ ...dc, interval });
            }}
          />
          <SettingChoice
            id="default-chart-type"
            label="Chart type"
            value={dc.chartType}
            all={CHART_TYPES.map((t) => t.id)}
            names={names(CHART_TYPES)}
            onChange={(chartType) => {
              onChange({ ...dc, chartType });
            }}
          />
          <SettingChoice
            id="default-chart-source"
            label="Line source"
            value={dc.lineSource}
            all={LINE_SOURCES.map((t) => t.id)}
            names={names(LINE_SOURCES)}
            onChange={(lineSource) => {
              onChange({ ...dc, lineSource });
            }}
          />
          <SettingChoice
            id="default-chart-scale"
            label="Scale"
            value={dc.scaleMode}
            all={SCALE_MODES.map((m) => m.id)}
            names={names(SCALE_MODES)}
            onChange={(scaleMode) => {
              onChange({ ...dc, scaleMode });
            }}
          />
          {dc.indicators.length === 0 ? (
            <p className={styles.hint}>No indicators.</p>
          ) : (
            <ul className={styles.listed} aria-label="Default chart indicators">
              {dc.indicators.map((i) => (
                <li key={i.uid}>
                  {label(i)}{' '}
                  <Button
                    variant="ghost"
                    size="sm"
                    aria-label={`Remove ${label(i)} from the default chart`}
                    onClick={() => {
                      onChange({ ...dc, indicators: dc.indicators.filter((j) => j !== i) });
                    }}
                  >
                    Remove
                  </Button>
                </li>
              ))}
            </ul>
          )}
        </>
      )}
      <div className={styles.actions}>
        <Button onClick={saveDefaultChart}>Save as default chart</Button>
        <Button disabled={dc === null} onClick={resetDefaultChart}>
          Reset default chart
        </Button>
      </div>
    </>
  );
}
