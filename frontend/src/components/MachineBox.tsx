import { Bell, Plus, Timer } from 'lucide-react';
import type { PointerEvent, ReactNode } from 'react';

import type { StateCover } from '../api/machine.ts';
import type { MachineDraft } from './machineDraft.ts';
import styles from './MachineDiagram.module.css';
import { CANCEL, LINE, PAD, type Part } from './machineLayout.ts';
import { aboutPart, lineOf, type Standing } from './machineText.ts';

const ICON = 12;
const LEAD: Readonly<Record<string, ReactNode>> = {
  limit: <Timer size={ICON} />,
  add: <Plus size={ICON} />,
};

/** One state of a machine's drawing (LK15), Idle and the cancel among them: its name, with how long
 *  it has been here while it is the one, and a line for each row. Every line is a button. */
export function MachineBox({
  draft,
  parts,
  cover,
  stands,
  picked,
  onPick,
  onOver,
  unit,
  onPull,
  target,
}: {
  draft: MachineDraft;
  /** Its lines from the top, its name's first. */
  parts: readonly Part[];
  cover: readonly StateCover[] | null;
  stands: Standing | null;
  picked: Part | null;
  onPick: (part: Part) => void;
  /** The line under the pointer (null: none). */
  onOver: (part: Part | null) => void;
  /** The text size's factor. */
  unit: number;
  /** A row's arrow is taken by its end (null: the drawing is not edited). */
  onPull: ((event: PointerEvent, part: Part) => void) | null;
  /** The arrow that is dragged would be let go here. */
  target: boolean;
}) {
  const [head = ''] = parts;
  const at = draft.states.findIndex((s) => String(s.id) === head);
  const cancel = head === CANCEL;
  const here = !cancel && stands?.state === at + 1;
  const state = draft.states[at];
  return (
    <li
      className={`${styles.box ?? ''} ${cancel ? (styles.cancel ?? '') : ''} ${target ? (styles.target ?? '') : ''}`}
      data-state={cancel ? undefined : head}
      aria-current={here ? 'true' : undefined}
      style={{ paddingBlock: PAD - 1 }}
    >
      {parts.map((part) => {
        const { lead, text, right, never } = lineOf(draft, part, cover, stands?.values);
        const about = aboutPart(draft, part, cover);
        const name = part === head;
        return (
          <div
            key={part}
            className={`${styles.line ?? ''} ${part === stands?.moved ? (styles.moved ?? '') : ''}`}
            style={{ height: LINE * unit }}
          >
            <button
              type="button"
              className={name ? styles.name : undefined}
              data-part={part}
              aria-pressed={part === picked}
              aria-label={
                name && here ? `${about} It is here${stands.held && `: ${stands.held}`}.` : about
              }
              title={about}
              onClick={() => {
                onPick(part);
              }}
              onPointerEnter={() => {
                onOver(part);
              }}
              onPointerLeave={() => {
                onOver(null);
              }}
            >
              {lead !== '' && <span className={styles.lead}>{LEAD[lead] ?? lead}</span>}
              <span className={styles.text}>{text}</span>
              {name && state?.ring === true && <Bell size={ICON} className={styles.bell} />}
              {name && here ? (
                <span className={styles.held}>● {stands.held}</span>
              ) : (
                <span className={`${styles.right ?? ''} ${never ? (styles.never ?? '') : ''}`}>
                  {right}
                </span>
              )}
            </button>
            {onPull !== null && !name && !cancel && !part.includes('@') && (
              // The row's own field says where it goes too, for a keyboard.
              <span
                aria-hidden="true"
                className={styles.handle}
                onPointerDown={(event) => {
                  onPull(event, part);
                }}
              />
            )}
          </div>
        );
      })}
    </li>
  );
}
