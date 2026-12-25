import { useEffect, type RefObject } from 'react';

import { goToHeading } from '../components/goToHeading.ts';
import { useUiStore } from '../store/uiStore.ts';

/** Some sections are drawn only with something to show: how long one is waited for. */
const WAIT_MS = 10_000;

/** A section picked in Ctrl+K (WV3): gone to once, as soon as it is drawn on `page`. */
export function useSectionGo(page: RefObject<HTMLElement | null>): void {
  const go = useUiStore((s) => (s.rowGo?.place === 'portfolio' ? s.rowGo : null));
  useEffect(() => {
    const here = page.current;
    if (go === null || here === null) return;
    const look = () => {
      const heading = [...here.querySelectorAll<HTMLElement>('section h2')].find(
        (h) => h.closest('section')?.getAttribute('aria-label') === go.id,
      );
      if (heading === undefined) return;
      goToHeading(heading);
      done();
    };
    const watch = new MutationObserver(look);
    const done = () => {
      useUiStore.setState({ rowGo: null }); // ends this effect
    };
    watch.observe(here, { childList: true, subtree: true });
    const timer = window.setTimeout(done, WAIT_MS);
    look();
    return () => {
      watch.disconnect();
      window.clearTimeout(timer);
    };
  }, [go, page]);
}
