import { RotateCcw, X } from 'lucide-react';
import { useEffect, useId, useRef, useState, type KeyboardEvent } from 'react';

import {
  defaultParams,
  effectiveParams,
  HIGHER_INTERVALS,
  isActive,
  isHigherInterval,
  optionLabel,
  type HigherInterval,
  type IndicatorInfo,
  type ParamInfo,
  type Params,
} from '../api/indicators.ts';
import {
  LINE_WIDTHS,
  OUTPUT_LINE_STYLES,
  useIndicatorStore,
  type OutputStyle,
} from '../store/indicatorStore.ts';
import { useChartStore } from '../store/chartStore.ts';
import { carryLook } from '../store/laneLooks.ts';
import { useMyDefaults } from '../store/myDefaultsStore.ts';
import { useUiStore } from '../store/uiStore.ts';
import { GuideButton } from './GuideButton.tsx';
import styles from './IndicatorSettingsPanel.module.css';
import { parseParamInput } from './paramInput.ts';
import { restoreFocus, usePresence, type OverlayAttrs } from './usePresence.ts';
import { valueOutputs, type IndicatorView, type OutputView } from './useChartIndicators.ts';
import { ExpressionParam } from './ExpressionParam.tsx';
import { DASH_LABELS, differences, isSet, mineFor, registryDash } from './myIndicatorDefaults.ts';
import { NumberInput } from './NumberInput.tsx';
import { Button } from './Button.tsx';
import { clockOf } from './ruleTarget.ts';
import { TimeParamField } from './TimeParamField.tsx';
import { startAnchorPick } from './useAnchorPick.ts';

/** The style an output shows now, as the store keeps it. */
const styleOf = (output: OutputView): OutputStyle => ({
  color: output.color,
  lineWidth: output.lineWidth,
  ...(output.lineStyle === undefined ? {} : { lineStyle: output.lineStyle }),
  ...(output.shown ? {} : { visible: false }),
});

/** Changes to number fields reach the chart this long after the last keystroke. */
const APPLY_DELAY_MS = 250;

interface IndicatorSettingsPanelProps {
  views: readonly IndicatorView[];
}

/** Side panel with the open instance's inputs and style; every change applies live. */
export function IndicatorSettingsPanel({ views }: IndicatorSettingsPanelProps) {
  const { shown: uid, attrs, key } = usePresence(useUiStore((s) => s.settingsFor));
  const view = views.find((v) => v.instance.uid === uid);
  if (view?.spec === undefined) return null;
  return (
    <SettingsForm
      key={`${view.instance.uid}-${String(key)}`}
      view={view}
      spec={view.spec}
      attrs={attrs}
    />
  );
}

function isNumeric(param: ParamInfo): boolean {
  return param.type === 'int' || param.type === 'float';
}

function draftOf(spec: IndicatorInfo, params: Params): Record<string, string> {
  return Object.fromEntries(
    spec.params.filter(isNumeric).map((p) => [p.name, String(params[p.name] ?? p.default)]),
  );
}

