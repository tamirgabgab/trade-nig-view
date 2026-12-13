import { create } from 'zustand';
import { createJSONStorage, persist } from 'zustand/middleware';

import { isHigherInterval, type HigherInterval } from '../api/indicators.ts';
import type { ParamValue, Params } from '../api/indicators.ts';

/** A line output's dash (DEF10); unset, the registry's. */
export type OutputLineStyle = 'solid' | 'dashed' | 'dotted';
export const OUTPUT_LINE_STYLES: readonly OutputLineStyle[] = ['solid', 'dashed', 'dotted'];

/** The look of one plotted output, as chosen in the settings panel: colour and width, and (DEF10)
 *  a line's dash and whether it shows (unset: the registry's dash, shown). */
export interface OutputStyle {
  color: string;
  lineWidth: number;
  lineStyle?: OutputLineStyle;
  visible?: boolean;
}

/** An output style as the API holds it (a layout, the default chart, my defaults). */
export interface OutputStyleDoc {
  color: string;
  line_width: number;
  line_style?: OutputLineStyle | null;
  visible: boolean;
}

/** The API's form of a style, as the server returns it (no line style: null, the registry's), so
 *  an unchanged style never reads as a change to save. */
export function styleDoc(s: OutputStyle): OutputStyleDoc {
  return {
    color: s.color,
    line_width: s.lineWidth,
    line_style: s.lineStyle ?? null,
    visible: s.visible !== false,
  };
}

/** The API's styles of each output, as the store keeps them (malformed ones dropped). */
export function stylesOf(raw: unknown): Record<string, OutputStyle> {
  const out: Record<string, OutputStyle> = {};
  if (!isRecord(raw)) return out;
  for (const [name, s] of Object.entries(raw)) {
    if (!isRecord(s)) continue;
    const style = sanitizeStyle({
      color: s['color'],
      lineWidth: s['lineWidth'] ?? s['line_width'],
      lineStyle: s['lineStyle'] ?? s['line_style'],
      visible: s['visible'],
    });
    if (style !== null) out[name] = style;
  }
  return out;
}

/** An indicator's own interval as a document carries it (LP8): left out when it has none, as
 *  the server leaves it out, so an unchanged indicator never reads as a change to save. */
export const intervalDoc = (interval: HigherInterval | undefined) =>
  interval === undefined ? {} : { interval };

/** The API's map of styles from the store's. */
export const stylesDoc = (styles: Record<string, OutputStyle>): Record<string, OutputStyleDoc> =>
  Object.fromEntries(Object.entries(styles).map(([name, s]) => [name, styleDoc(s)]));

function sanitizeStyle(s: Record<string, unknown>): OutputStyle | null {
  const { color, lineWidth, lineStyle, visible } = s;
  if (typeof color !== 'string' || !COLOR.test(color) || typeof lineWidth !== 'number') return null;
  return {
    color,
    lineWidth: Math.min(Math.max(Math.round(lineWidth), 1), 4),
    ...(OUTPUT_LINE_STYLES.some((l) => l === lineStyle)
      ? { lineStyle: lineStyle as OutputLineStyle }
      : {}),
    ...(visible === false ? { visible: false } : {}),
  };
}

/** One indicator on the chart. `params` and `styles` are overrides of the registry defaults. */
export interface IndicatorInstance {
  uid: string;
  id: string;
  params: Params;
  styles: Record<string, OutputStyle>;
  visible: boolean;
  /** Its own interval, longer than the chart's (LP8); unset: the chart's. */
  interval?: HigherInterval;
}

export const MAX_INSTANCES = 20;

/** Counter of an indicator uid (`rsi-7` → 7): uids stay unique across the charts. */
export const uidSeq = (uid: string): number => Number(/-(\d+)$/.exec(uid)?.[1] ?? 0);
export const LINE_WIDTHS = [1, 2, 3, 4] as const;

export interface IndicatorState {
  instances: IndicatorInstance[];
  /** Counter for instance uids (never reused, so a removed instance's queries never collide). */
  seq: number;
  /** Add an indicator with these params (and, DEF10, my default's styles; LP8, its interval). */
  add: (
    id: string,
    params: Params,
    styles?: Record<string, OutputStyle>,
    interval?: HigherInterval,
  ) => string;
  setParams: (uid: string, params: Params) => void;
  /** Compute it on this longer interval (LP8); undefined: on the chart's. */
  setInterval: (uid: string, interval: HigherInterval | undefined) => void;
  setStyle: (uid: string, output: string, style: OutputStyle) => void;
  /** Put these styles in place of the instance's (Reset to defaults: my default's, or none). */
  resetStyles: (uid: string, styles?: Record<string, OutputStyle>) => void;
  toggleVisible: (uid: string) => void;
  /** Remove an instance; returns it and its position so `restore` can undo the removal. */
  remove: (uid: string) => Removed | null;
  restore: (removed: Removed) => void;
  /** Remove every instance; returns them for `restoreAll` (undo). */
  removeAll: () => IndicatorInstance[];
  restoreAll: (instances: IndicatorInstance[]) => void;
}

