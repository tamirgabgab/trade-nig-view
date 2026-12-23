import { Check } from 'lucide-react';
import {
  useEffect,
  useLayoutEffect,
  useRef,
  useState,
  type CSSProperties,
  type KeyboardEvent,
  type ReactNode,
  type RefObject,
} from 'react';

import styles from './ActionMenu.module.css';
import type { OverlayAttrs } from './usePresence.ts';

export interface MenuItem {
  label: string;
  onSelect: () => void;
  /** Shown on the right, e.g. "Alt+S". */
  shortcut?: string;
  /** Muted text on the right, e.g. "~30 days". */
  hint?: string;
  /** A toggle (log scale) or, with `radio`, the current choice: a tick when true. */
  checked?: boolean;
  /** One choice of several (chart type): a radio item. */
  radio?: boolean;
  icon?: ReactNode;
  /** Draw a divider above this item. */
  divider?: boolean;
  /** Shown but not selectable (Undo with nothing to undo): still focusable, as menus are. */
  disabled?: boolean;
  /** Its set (`role="group"`, named): radios of two sets in one menu are told apart. */
  group?: string;
  /** A pick leaves the menu open (several toggles in a row, e.g. a list's columns). */
  keepOpen?: boolean;
}

interface ActionMenuProps {
  label: string;
  items: readonly MenuItem[];
  /** Called with whether focus should go back to the opener (Esc, a pick) or stay (a click away). */
  onClose: (restoreFocus: boolean) => void;
  style?: CSSProperties;
  attrs?: OverlayAttrs;
  /** The opener: a press on it is not a click away (its own click toggles the menu). */
  anchor?: RefObject<HTMLElement | null>;
  /** Item focused on open (the current choice of a radio menu). */
  initialActive?: number;
  id?: string;
}

/** A list of actions in a popup (snapshot menu, chart context menu): arrows, Enter, Esc. */
export function ActionMenu({
  label,
  items,
  onClose,
  style,
  attrs,
  anchor,
  initialActive = 0,
  id,
}: ActionMenuProps) {
  const [active, setActive] = useState(initialActive);
  const ref = useRef<HTMLDivElement>(null);
  const itemRefs = useRef<(HTMLButtonElement | null)[]>([]);

  useEffect(() => {
    itemRefs.current[active]?.focus();
  }, [active]);

  useEffect(() => {
    const onPointerDown = (event: MouseEvent) => {
      const target = event.target as Node;
      if (!ref.current?.contains(target) && !anchor?.current?.contains(target)) onClose(false);
    };
    document.addEventListener('mousedown', onPointerDown);
    return () => {
      document.removeEventListener('mousedown', onPointerDown);
    };
  }, [onClose, anchor]);

  // A menu opened at the pointer stays inside the window, however wide or tall its rows make it
  // (the tick column, a larger Text size): it measures itself after each render.
  useLayoutEffect(() => {
    const el = ref.current;
    if (el === null || style?.position !== 'fixed') return;
    const { right, bottom, width, height } = el.getBoundingClientRect();
    if (right > window.innerWidth) el.style.left = `${Math.max(0, window.innerWidth - width)}px`;
    if (bottom > window.innerHeight) el.style.top = `${Math.max(0, window.innerHeight - height)}px`;
  });

  const onKeyDown = (event: KeyboardEvent<HTMLDivElement>) => {
    const last = items.length - 1;
    const moves: Record<string, number> = {
      ArrowDown: active === last ? 0 : active + 1,
      ArrowUp: active === 0 ? last : active - 1,
      Home: 0,
      End: last,
    };
    const next = moves[event.key];
    if (next !== undefined) {
      event.preventDefault();
      setActive(next);
    } else if (event.key === 'Escape') {
      event.preventDefault();
      onClose(true);
    } else if (event.key === 'Tab') {
      onClose(false);
    }
  };

  // A menu with a toggle or a choice keeps a column for the tick on every row, as desktop menus
  // do (ER7): the labels line up, and an unticked toggle has its empty place.
  const ticks = items.some((item) => item.checked !== undefined || item.radio === true);

  return (
    <div
      ref={ref}
      id={id}
      role="menu"
      aria-label={label}
      className={styles.menu}
      style={style}
      onKeyDown={onKeyDown}
      {...attrs}
    >
      {groups(items).map(({ group, run }) => {
        const buttons = run.map(([item, index]) => (
          <button
            key={item.label}
            ref={(el) => {
              itemRefs.current[index] = el;
            }}
            type="button"
            role={
              item.radio === true
                ? 'menuitemradio'
                : item.checked === undefined
                  ? 'menuitem'
                  : 'menuitemcheckbox'
            }
            aria-checked={item.checked}
            aria-disabled={item.disabled}
            tabIndex={index === active ? 0 : -1}
            className={[styles.item, item.divider ? styles.divider : ''].join(' ')}
            onClick={() => {
              if (item.disabled === true) return;
              if (item.keepOpen !== true) onClose(true);
              item.onSelect();
            }}
            onMouseEnter={() => {
              setActive(index);
            }}
          >
            {ticks && (
              <span className={styles.check} aria-hidden="true">
                {item.checked === true && <Check size={14} />}
              </span>
            )}
            {item.icon}
            <span className={styles.itemLabel}>{item.label}</span>
            {item.hint !== undefined && <span className={styles.hint}>{item.hint}</span>}
            {item.shortcut !== undefined && <kbd className={styles.shortcut}>{item.shortcut}</kbd>}
          </button>
        ));
        return group === undefined ? (
          buttons
        ) : (
          <div key={group} role="group" aria-label={group} className={styles.group}>
            {buttons}
          </div>
        );
      })}
    </div>
  );
}

/** The items in runs of the same `group`, each with its index in the menu. */
function groups(items: readonly MenuItem[]) {
  const runs: { group: string | undefined; run: [MenuItem, number][] }[] = [];
  items.forEach((item, index) => {
    const last = runs.at(-1);
    if (last !== undefined && last.group === item.group) last.run.push([item, index]);
    else runs.push({ group: item.group, run: [[item, index]] });
  });
  return runs;
}
