import { CircleQuestionMark } from 'lucide-react';

import { PAGE_PREFIX, useUiStore } from '../store/uiStore.ts';
import { IconButton } from './IconButton.tsx';

/**
 * The `?` of a panel or dialog: opens the user guide (docs/guide) at its section in the learn
 * drawer. `section` is `<chapter slug>#<heading anchor>`, e.g. `guide-chart#the-watchlist`;
 * `before` runs first (a dialog closes itself so the drawer is not under it).
 */
export function GuideButton({ section, before }: { section: string; before?: () => void }) {
  const openLearn = useUiStore((s) => s.openLearn);
  return (
    <IconButton
      label="Open its guide section"
      icon={<CircleQuestionMark size={16} />}
      tooltipSide="bottom-end"
      data-guide=""
      onClick={() => {
        before?.();
        openLearn(`${PAGE_PREFIX}${section}`);
      }}
    />
  );
}