export interface Removed {
  instance: IndicatorInstance;
  index: number;
}

type Persisted = Pick<IndicatorState, 'instances' | 'seq'>;

function isRecord(value: unknown): value is Record<string, unknown> {
  return typeof value === 'object' && value !== null && !Array.isArray(value);
}

export function isParamValue(value: unknown): value is ParamValue {
  return (
    typeof value === 'boolean' ||
    typeof value === 'string' ||
    (typeof value === 'number' && Number.isFinite(value))
  );
}

export const COLOR = /^#[0-9a-f]{6}$/i;

function sanitizeInstance(value: unknown): IndicatorInstance | null {
  if (!isRecord(value)) return null;
  const { uid, id, params, styles, visible, interval } = value;
  if (typeof uid !== 'string' || typeof id !== 'string' || uid === '' || id === '') return null;
  const cleanParams: Params = {};
  if (isRecord(params)) {
    for (const [name, v] of Object.entries(params)) if (isParamValue(v)) cleanParams[name] = v;
  }
  return {
    uid,
    id,
    params: cleanParams,
    styles: stylesOf(styles),
    visible: visible !== false,
    ...(isHigherInterval(interval) ? { interval } : {}),
  };
}

/** Keep only well-formed saved instances (unique uids); anything else is dropped. */
export function sanitizePersisted(persisted: unknown): Persisted {
  const record = isRecord(persisted) ? persisted : {};
  const raw = Array.isArray(record['instances']) ? (record['instances'] as unknown[]) : [];
  const seen = new Set<string>();
  const instances: IndicatorInstance[] = [];
  for (const item of raw) {
    const instance = sanitizeInstance(item);
    if (instance === null || seen.has(instance.uid)) continue;
    seen.add(instance.uid);
    instances.push(instance);
  }
  const seq = record['seq'];
  return {
    instances: instances.slice(0, MAX_INSTANCES),
    seq: typeof seq === 'number' && Number.isInteger(seq) && seq >= 0 ? seq : instances.length,
  };
}

function update(
  instances: IndicatorInstance[],
  uid: string,
  change: (instance: IndicatorInstance) => IndicatorInstance,
): IndicatorInstance[] {
  return instances.map((instance) => (instance.uid === uid ? change(instance) : instance));
}

/** Indicators on the chart, remembered between visits (like TradingView's chart layout). */
export const useIndicatorStore = create<IndicatorState>()(
  persist(
    (set, get) => ({
      instances: [],
      seq: 0,
      add: (id, params, styles = {}, interval) => {
        const seq = get().seq + 1;
        const uid = `${id}-${String(seq)}`;
        set((s) =>
          s.instances.length >= MAX_INSTANCES
            ? s
            : {
                seq,
                instances: [
                  ...s.instances,
                  { uid, id, params, styles, visible: true, ...(interval ? { interval } : {}) },
                ],
              },
        );
        return uid;
      },
      setParams: (uid, params) => {
        set((s) => ({ instances: update(s.instances, uid, (i) => ({ ...i, params })) }));
      },
      setInterval: (uid, interval) => {
        set((s) => ({
          instances: update(s.instances, uid, (i) => {
            const next: IndicatorInstance = { ...i };
            if (interval === undefined) delete next.interval;
            else next.interval = interval;
            return next;
          }),
        }));
      },
      setStyle: (uid, output, style) => {
        set((s) => ({
          instances: update(s.instances, uid, (i) => ({
            ...i,
            styles: { ...i.styles, [output]: style },
          })),
        }));
      },
      resetStyles: (uid, styles = {}) => {
        set((s) => ({ instances: update(s.instances, uid, (i) => ({ ...i, styles })) }));
      },
      toggleVisible: (uid) => {
        set((s) => ({
          instances: update(s.instances, uid, (i) => ({ ...i, visible: !i.visible })),
        }));
      },
      remove: (uid) => {
        const instances = get().instances;
        const index = instances.findIndex((i) => i.uid === uid);
        const instance = instances[index];
        if (instance === undefined) return null;
        set({ instances: instances.filter((i) => i.uid !== uid) });
        return { instance, index };
      },
      removeAll: () => {
        const removed = get().instances;
        set({ instances: [] });
        return removed;
      },
      restoreAll: (instances) => {
        set((s) => ({ instances: [...instances, ...s.instances].slice(0, MAX_INSTANCES) }));
      },
      restore: ({ instance, index }) => {
        set((s) => {
          if (
            s.instances.length >= MAX_INSTANCES ||
            s.instances.some((i) => i.uid === instance.uid)
          )
            return s;
          const instances = [...s.instances];
          instances.splice(index, 0, instance);
          return { instances };
        });
      },
    }),
    {
      name: 'chartlab.indicators',
      version: 1,
      storage: createJSONStorage(() => localStorage),
      partialize: (state): Persisted => ({ instances: state.instances, seq: state.seq }),
      migrate: (persisted) => sanitizePersisted(persisted),
      merge: (persisted, current) => ({ ...current, ...sanitizePersisted(persisted) }),
    },
  ),
);
