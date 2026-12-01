import { ChartCandlestick, LayoutGrid, Microscope, Scale } from 'lucide-react';
import type { ReactNode } from 'react';

import { useUiStore, type View } from '../store/uiStore.ts';
import { IconButton } from './IconButton.tsx';
import toolbar from './Toolbar.module.css';
import styles from './ViewSwitch.module.css';

const ICON_SIZE = 16;

/** In the switch's order; a view without `view` is not built yet (Markets, G5). The tooltip leads
 * with a verb; the name is the visible word. */
const VIEWS: { view?: View; label: string; tooltip: string; icon: ReactNode }[] = [
  {
    view: 'chart',
    label: 'Chart',
    tooltip: 'Go to the chart',
    icon: <ChartCandlestick size={ICON_SIZE} />,
  },
  { label: 'Markets', tooltip: 'Go to the markets', icon: <LayoutGrid size={ICON_SIZE} /> },
  {
    view: 'research',
    label: 'Research',
    tooltip: 'Go to research: sectors',
    icon: <Microscope size={ICON_SIZE} />,
  },
  {
    view: 'planner',
    label: 'Planner',
    tooltip: 'Go to the planner: home vs market',
    icon: <Scale size={ICON_SIZE} />,
  },
];

/** The app's views as a segmented control at the start of the top bar; the open one is current. */
export function ViewSwitch() {
  const current = useUiStore((s) => s.view);
  const setView = useUiStore((s) => s.setView);
  return (
    <nav className={styles.switch} aria-label="Views">
      {VIEWS.map(({ view, label, tooltip, icon }) => (
        <IconButton
          key={label}
          className={view === undefined ? `${styles.item} ${toolbar.placeholder}` : styles.item}
          label={label}
          tooltip={tooltip}
          // The word is the switch's own (not IconButton's `text`): it folds at its own width.
          icon={
            <>
              {icon}
              <span className={styles.word}>{label}</span>
            </>
          }
          comingIn={view === undefined ? 'G5' : undefined}
          aria-current={view === current ? 'page' : undefined}
          onClick={() => {
            if (view !== undefined && view !== current) setView(view);
          }}
        />
      ))}
    </nav>
  );
}
