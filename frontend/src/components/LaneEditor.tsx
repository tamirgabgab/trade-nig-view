import { useLayoutEffect, useRef } from 'react';
import { createPortal } from 'react-dom';

import type { Lane } from '../api/lanes.ts';
import { readChartTheme } from '../chart/theme.ts';
import {
  busAt,
  colorOf,
  combined,
  MAX_BITS,
  MAX_BUSES,
  MAX_NAME,
  nameOf,
  restyled,
  useLaneLooks,
  type LaneLook,
} from '../store/laneLooks.ts';
import { useLaneStore } from '../store/laneStore.ts';
import { Button } from './Button.tsx';
import panel from './IndicatorSettingsPanel.module.css';
import styles from './LaneLegend.module.css';
import { SettingChoice } from './SettingChoice.tsx';
import { usePopoverDismiss } from './usePopoverDismiss.ts';
import type { LogicLanes } from './useLogicLanes.ts';

const FORMATS = ['bits', 'hex', 'count'] as const;
/** The space between the button and the editor, and to the window's edge, px. */
const GAP = 4;
const EDGE = 8;

/** The bus a lane stands in, by its key: opened, its lanes are right under it. */
const busOf = (lane: Lane): string | undefined => lane.under.filter((k) => busAt(k) >= 0).at(-1);
const inBus = (lane: Lane): boolean => busOf(lane) === lane.under.at(-1) && lane.under.length > 0;

/**
 * A lane's colour in the Logic analyzer's legend, and the editor of its look a click opens (LK9b):
 * its name and colour, the lanes it is combined with into a bus, and a bus's format. Every change
 * shows and is saved at once. The editor opens over the chart, above its button (the legend is cut
 * at its pane).
 */
export function LaneEditor({
  shown,
  lane,
  open,
  onEdit,
  onClose,
}: {
  shown: LogicLanes;
  lane: Lane;
  open: boolean;
  /** Edit the lane of this key. */
  onEdit: (key: string) => void;
  onClose: () => void;
}) {
  const { look, rule } = shown;
  const button = useRef<HTMLButtonElement>(null);
  const box = useRef<HTMLDivElement>(null);
  usePopoverDismiss(open, box, button, onClose);
  useLayoutEffect(() => {
    if (button.current === null || box.current === null) return;
    const { left, top } = button.current.getBoundingClientRect();
    Object.assign(box.current.style, {
      left: `${String(left)}px`,
      bottom: `${String(window.innerHeight - top + GAP)}px`,
      maxHeight: `${String(top - GAP - EDGE)}px`,
    });
  });

  const name = nameOf(look, lane);
  const color = colorOf(look, lane);
  const own = lane.id === 0 ? 'var(--color-accent)' : 'var(--color-wave)';
  const save = (next: LaneLook) => {
    useLaneLooks.getState().setLook(rule, next);
  };
  const style = (change: Parameters<typeof restyled>[2]) => {
    save(restyled(look, lane.key, change));
  };

  const bus = look.buses[busAt(lane.key)];
  // The lanes it may be combined with: a bus's own, then those on screen that are in no other.
  const bits = lane.bits ?? [];
  const taken = new Set([lane.key, ...bits.map((bit) => bit.key)]);
  const others = [
    ...bits,
    ...shown.lanes.filter((l) => l.id > 0 && !inBus(l) && !taken.has(l.key)),
  ];
  const combine = (keys: string[]) => {
    const next = combined(look, lane.key, keys);
    save(next);
    useLaneStore.getState().regroup();
    // The editor goes on with the bus; with none, it closes.
    const at = next.buses.findIndex((b) => b.lanes.includes(keys[0] ?? ''));
    if (at < 0) onClose();
    else onEdit(`bus:${String(at)}`);
  };

  return (
    <>
      <button
        ref={button}
        type="button"
        className={styles.swatch}
        aria-label={`Edit lane: ${name}`}
        title="Name, color and bus"
        aria-haspopup="dialog"
        aria-expanded={open}
        onClick={() => {
          if (open) onClose();
          else onEdit(lane.key);
        }}
      >
        <span style={{ background: color ?? own }} />
      </button>
      {open &&
        createPortal(
          <div
            ref={box}
            role="dialog"
            aria-label={`Edit lane: ${name}`}
            tabIndex={-1}
            className={styles.editor}
          >
            <p className={styles.words}>{lane.label}</p>
            <div className={panel.field}>
              <label htmlFor="lane-name" className={panel.label}>
                Name
              </label>
              <input
                id="lane-name"
                className={panel.control}
                maxLength={MAX_NAME}
                autoComplete="off"
                value={name === lane.label ? '' : name}
                placeholder="As written"
                onChange={(event) => {
                  style({ name: event.target.value.trim() === '' ? null : event.target.value });
                }}
              />
            </div>
            <div className={panel.field}>
              <label htmlFor="lane-color" className={panel.label}>
                Color
              </label>
              <span className={styles.color}>
                {color !== null && (
                  <button
                    type="button"
                    className={styles.link}
                    onClick={() => {
                      style({ color: null });
                    }}
                  >
                    Reset color
                  </button>
                )}
                <input
                  id="lane-color"
                  type="color"
                  className={panel.color}
                  value={color ?? readChartTheme()[lane.id === 0 ? 'line' : 'wave']}
                  onChange={(event) => {
                    style({ color: event.target.value });
                  }}
                />
              </span>
            </div>
            {bus !== undefined && (
              <SettingChoice
                id="lane-format"
                label="Value as"
                value={bus.format}
                all={FORMATS}
                names={{ bits: 'Bits (101)', hex: 'Hex (5)', count: 'Count (2/3)' }}
                onChange={(format) => {
                  style({ format });
                }}
              />
            )}
            {lane.id !== 0 &&
              !inBus(lane) &&
              (bus !== undefined || look.buses.length < MAX_BUSES) && (
                <fieldset className={styles.bits}>
                  <legend className={panel.label}>
                    {bus === undefined
                      ? 'Combine into a bus with'
                      : 'Lanes, the leftmost bit first'}
                  </legend>
                  {others.map((other) => {
                    const mine = bus?.lanes ?? [lane.key];
                    const on = mine.includes(other.key);
                    return (
                      <label key={other.key} className={panel.check}>
                        <input
                          type="checkbox"
                          checked={on}
                          disabled={!on && mine.length >= MAX_BITS}
                          onChange={() => {
                            combine(
                              on ? mine.filter((k) => k !== other.key) : [...mine, other.key],
                            );
                          }}
                        />
                        {nameOf(look, other)}
                      </label>
                    );
                  })}
                </fieldset>
              )}
            {bus !== undefined && (
              <Button
                onClick={() => {
                  combine([]);
                }}
              >
                Split the bus
              </Button>
            )}
          </div>,
          document.body,
        )}
    </>
  );
}
