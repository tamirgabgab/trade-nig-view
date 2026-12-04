import { useRef, type KeyboardEvent, type ReactNode } from 'react';

import styles from './SegmentedControl.module.css';

export interface Segment<T extends string> {
  value: T;
  label: ReactNode;
  title?: string | undefined;
}

const STEP: Record<string, number> = { ArrowRight: 1, ArrowDown: 1, ArrowLeft: -1, ArrowUp: -1 };

/**
 * One choice among a few, side by side (UX3, ADR 0102): a radio group, as ARIA has it. It is one
 * Tab stop (the chosen segment); the arrow keys move the choice (round the ends), Home and End go
 * to the ends. Every single-choice strip of the app is one: the trader profiles, a period, a side.
 */
export function SegmentedControl<T extends string>({
  label,
  options,
  value,
  onChange,
  className,
}: {
  /** The group's accessible name. */
  label: string;
  options: readonly Segment<T>[];
  value: T;
  onChange: (value: T) => void;
  className?: string | undefined;
}) {
  const group = useRef<HTMLDivElement>(null);

  const onKeyDown = (event: KeyboardEvent<HTMLDivElement>) => {
    const at = options.findIndex((o) => o.value === value);
    const n = options.length;
    const next =
      event.key in STEP
        ? (at + (STEP[event.key] ?? 0) + n) % n
        : event.key === 'Home'
          ? 0
          : event.key === 'End'
            ? n - 1
            : undefined;
    const option = next === undefined ? undefined : options[next];
    if (option === undefined) return;
    event.preventDefault();
    onChange(option.value);
    group.current?.querySelectorAll<HTMLButtonElement>('[role="radio"]')[next ?? 0]?.focus();
  };

  return (
    <div
      ref={group}
      role="radiogroup"
      aria-label={label}
      className={[styles.group, className].filter(Boolean).join(' ')}
      onKeyDown={onKeyDown}
    >
      {options.map((o, i) => (
        <button
          key={o.value}
          type="button"
          role="radio"
          aria-checked={o.value === value}
          // With no option chosen the first is the Tab stop.
          tabIndex={
            o.value === value || (i === 0 && !options.some((x) => x.value === value)) ? 0 : -1
          }
          title={o.title}
          className={styles.segment}
          onClick={() => {
            if (o.value !== value) onChange(o.value);
          }}
        >
          {o.label}
        </button>
      ))}
    </div>
  );
}
