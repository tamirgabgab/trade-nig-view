import {
  useEffect,
  useId,
  useMemo,
  useRef,
  useState,
  type KeyboardEvent,
  type ReactNode,
} from 'react';

import { ModalShell } from './ModalShell.tsx';
import styles from './ModalShell.module.css';
import type { OverlayAttrs } from './usePresence.ts';

export interface SearchGroup<T> {
  label: string;
  items: readonly T[];
}

interface SearchDialogProps<T> {
  title: string;
  icon: ReactNode;
  inputLabel: string;
  listLabel: string;
  placeholder: string;
  initialQuery?: string;
  /** Applied to what is typed (symbol search upper-cases tickers). */
  normalize?: (query: string) => string;
  /** Told of what is typed (a calculation needs prices the list does not). */
  onQuery?: (query: string) => void;
  /** Results for a query, grouped; arrows move through them in display order. Keep it stable
   *  (useCallback over its data): the dialog re-runs it only when it or the query changes. */
  search: (query: string) => readonly SearchGroup<T>[];
  /** Stable, unique key of an item (also its option id). */
  itemKey: (item: T) => string;
  renderItem: (item: T) => ReactNode;
  /** Extra attributes of an option (aria-current, aria-disabled). */
  itemAttrs?: (item: T) => Record<string, string | boolean | undefined>;
  onPick: (item: T) => void;
  onClose: () => void;
  /** Text under the list when there is nothing to show (no match, loading, error), or null. */
  status: (query: string, count: number) => ReactNode;
  /** Shown between the field and the list (e.g. "the chart is full"). */
  notice?: ReactNode;
  /** Buttons under the list, given the highlighted item (symbol search: new or edit synthetic). */
  footer?: ((active: T | undefined) => ReactNode) | undefined;
  attrs?: OverlayAttrs;
  /** Its section of the user guide, for the header's `?`. */
  guide?: string;
  /** Classes of the dialog's own CSS module on top of the shared ones; `dialog` and `body` lay
   *  out the columns when there is a `nav` or a `preview`. */
  classNames?: {
    input?: string | undefined;
    option?: string | undefined;
    dialog?: string | undefined;
    body?: string | undefined;
  };
  /** A column before the list (the indicators' categories). */
  nav?: ReactNode;
  /** A column after the list, given the highlighted item (the indicator's preview). */
  preview?: ((active: T | undefined) => ReactNode) | undefined;
  /** Makes the list a tab stop with the arrows and Enter of the field; a printable key there is
   *  offered first to this (true: it was used, e.g. F for a favourite), else typed in the field. */
  onListKey?: (key: string, active: T) => boolean;
}

/**
 * A search dialog: a combobox field over a grouped listbox. Type to filter, arrows to move,
 * Enter or a click to pick, Esc to close (symbol search, indicators, command palette).
 */
