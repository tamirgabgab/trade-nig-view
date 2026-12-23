import type { ReactNode } from 'react';

import { useSettingsStore } from '../store/settingsStore.ts';
import { PAGE_BACKDROPS } from './backdrop.ts';
import { ChartBackdrop } from './ChartBackdrop.tsx';
import styles from './PageBackdrop.module.css';

/** The image's most on a page, whatever its dim: 6 % (ER6). */
const IMAGE_MAX = 0.06;

/**
 * A page's body over Settings' chart background (ER6, Today and Markets), when Settings ›
 * Appearance asks for it: half as strong as on the chart (the image at most 6 %), under the
 * content, so it shows only between the cards, which stay opaque. The frame is always there,
 * so turning it on or off never remounts the page.
 */
export function PageBackdrop({ children }: { children: ReactNode }) {
  const on = useSettingsStore((s) => s.pageBackdrop);
  const kind = useSettingsStore((s) => s.backdrop);
  const imageDim = useSettingsStore((s) => s.imageDim);
  return (
    <div className={styles.frame}>
      {on && PAGE_BACKDROPS.has(kind) && (
        <div
          className={styles.layer}
          data-testid="page-backdrop"
          data-backdrop={kind}
          style={
            kind === 'image' ? { opacity: Math.min(0.5, IMAGE_MAX / (1 - imageDim)) } : undefined
          }
        >
          {/* Only still kinds come here: they need no bars, symbol or engine. */}
          <ChartBackdrop
            kind={kind}
            bars={[]}
            symbol=""
            adjusted={false}
            zone="UTC"
            engine={null}
          />
        </div>
      )}
      {children}
    </div>
  );
}
