import { Star } from 'lucide-react';

import { defaultParams, optionLabel, type IndicatorInfo } from '../api/indicators.ts';
import { useIndicatorPicks } from '../store/indicatorPicksStore.ts';
import styles from './IndicatorsDialog.module.css';
import { IndicatorPreviewChart } from './IndicatorPreviewChart.tsx';

/**
 * The indicators dialog's right column (ADR 0076): the highlighted indicator's name, description
 * and default inputs, drawn on the chart, with Add, Learn and its favourite toggle.
 */
export function IndicatorPreview({
  spec,
  full,
  onAdd,
  onLearn,
}: {
  spec: IndicatorInfo;
  /** The chart has the most indicators it takes. */
  full: boolean;
  onAdd: () => void;
  onLearn: () => void;
}) {
  const favourite = useIndicatorPicks((s) => s.favourites.includes(spec.id));
  const toggleFavourite = useIndicatorPicks((s) => s.toggleFavourite);
  const params = defaultParams(spec);

  return (
    <section className={styles.preview} aria-label="Preview">
      <h3 className={styles.previewTitle}>
        {spec.name} <span className={styles.short}>{spec.shortName}</span>
      </h3>
      {spec.intradayOnly && <span className={styles.tag}>Intraday only</span>}
      <p className={styles.description}>{spec.description}</p>
      <IndicatorPreviewChart spec={spec} />
      {spec.params.length > 0 && (
        <dl className={styles.inputs}>
          {spec.params.map((p) => {
            const value = params[p.name];
            return (
              <div key={p.name}>
                <dt>{p.label}</dt>
                <dd>
                  {typeof value === 'boolean'
                    ? value
                      ? 'on'
                      : 'off'
                    : optionLabel(p, String(value))}
                </dd>
              </div>
            );
          })}
        </dl>
      )}
      <div className={styles.actions}>
        <button type="button" className={styles.add} disabled={full} onClick={onAdd}>
          Add to chart
        </button>
        <button type="button" className={styles.secondary} onClick={onLearn}>
          Learn
        </button>
        <button
          type="button"
          className={styles.secondary}
          aria-pressed={favourite}
          title="Favourite (F in the list)"
          onClick={() => {
            toggleFavourite(spec.id);
          }}
        >
          <Star size={14} aria-hidden="true" className={favourite ? styles.starOn : undefined} />
          Favourite
        </button>
      </div>
    </section>
  );
}
