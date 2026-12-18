import { useIndicatorList } from '../api/indicators.ts';
import type { MagnetMode } from '../drawings/snap.ts';
import type { DrawingType } from '../drawings/types.ts';
import { useDrawingStore } from '../store/drawingStore.ts';
import { RECENT_SYMBOLS_MAX, useIndicatorPicks } from '../store/indicatorPicksStore.ts';
import { useMyDefaults } from '../store/myDefaultsStore.ts';
import panel from './IndicatorSettingsPanel.module.css';
import { checked } from './myIndicatorDefaults.ts';
import { MyDrawingEntry } from './MyDrawingEntry.tsx';
import { MyIndicatorEntry } from './MyIndicatorEntry.tsx';
import { NumberField } from './NumberField.tsx';
import styles from './SettingsDialog.module.css';

const MAGNETS: { id: MagnetMode; label: string }[] = [
  { id: 'off', label: 'Off' },
  { id: 'weak', label: 'Weak (near a bar’s price)' },
  { id: 'strong', label: 'Strong (always a bar’s price)' },
];

/**
 * Settings › Indicators & drawings (DEF10, ADR 0139): the drawing tools' options, the indicator
 * favourites, and my defaults of the indicators and the drawing tools (saved from their settings
 * panels), each with only what differs from the app, to edit or delete. A default is copied into
 * a new indicator or drawing; what is already on a chart, in a layout or the default chart keeps
 * its own values.
 */
export function IndicatorsDrawingsSettings() {
  const magnet = useDrawingStore((s) => s.magnet);
  const stay = useDrawingStore((s) => s.stayInDrawing);
  const setMagnet = useDrawingStore((s) => s.setMagnet);
  const toggle = useDrawingStore((s) => s.toggle);
  const favourites = useIndicatorPicks((s) => s.favourites);
  const recentKept = useIndicatorPicks((s) => s.recentSymbolsKept);
  const setRecentKept = useIndicatorPicks((s) => s.setRecentSymbolsKept);
  const indicators = useMyDefaults((s) => s.indicators);
  const drawings = useMyDefaults((s) => s.drawings);
  const specs = useIndicatorList().data ?? [];
  const byId = new Map(specs.map((s) => [s.id, s]));
  const mine = Object.entries(indicators).flatMap(([id, d]) => {
    const spec = byId.get(id);
    return spec === undefined ? [] : [[spec, checked(spec, d)] as const];
  });
  const tools = (Object.keys(drawings) as DrawingType[]).flatMap((type) => {
    const d = drawings[type];
    return d === undefined ? [] : [[type, d] as const];
  });

  return (
    <>
      <fieldset className={styles.group}>
        <legend className={panel.section}>Drawing tools</legend>
        <div className={`${panel.field} ${styles.wide}`}>
          <label htmlFor="tools-magnet" className={panel.label}>
            Magnet
          </label>
          <select
            id="tools-magnet"
            className={panel.control}
            value={magnet}
            onChange={(event) => {
              setMagnet(MAGNETS.find((m) => m.id === event.target.value)?.id ?? 'off');
            }}
          >
            {MAGNETS.map((m) => (
              <option key={m.id} value={m.id}>
                {m.label}
              </option>
            ))}
          </select>
        </div>
        <label className={panel.check}>
          <input
            type="checkbox"
            checked={stay}
            onChange={() => {
              toggle('stayInDrawing');
            }}
          />
          Stay in drawing mode
        </label>
      </fieldset>
      <NumberField
        label="Recent symbols in search"
        kind="count"
        value={recentKept}
        min={0}
        max={RECENT_SYMBOLS_MAX}
        step={1}
        onCommit={(v) => {
          setRecentKept(Math.round(v));
        }}
      />
      <p className={styles.hint}>
        The symbols last opened on the chart, listed first in symbol search; 0 keeps none.
      </p>
      <fieldset className={styles.group}>
        <legend className={panel.section}>Favourite indicators</legend>
        <p className={styles.hint}>
          {favourites.length === 0
            ? 'None yet: star an indicator in Indicators to keep it at the top.'
            : favourites.map((id) => byId.get(id)?.name ?? id).join(', ')}
        </p>
      </fieldset>
      <h3 className={panel.section}>My indicators</h3>
      {mine.length === 0 ? (
        <p className={styles.hint}>
          Nothing saved yet. On an indicator’s settings, set it and click Save as my default: a new
          one opens that way, and the values are listed here.
        </p>
      ) : (
        mine.map(([spec, d]) => <MyIndicatorEntry key={spec.id} spec={spec} mine={d} />)
      )}
      <h3 className={panel.section}>My drawing tools</h3>
      {tools.length === 0 ? (
        <p className={styles.hint}>
          Nothing saved yet. On a drawing’s settings, click Save as my default: new drawings of that
          tool start with its look.
        </p>
      ) : (
        tools.map(([type, d]) => <MyDrawingEntry key={type} type={type} mine={d} />)
      )}
    </>
  );
}
