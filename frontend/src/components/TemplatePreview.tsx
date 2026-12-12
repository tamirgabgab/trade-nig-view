import type { IndicatorInfo } from '../api/indicators.ts';
import type { Template } from '../api/templates.ts';
import styles from './IndicatorsDialog.module.css';
import { itemLabels } from './templateActions.ts';

/** The Indicators dialog's preview of a template (LP6): its indicators, or why it can't apply. */
export function TemplatePreview({
  template,
  specs,
}: {
  template: Template;
  specs: readonly IndicatorInfo[];
}) {
  return (
    <div className={styles.preview}>
      <h3 className={styles.previewTitle}>{template.name}</h3>
      {template.problems.length > 0 ? (
        <>
          <p className={styles.previewNote} role="note">
            Can't apply: the indicator list has changed since it was saved. Add the indicators again
            and save over it, or delete it.
          </p>
          <ul className={styles.problems} aria-label="Problems">
            {template.problems.map((p) => (
              <li key={p}>{p}</li>
            ))}
          </ul>
        </>
      ) : (
        <p className={styles.previewNote}>
          Replace puts these on the active chart in place of its indicators; Add puts them beside
          them (one already there is skipped).
        </p>
      )}
      <ul className={styles.templateItems} aria-label="Indicators in the template">
        {itemLabels(template.items, specs).map((label, i) => (
          <li key={`${label}-${String(i)}`}>{label}</li>
        ))}
      </ul>
    </div>
  );
}
