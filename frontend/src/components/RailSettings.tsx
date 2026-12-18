import { ChevronDown, ChevronUp } from 'lucide-react';

import { useSettingsStore } from '../store/settingsStore.ts';
import { IconButton } from './IconButton.tsx';
import panel from './IndicatorSettingsPanel.module.css';
import { movePinned, RAIL_ENTRIES, RAIL_GROUPS, railOrder } from './railItems.ts';
import styles from './SettingsDialog.module.css';

/**
 * Settings › General › Side panel tabs (UT2, ADR 0182): the rail's names, the buttons it shows and
 * their order inside each group; the rest are under More tabs. A right-click on the rail pins too.
 */
export function RailSettings() {
  const general = useSettingsStore((s) => s.general);
  const setAll = useSettingsStore((s) => s.set);
  const { rail } = general;
  const setRail = (patch: Partial<typeof rail>) => {
    setAll({ general: { ...general, rail: { ...rail, ...patch } } });
  };
  const order = railOrder(rail.pinned);

  return (
    <fieldset className={styles.group}>
      <legend className={panel.label}>Side panel tabs</legend>
      <label className={panel.check}>
        <input
          type="checkbox"
          checked={rail.names}
          onChange={(event) => {
            setRail({ names: event.target.checked });
          }}
        />
        Names beside the rail’s icons
      </label>
      <p className={styles.hint}>
        The rail shows the ticked buttons; the others are under More tabs at its foot. Every tab
        also opens from Ctrl+K.
      </p>
      {RAIL_GROUPS.map((group) => {
        const mates = order.filter((e) => e.group === group);
        // Pinned first, in their order; then the others as listed.
        const rows = [
          ...mates,
          ...RAIL_ENTRIES.filter((e) => e.group === group && !rail.pinned.includes(e.id)),
        ];
        return (
          <fieldset key={group} className={styles.railGroup}>
            <legend className={styles.hint}>{group}</legend>
            {rows.map((e) => {
              const at = mates.indexOf(e);
              return (
                <div key={e.id} className={styles.railRow}>
                  <label className={panel.check}>
                    <input
                      type="checkbox"
                      checked={at !== -1}
                      onChange={(event) => {
                        setRail({
                          pinned: event.target.checked
                            ? [...rail.pinned, e.id]
                            : rail.pinned.filter((p) => p !== e.id),
                        });
                      }}
                    />
                    {e.title}
                  </label>
                  {mates.length > 1 && at !== -1 && (
                    <>
                      <IconButton
                        label={`Move ${e.title} up`}
                        icon={<ChevronUp size={16} />}
                        disabled={at === 0}
                        onClick={() => {
                          setRail({ pinned: movePinned(rail.pinned, e.id, -1) });
                        }}
                      />
                      <IconButton
                        label={`Move ${e.title} down`}
                        icon={<ChevronDown size={16} />}
                        disabled={at === mates.length - 1}
                        onClick={() => {
                          setRail({ pinned: movePinned(rail.pinned, e.id, 1) });
                        }}
                      />
                    </>
                  )}
                </div>
              );
            })}
          </fieldset>
        );
      })}
    </fieldset>
  );
}
