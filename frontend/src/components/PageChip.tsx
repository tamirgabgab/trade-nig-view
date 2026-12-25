import { useRef } from 'react';

import { useUiStore } from '../store/uiStore.ts';
import { PageChipButton } from './PageChipButton.tsx';
import { RAIL_PAGES } from './railItems.ts';

/** After the view switch while a rail page is open (ER4): its icon and name, and a menu of the
 *  rail's pages. They stay out of the switch, which already fills the bar (ADR 0192, 0228). */
export function PageChip() {
  const view = useUiStore((s) => s.view);
  const page = RAIL_PAGES.find((p) => p.id === view);
  // Another page picked in the menu: the next page's chip takes the focus over (ER7).
  const pickedRef = useRef(false);
  // A chip of its own per page: a menu left open by a hotkey's or Back's move does not come back.
  return page ? <PageChipButton key={page.id} page={page} pickedRef={pickedRef} /> : null;
}
