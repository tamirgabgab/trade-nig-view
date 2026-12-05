import { useUiStore } from '../store/uiStore.ts';
import styles from './SkipLinks.module.css';

/** Focus `target` (made focusable from script only when it is not focusable already). */
function focus(target: HTMLElement | null | undefined) {
  if (target == null) return;
  if (!target.hasAttribute('tabindex')) target.tabIndex = -1;
  target.focus();
}

/** The open view's start: the chart, or the shown page's title. */
function content(chart: boolean): HTMLElement | null | undefined {
  if (chart) return document.getElementById('chart-main');
  return [...document.querySelectorAll<HTMLElement>('h1[data-page-title]')].find(
    (h) => h.closest('[hidden]') === null && h.offsetParent !== null,
  );
}

/** The side panel when it is open, else the rail's stop. */
function sidePanel(): HTMLElement | null | undefined {
  const panel = document.getElementById('side-panel');
  if (panel !== null) return panel;
  return document.querySelector<HTMLElement>('#sidebar-rail button[tabindex="0"]');
}

/**
 * Skip links (UX9): the first Tab stops, shown only while focused. "Skip to content" goes past the
 * top bar (and on the chart past the drawing tools) to the view's start; on the chart, "Skip to
 * the side panel" goes to the open panel, else the rail.
 */
export function SkipLinks() {
  const chart = useUiStore((s) => s.view === 'chart');
  return (
    <nav className={styles.links} aria-label="Skip links">
      <button
        type="button"
        className={styles.link}
        onClick={() => {
          focus(content(chart));
        }}
      >
        Skip to content
      </button>
      {chart && (
        <button
          type="button"
          className={styles.link}
          onClick={() => {
            focus(sidePanel());
          }}
        >
          Skip to the side panel
        </button>
      )}
    </nav>
  );
}
