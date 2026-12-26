import { ChevronLeft, ChevronRight } from 'lucide-react';

import { Button } from './Button.tsx';

/** A page's arrow to the one before or after it (a day's, a symbol's). With nowhere to `go` it
 *  stays, so the focus does; `title` says where it goes, or why it does not. */
export function StepButton({
  label,
  forward = false,
  title,
  go,
}: {
  label: string;
  forward?: boolean;
  title?: string;
  go?: () => void;
}) {
  const Icon = forward ? ChevronRight : ChevronLeft;
  return (
    <Button
      variant="ghost"
      aria-label={label}
      aria-disabled={go === undefined || undefined}
      title={title}
      onClick={go}
    >
      <Icon size={16} aria-hidden />
    </Button>
  );
}