function SettingsForm({
  view,
  spec,
  attrs,
}: {
  view: IndicatorView;
  spec: IndicatorInfo;
  attrs: OverlayAttrs;
}) {
  const uid = view.instance.uid;
  const chartInterval = useChartStore((s) => s.interval);
  const close = useUiStore((s) => s.openSettings);
  const setParams = useIndicatorStore((s) => s.setParams);
  const setStyle = useIndicatorStore((s) => s.setStyle);
  const resetStyles = useIndicatorStore((s) => s.resetStyles);
  const setInterval = useIndicatorStore((s) => s.setInterval);
  const [draft, setDraft] = useState(() => draftOf(spec, view.params));
  const [touched, setTouched] = useState<ReadonlySet<string>>(new Set());
  const titleId = useId();
  const panelRef = useRef<HTMLElement>(null);
  const pending = useRef<Params>({});
  const timer = useRef<number | undefined>(undefined);

  // Merge into the latest stored params (another field may have changed meanwhile).
  const commit = (patch: Params) => {
    const current = useIndicatorStore.getState().instances.find((i) => i.uid === uid);
    if (current === undefined) return;
    const params = effectiveParams(spec, current.params);
    if (typeof patch['expression'] === 'string')
      carryLook(uid, String(params['expression']), patch['expression']);
    setParams(uid, { ...params, ...patch });
  };
  const commitRef = useRef(commit);
  useEffect(() => {
    commitRef.current = commit;
  });

  const flush = () => {
    window.clearTimeout(timer.current);
    timer.current = undefined;
    const patch = pending.current;
    pending.current = {};
    if (Object.keys(patch).length > 0) commitRef.current(patch);
  };
  const flushRef = useRef(flush);
  useEffect(() => {
    flushRef.current = flush;
  });

  // Focus the first field on open; on close apply what is still pending and restore focus.
  useEffect(() => {
    const previous = document.activeElement;
    const panel = panelRef.current;
    panel?.querySelector<HTMLElement>('input, select')?.focus();
    return () => {
      flushRef.current();
      restoreFocus(previous, panel);
    };
  }, []);

  const onNumber = (param: ParamInfo, text: string) => {
    setDraft((d) => ({ ...d, [param.name]: text }));
    const parsed = parseParamInput(param, text);
    if (!parsed.ok) return;
    pending.current = { ...pending.current, [param.name]: parsed.value };
    window.clearTimeout(timer.current);
    timer.current = window.setTimeout(flush, APPLY_DELAY_MS);
  };

  /** Put the indicator on these params and styles (the fields follow). */
  const putOn = (
    params: Params,
    styles: Record<string, OutputStyle>,
    interval?: HigherInterval,
  ) => {
    window.clearTimeout(timer.current);
    pending.current = {};
    setParams(uid, params);
    resetStyles(uid, styles);
    setInterval(uid, interval);
    setDraft(draftOf(spec, params));
    setTouched(new Set());
  };

  // Reset to defaults: my default when there is one (what a new one opens with), else the app's.
  const reset = () => {
    const mine = mineFor(spec);
    putOn({ ...defaultParams(spec), ...mine.params }, mine.styles, mine.interval);
  };

  const showToast = useUiStore((s) => s.showToast);
  const saveIndicator = useMyDefaults((s) => s.saveIndicator);
  const saved = useMyDefaults((s) => s.indicators[spec.id]);
  // A number field that does not parse holds the save (it would not be the value shown).
  const invalid = spec.params
    .filter(isNumeric)
    .some((p) => !parseParamInput(p, draft[p.name] ?? '').ok);

  const saveMine = () => {
    flush();
    const current = useIndicatorStore.getState().instances.find((i) => i.uid === uid);
    if (current === undefined) return;
    const mine = differences(
      spec,
      effectiveParams(spec, current.params),
      current.styles,
      current.interval,
    );
    saveIndicator(spec.id, isSet(mine) ? mine : null);
    showToast(
      isSet(mine)
        ? `Saved as my default: a new ${spec.shortName} opens this way; also in Settings › Indicators & drawings.`
        : `${spec.shortName} is as the app’s: nothing to save.`,
    );
  };

  const forgetMine = () => {
    if (saved === undefined) return;
    const current = useIndicatorStore.getState().instances.find((i) => i.uid === uid);
    saveIndicator(spec.id, null);
    putOn(defaultParams(spec), {});
    showToast(`Back to the app’s default for ${spec.shortName}.`, () => {
      saveIndicator(spec.id, saved);
      // The fields follow.
      if (current !== undefined) putOn(current.params, current.styles, current.interval);
    });
  };

  const onKeyDown = (event: KeyboardEvent) => {
    if (event.key === 'Escape') {
      event.preventDefault();
      close(null);
    }
  };

  return (
    <aside
      ref={panelRef}
      className={styles.panel}
      {...attrs}
      role="dialog"
      aria-modal="false"
      aria-labelledby={titleId}
      onKeyDown={onKeyDown}
    >
      <div className={styles.header}>
        <h2 id={titleId} className={styles.title}>
          {view.label}
        </h2>
        <GuideButton
          section="guide-indicators-and-analysis#indicator-settings"
          before={() => {
            close(null);
          }}
        />
        <button
          type="button"
          className={styles.iconButton}
          aria-label="Close settings"
          onClick={() => {
            close(null);
          }}
        >
          <X size={18} aria-hidden="true" />
        </button>
      </div>
      <div className={styles.body}>
        <section aria-labelledby={`${titleId}-inputs`}>
          <h3 id={`${titleId}-inputs`} className={styles.section}>
            Inputs
          </h3>
          {spec.params.map((param) => {
            const id = `${titleId}-${param.name}`;
            // Inputs of a switched-off option (e.g. RSI smoothing length while Smoothing is None).
            const disabled = !isActive(spec, param, view.params);
            if (isNumeric(param)) {
              const text = draft[param.name] ?? '';
              const parsed = parseParamInput(param, text);
              const showError = !parsed.ok && touched.has(param.name);
              return (
                <div key={param.name} className={styles.field}>
                  <label htmlFor={id} className={styles.label}>
                    {param.label}
                  </label>
                  <NumberInput
                    id={id}
                    className={styles.control}
                    boxClassName={styles.control}
                    kind="count"
                    inputMode={param.type === 'int' ? 'numeric' : 'decimal'}
                    min={param.min ?? undefined}
                    max={param.max ?? undefined}
                    step={param.step ?? (param.type === 'int' ? 1 : 'any')}
                    value={text}
                    disabled={disabled}
                    aria-invalid={showError || undefined}
                    aria-describedby={showError ? `${id}-error` : undefined}
                    onChange={(event) => {
                      onNumber(param, event.target.value);
                    }}
                    onBlur={() => {
                      setTouched((t) => new Set(t).add(param.name));
                    }}
                  />
                  {showError && (
                    <p id={`${id}-error`} className={styles.error}>
                      {parsed.error}
                    </p>
                  )}
                </div>
              );
            }
            if (param.type === 'time') {
              return (
                <div key={param.name} className={`${styles.field} ${styles.dateField}`}>
                  <label htmlFor={id} className={styles.label}>
                    {param.label}
                  </label>
                  <TimeParamField
                    id={id}
                    label={param.label}
                    className={styles.control}
                    value={Number(view.params[param.name] ?? param.default)}
                    onChange={(seconds) => {
                      commit({ [param.name]: seconds });
                    }}
                  />
                  <Button
                    onClick={() => {
                      // The panel closes so the chart's bars can be clicked.
                      startAnchorPick(uid);
                      close(null);
                    }}
                  >
                    Pick on chart
                  </Button>
                </div>
              );
            }
            if (param.type === 'text') {
              return (
                <ExpressionParam
                  key={param.name}
                  label={param.label}
                  value={String(view.params[param.name] ?? param.default)}
                  interval={chartInterval}
                  reads={{
                    interval: view.instance.interval ?? chartInterval,
                    ...clockOf(view.params),
                  }}
                  onCommit={(text) => {
                    commit({ [param.name]: text });
                  }}
                />
              );
            }
            if (param.type === 'bool') {
              return (
                <label key={param.name} className={styles.check}>
                  <input
                    type="checkbox"
                    checked={view.params[param.name] === true}
                    disabled={disabled}
                    onChange={(event) => {
                      commit({ [param.name]: event.target.checked });
                    }}
                  />
                  {param.label}
                </label>
              );
            }
            return (
              <div key={param.name} className={styles.field}>
                <label htmlFor={id} className={styles.label}>
                  {param.label}
                </label>
                <select
                  id={id}
                  className={styles.control}
                  value={String(view.params[param.name] ?? param.default)}
                  disabled={disabled}
                  onChange={(event) => {
                    commit({ [param.name]: event.target.value });
                  }}
                >
                  {param.options.map((option) => (
                    <option key={option} value={option}>
                      {optionLabel(param, option)}
                    </option>
                  ))}
                </select>
              </div>
            );
          })}
          {spec.higherInterval && (
            <div className={styles.field}>
              <label htmlFor={`${titleId}-interval`} className={styles.label}>
                Interval
              </label>
              <select
                id={`${titleId}-interval`}
                className={styles.control}
                title="Computed on this interval's bars; each bar shows the last one closed by then"
                value={view.instance.interval ?? ''}
                onChange={(event) => {
                  const value = event.target.value;
                  setInterval(uid, isHigherInterval(value) ? value : undefined);
                }}
              >
                <option value="">Chart&rsquo;s</option>
                {HIGHER_INTERVALS.map((iv) => (
                  <option key={iv} value={iv}>
                    {iv}
                  </option>
                ))}
              </select>
            </div>
          )}
        </section>
        <section aria-labelledby={`${titleId}-style`}>
          <h3 id={`${titleId}-style`} className={styles.section}>
            Style
          </h3>
          {valueOutputs(view).map((output) => {
            const change = (patch: Partial<OutputStyle>) => {
              const next: OutputStyle = { ...styleOf(output), ...patch };
              if (next.visible !== false) delete next.visible;
              setStyle(uid, output.name, next);
            };
            const info = spec.outputs.find((o) => o.name === output.name);
            return (
              <div key={output.name} className={styles.styleRow}>
                <label className={styles.outputName}>
                  <input
                    type="checkbox"
                    aria-label={`${output.label} visible`}
                    checked={output.shown}
                    onChange={(event) => {
                      change({ visible: event.target.checked });
                    }}
                  />
                  <span className={styles.label}>{output.label}</span>
                </label>
                <input
                  type="color"
                  className={styles.color}
                  aria-label={`${output.label} colour`}
                  value={output.color}
                  onChange={(event) => {
                    change({ color: event.target.value });
                  }}
                />
                <select
                  className={styles.control}
                  aria-label={`${output.label} line width`}
                  value={output.lineWidth}
                  onChange={(event) => {
                    change({ lineWidth: Number(event.target.value) });
                  }}
                >
                  {LINE_WIDTHS.map((width) => (
                    <option key={width} value={width}>
                      {width}px
                    </option>
                  ))}
                </select>
                {output.plot === 'line' && info !== undefined && (
                  <select
                    className={`${styles.control} ${styles.dash}`}
                    aria-label={`${output.label} line style`}
                    value={output.lineStyle ?? registryDash(info)}
                    onChange={(event) => {
                      const lineStyle = OUTPUT_LINE_STYLES.find((l) => l === event.target.value);
                      if (lineStyle !== undefined) change({ lineStyle });
                    }}
                  >
                    {OUTPUT_LINE_STYLES.map((dash) => (
                      <option key={dash} value={dash}>
                        {DASH_LABELS[dash]}
                      </option>
                    ))}
                  </select>
                )}
              </div>
            );
          })}
        </section>
        <section aria-labelledby={`${titleId}-mine`}>
          <h3 id={`${titleId}-mine`} className={styles.section}>
            My default
          </h3>
          <p className={styles.hint}>
            {saved === undefined
              ? `A new ${spec.shortName} opens with the app’s inputs and style.`
              : `A new ${spec.shortName} opens with yours (Settings › Indicators & drawings).`}
          </p>
          <div className={styles.mine}>
            <Button size="sm" disabled={invalid} onClick={saveMine}>
              Save as my default
            </Button>
            <Button size="sm" disabled={saved === undefined} onClick={forgetMine}>
              Reset to app default
            </Button>
          </div>
        </section>
      </div>
      <div className={styles.footer}>
        <Button onClick={reset}>
          <RotateCcw size={14} aria-hidden="true" />
          Reset to defaults
        </Button>
        <Button
          variant="primary"
          onClick={() => {
            close(null);
          }}
        >
          Close
        </Button>
      </div>
    </aside>
  );
}
