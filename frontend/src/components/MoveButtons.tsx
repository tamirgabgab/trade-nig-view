import { ChevronDown, ChevronUp } from 'lucide-react';

import { IconButton } from './IconButton.tsx';

/** A row's arrows in an ordered list. At an end the arrow does nothing but keeps the focus: a
 *  `disabled` one drops it to the page, and a dialog no longer hears Esc and Tab (DH6). */
export function MoveButtons({
  name,
  at,
  count,
  onMove,
}: {
  name: string;
  at: number;
  count: number;
  onMove: (by: -1 | 1) => void;
}) {
  return ([-1, 1] as const).map((by) => {
    const end = at === (by === -1 ? 0 : count - 1);
    return (
      <IconButton
        key={by}
        label={`Move ${name} ${by === -1 ? 'up' : 'down'}`}
        icon={by === -1 ? <ChevronUp size={16} /> : <ChevronDown size={16} />}
        aria-disabled={end}
        onClick={() => {
          if (!end) onMove(by);
        }}
      />
    );
  });
}
