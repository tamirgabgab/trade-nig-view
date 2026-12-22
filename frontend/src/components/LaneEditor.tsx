import { useEffect, useLayoutEffect, useRef } from 'react';
import { createPortal } from 'react-dom';

import type { Lane } from '../api/lanes.ts';
import { readChartTheme } from '../chart/theme.ts';
import {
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

/** Whether a lane is one of a bus's (right under it), not a part of one. */
const inBus = (lane: Lane): boolean => (lane.under.at(-1) ?? 0) < 0;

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
  /** Edit the lane of this id. */
  onEdit: (id: number) => void;
  onClose: () => void;
}) {
  const { look, rule } = shown;
  const button = useRef<HTMLButtonElement>(null);
  const box = useRef<HTMLDivElement>(null);
  const field = useRef<HTMLInputElement>(null);
  usePopoverDismiss(open, box, button, onClose);
  useEffect(() => {
    if (open) field.current?.focus(); // a name can be typed at once
  }, [open]);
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
    save(restyled(look, lane.id, change));
  };

  const bus = look.buses[-lane.id];
  // The lanes it may be combined with: a bus's own, then those on screen that are in no other.
  const bits = lane.bits ?? [];
  const taken = new Set([lane.id, ...bits.map((bit) => bit.id)]);
  const others = [...bits, ...shown.lanes.filter((l) => l.id > 0 && !inBus(l) && !taken.has(l.id))];
  const combine = (lanes: number[]) => {
    const next = combined(look, lane.id, lanes);
    save(next);
    useLaneStore.getState().regroup(Object.keys(next.buses).map(Number));
    // The editor goes on with the bus; with none, it closes.
    const made = Object.entries(next.buses).find(([, b]) => b.lanes.includes(lanes[0] ?? 0));
    if (made === undefined) onClose();
    else onEdit(-Number(made[0]));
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
        disabled={lane.id < 0 && bus === undefined} // split: gone with the next answer
        onClick={() => {
          if (open) onClose();
          else onEdit(lane.id);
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
            onKeyDown={(event) => {
              // A letter or Delete is not the chart's while the editor is open.
              if (!event.ctrlKey && !event.metaKey && !event.altKey) event.stopPropagation();
            }}
          >
            <p className={styles.words}>{lane.label}</p>
            <div className={panel.field}>
              <label htmlFor="lane-name" className={panel.label}>
                Name
              </label>
              <input
                ref={field}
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
                {look.colors[lane.id] !== undefined && (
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
                  save({ ...look, buses: { ...look.buses, [-lane.id]: { ...bus, format } } });
                }}
              />
            )}
            {lane.id !== 0 &&
              !inBus(lane) &&
              (bus !== undefined || Object.keys(look.buses).length < MAX_BUSES) && (
                <fieldset className={styles.bits}>
                  <legend className={panel.label}>
                    {bus === undefined
                      ? 'Combine into a bus with'
                      : 'Lanes, the leftmost bit first'}
                  </legend>
                  {others.map((other) => {
                    const mine = bus?.lanes ?? [lane.id];
                    const on = mine.includes(other.id);
                    return (
                      <label key={other.id} className={panel.check}>
                        <input
                          type="checkbox"
                          checked={on}
                          disabled={!on && mine.length >= MAX_BITS}
                          onChange={() => {
                            combine(on ? mine.filter((k) => k !== other.id) : [...mine, other.id]);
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
