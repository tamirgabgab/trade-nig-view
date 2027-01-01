import { LayoutGrid } from 'lucide-react';

import { openWall, type WallSource } from '../store/wallStore.ts';
import { Button } from './Button.tsx';
import { IconButton } from './IconButton.tsx';

const TITLE = 'See its symbols as small charts, on the wall';

/** Opens the wall of charts on a list (WV4); an icon alone where the bar is narrow. */
export function WallButton({
  source,
  disabled = false,
  icon = false,
}: {
  source: WallSource;
  disabled?: boolean;
  icon?: boolean;
}) {
  const open = () => {
    openWall(source);
  };
  return icon ? (
    <IconButton
      label="Wall"
      tooltip={TITLE}
      icon={<LayoutGrid size={18} />}
      tooltipSide="bottom-end"
      disabled={disabled}
      onClick={open}
    />
  ) : (
    <Button data-edits="" size="sm" title={TITLE} disabled={disabled} onClick={open}>
      Wall
    </Button>
  );
}
