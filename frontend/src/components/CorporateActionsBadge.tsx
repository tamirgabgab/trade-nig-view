import { TriangleAlert } from 'lucide-react';

import { useCorporateActions } from '../api/quality.ts';
import { useUiStore } from '../store/uiStore.ts';
import styles from './CorporateActionsBadge.module.css';
import { IconButton } from './IconButton.tsx';

/** A warning in the legend when Alpaca and Yahoo disagree on the symbol's dividends or splits
 *  (A4b, ADR 0061); a click opens the Data quality tab. Nothing while they agree. */
export function CorporateActionsBadge({
  symbol,
  className,
}: {
  symbol: string;
  className?: string | undefined;
}) {
  const n = useCorporateActions(symbol).data?.disagreements ?? 0;
  if (n === 0) return null;
  return (
    <IconButton
      className={[className, styles.warning].filter(Boolean).join(' ')}
      label={`Alpaca and Yahoo disagree on ${String(n)} corporate action${n === 1 ? '' : 's'}: open Data quality`}
      icon={<TriangleAlert size={12} />}
      onClick={() => {
        useUiStore.getState().openSidebar('quality');
      }}
    />
  );
}
