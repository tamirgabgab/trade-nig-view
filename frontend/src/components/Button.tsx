import type { ButtonHTMLAttributes, Ref } from 'react';

import styles from './Button.module.css';

export type ButtonVariant = 'primary' | 'secondary' | 'ghost' | 'danger';

/**
 * The app's button (UX3, ADR 0102). `primary` is filled, one a screen: its main action (Run,
 * Start the account); `secondary` is outlined, every other action; `ghost` has no border, a
 * light action among many (Clear, Show more); `danger` is outlined in red, the button that opens
 * a destructive action (Retire, Delete), and `filled` only on the confirm button of its dialog.
 * `size` md (32 px) for forms and dialogs, sm (28 px) in the dense sidebar and toolbars.
 */
export function Button({
  variant = 'secondary',
  size = 'md',
  filled = false,
  type = 'button',
  className,
  ref,
  ...props
}: ButtonHTMLAttributes<HTMLButtonElement> & {
  variant?: ButtonVariant;
  size?: 'sm' | 'md';
  /** Danger only: the red-filled confirm button of a destructive action's dialog. */
  filled?: boolean;
  ref?: Ref<HTMLButtonElement> | undefined;
}) {
  return (
    <button
      {...props}
      ref={ref}
      type={type}
      className={[styles.button, className].filter(Boolean).join(' ')}
      data-variant={variant}
      data-size={size}
      data-filled={variant === 'danger' && filled ? '' : undefined}
    />
  );
}
