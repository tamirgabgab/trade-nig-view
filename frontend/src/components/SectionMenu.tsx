import {
  SECTION_TITLES,
  SECTIONS,
  sectionHeadingId,
  useStrategyStore,
} from '../store/strategyStore.ts';
import { AnchorRow } from './AnchorRow.tsx';

const ANCHORS = SECTIONS.map((id) => ({
  title: SECTION_TITLES[id],
  heading: () => document.getElementById(sectionHeadingId(id)),
}));

/** The Strategy tab's anchor menu (UX8): an anchor unfolds its section too. */
export function SectionMenu() {
  return (
    <AnchorRow
      label="Strategy sections"
      anchors={ANCHORS}
      onGo={(title) => {
        const id = SECTIONS.find((s) => SECTION_TITLES[s] === title);
        if (id !== undefined) useStrategyStore.getState().setOpen(id, true);
      }}
    />
  );
}
