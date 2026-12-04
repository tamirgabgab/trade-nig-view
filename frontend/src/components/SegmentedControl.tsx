import { useRef, type KeyboardEvent, type ReactNode } from 'react';

import styles from './SegmentedControl.module.css';

export interface Segment<T extends string> {
  value: T;
  label: ReactNode;
  /** The accessible name when the label is not text (an icon). */
  name?: string | undefined;
  disabled?: boolean | undefined;
  title?: string | undefined;
}

/**
 * One choice among a few, side by side (UX3, ADR 0102): a radio group, as ARIA has it. It is one
 * Tab stop (the chosen segment); the arrow keys move the choice, Home and End go to the ends, and
 * a disabled segment is passed over. Every single-choice strip of the app is one: the trader
 * profiles, a period, a side.
 */
export function SegmentedControl<T extends string>({
  label,
  options,
  value,
  onChange,
  size = 'sm',
  className,
}: {
  /** The group's accessible name. */
  label: string;
  options: readonly Segment<T>[];
  value: T;
  onChange: (value: T) => void;
  size?: 'sm' | 'md';
  className?: string | undefined;
}) {
  const group = useRef<HTMLDivElement>(null);
  const enabled = options.filter((o) => o.disabled !== true);
  // With no segment chosen (or a disabled one), the first enabled is the Tab stop.
  const stop = enabled.some((o) => o.value === value) ? value : enabled[0]?.value;

  const onKeyDown = (event: KeyboardEvent<HTMLDivElement>) => {
    const at = enabled.findIndex((o) => o.value === stop);
    const step: Record<string, number> = {
      ArrowRight: 1,
      ArrowDown: 1,
      ArrowLeft: -1,
      ArrowUp: -1,
    };
    let next: number | undefined;
    if (event.key in step) next = (at + (step[event.key] ?? 0) + enabled.length) % enabled.length;
    else if (event.key === 'Home') next = 0;
    else if (event.key === 'End') next = enabled.length - 1;
    const option = next === undefined ? undefined : enabled[next];
    if (option === undefined) return;
    event.preventDefault();
    onChange(option.value);
    group.current
      ?.querySelector<HTMLButtonElement>(`[data-value="${CSS.escape(option.value)}"]`)
      ?.focus();
  };

  return (
    <div
      ref={group}
      role="radiogroup"
      aria-label={label}
      className={[styles.group, className].filter(Boolean).join(' ')}
      data-size={size}
      onKeyDown={onKeyDown}
    >
      {options.map((o) => (
        <button
          key={o.value}
          type="button"
          role="radio"
          aria-checked={o.value === value}
          aria-label={o.name}
          data-value={o.value}
          tabIndex={o.value === stop ? 0 : -1}
          disabled={o.disabled}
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
