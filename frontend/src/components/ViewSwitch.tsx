import { useUiStore, type View } from '../store/uiStore.ts';
import { IconButton } from './IconButton.tsx';
import styles from './ViewSwitch.module.css';

/** In the switch's order. The tooltip leads with a verb; the name is the visible word. */
const VIEWS: { view: View; label: string; tooltip: string }[] = [
  {
    view: 'chart',
    label: 'Chart',
    tooltip: 'Go to the chart',
  },
  {
    view: 'markets',
    label: 'Markets',
    tooltip: 'Go to the markets: indexes, sectors, movers',
  },
  {
    view: 'research',
    label: 'Sectors',
    tooltip: 'Go to the sectors: returns, map, strength, correlation, rotation, breadth',
  },
  {
    view: 'planner',
    label: 'Planner',
    tooltip: 'Go to the planner: home vs market',
  },
  {
    view: 'agents',
    label: 'Agents',
    tooltip: 'Go to the agents: recommendations, accounts and paper agents',
  },
];

/** The two pages of every day (DP1). Not on the chart, whose own controls fill the bar: there they
 *  are buttons of the rail. */
const PAGES: typeof VIEWS = [
  { view: 'today', label: 'Today', tooltip: 'Go to Today: what changed since the last look' },
  { view: 'portfolio', label: 'Portfolio', tooltip: 'Go to your real portfolio' },
];

/** The app's views as a segmented control at the start of the top bar; the open one is current. */
export function ViewSwitch() {
  const current = useUiStore((s) => s.view);
  const setView = useUiStore((s) => s.setView);
  return (
    <nav className={styles.switch} aria-label="Views">
      {[...VIEWS, ...(current === 'chart' ? [] : PAGES)].map(({ view, label, tooltip }) => (
        <IconButton
          key={label}
          className={styles.item}
          label={label}
          tooltip={tooltip}
          // The name, not an icon (UX5: five bare icons did not say where they lead).
          icon={<span className={styles.word}>{label}</span>}
          aria-current={view === current ? 'page' : undefined}
          onClick={() => {
            if (view !== current) setView(view);
          }}
        />
      ))}
    </nav>
  );
}