export function SearchDialog<T>({
  title,
  icon,
  inputLabel,
  listLabel,
  placeholder,
  initialQuery = '',
  normalize = (query) => query,
  onQuery,
  search,
  itemKey,
  renderItem,
  itemAttrs,
  onPick,
  onClose,
  status,
  notice,
  footer,
  attrs,
  guide,
  classNames,
  nav,
  preview,
  onListKey,
}: SearchDialogProps<T>) {
  const [query, setQuery] = useState(initialQuery);
  // The highlighted item by its key, so it stays highlighted when the results change around it
  // (another section, a favourite toggled). When it leaves them, the item now at its place.
  const [active, setActive] = useState<{ key: string | null; index: number }>({
    key: null,
    index: 0,
  });
  const inputRef = useRef<HTMLInputElement>(null);
  const listId = useId();
  const groups = useMemo(() => search(query), [search, query]);
  const flat = groups.flatMap((g) => g.items);
  // Option ids by position: unique whatever the item keys contain.
  const optionId = (item: T) => `${listId}-${String(flat.indexOf(item))}`;
  const found = flat.findIndex((item) => itemKey(item) === active.key);
  const activeIndex = found >= 0 ? found : Math.max(Math.min(active.index, flat.length - 1), 0);
  const activeItem = flat[activeIndex];
  if (found < 0 && active.key !== null && activeItem !== undefined) {
    setActive({ key: itemKey(activeItem), index: activeIndex }); // adopt it (React's derived state)
  }
  const activeId = activeItem === undefined ? undefined : optionId(activeItem);

  useEffect(() => {
    if (activeId !== undefined)
      document.getElementById(activeId)?.scrollIntoView({ block: 'nearest' });
  }, [activeId]);

  const highlight = (item: T | undefined) => {
    if (item === undefined) return;
    const next = { key: itemKey(item), index: flat.indexOf(item) };
    // The same state object when nothing changed: a mouse move over the row does not re-render.
    setActive((a) => (a.key === next.key && a.index === next.index ? a : next));
  };
  /** The arrows and Enter, in the field or in the list; true when the key was one of them. */
  const move = (event: KeyboardEvent) => {
    if (event.key === 'ArrowDown' || event.key === 'ArrowUp') {
      event.preventDefault();
      const next = activeIndex + (event.key === 'ArrowDown' ? 1 : -1);
      highlight(flat[Math.max(Math.min(next, flat.length - 1), 0)]);
    } else if (event.key === 'Enter') {
      event.preventDefault();
      if (activeItem !== undefined) onPick(activeItem);
    } else return false;
    return true;
  };
  const onListKeyDown = (event: KeyboardEvent<HTMLUListElement>) => {
    if (onListKey === undefined || move(event)) return;
    if (event.key.length !== 1 || event.ctrlKey || event.metaKey || event.altKey) return;
    if (activeItem !== undefined && onListKey(event.key, activeItem)) event.preventDefault();
    else inputRef.current?.focus(); // the key is typed in the field
  };

  const results = (
    <div className={styles.results}>
      <ul
        id={listId}
        role="listbox"
        aria-label={listLabel}
        className={styles.list}
        tabIndex={onListKey === undefined ? undefined : 0}
        aria-activedescendant={onListKey === undefined ? undefined : activeId}
        onKeyDown={onListKeyDown}
      >
        {groups.map((group) => (
          <li key={group.label} role="presentation">
            <p className={styles.group} aria-hidden="true">
              {group.label}
            </p>
            <ul role="group" aria-label={group.label} className={styles.list}>
              {group.items.map((item) => (
                <li
                  key={itemKey(item)}
                  id={optionId(item)}
                  role="option"
                  aria-selected={item === activeItem}
                  {...itemAttrs?.(item)}
                  className={[styles.option, classNames?.option].filter(Boolean).join(' ')}
                  onMouseMove={() => {
                    highlight(item);
                  }}
                  onClick={() => {
                    onPick(item);
                  }}
                >
                  {renderItem(item)}
                </li>
              ))}
            </ul>
          </li>
        ))}
      </ul>
      {(() => {
        const text = status(query, flat.length);
        return text === null || text === undefined ? null : (
          <p className={styles.empty} role="status">
            {text}
          </p>
        );
      })()}
    </div>
  );

  return (
    <ModalShell
      title={title}
      onClose={onClose}
      attrs={attrs}
      initialFocus={inputRef}
      className={classNames?.dialog}
      guide={guide}
    >
      <div className={styles.field}>
        <span className={styles.fieldIcon} aria-hidden="true">
          {icon}
        </span>
        <input
          ref={inputRef}
          className={[styles.input, classNames?.input].filter(Boolean).join(' ')}
          role="combobox"
          aria-label={inputLabel}
          aria-expanded="true"
          aria-controls={listId}
          aria-autocomplete="list"
          aria-activedescendant={activeId}
          placeholder={placeholder}
          autoComplete="off"
          spellCheck={false}
          value={query}
          onChange={(event) => {
            const next = normalize(event.target.value);
            setQuery(next);
            onQuery?.(next);
            setActive({ key: null, index: 0 });
          }}
          onKeyDown={move}
        />
      </div>
      {notice}
      {nav === undefined && preview === undefined ? (
        results
      ) : (
        <div className={classNames?.body}>
          {nav}
          {results}
          {preview?.(activeItem)}
        </div>
      )}
      {footer?.(activeItem)}
    </ModalShell>
  );
}
