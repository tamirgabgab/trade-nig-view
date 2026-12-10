import panel from './IndicatorSettingsPanel.module.css';
import { NEWS_TAGS, type NewsKnobs } from './newsView.ts';
import { NumberField } from './NumberField.tsx';
import styles from './SettingsDialog.module.css';

/**
 * Settings › Day trading › News (DT8, ADR 0128): MOVING's threshold, which tags the News tab shows
 * and how many days New and the earnings headlines look back; DEF8: how many earnings headlines and
 * bars with headlines it lists, and whether the chart shows the news marks.
 */
export function NewsSettingsFields({
  news,
  edit,
}: {
  news: NewsKnobs;
  edit: (change: Partial<NewsKnobs>) => void;
}) {
  const shown = news.tags;
  return (
    <fieldset className={styles.group}>
      <legend className={panel.label}>News</legend>
      <NumberField
        label="MOVING at % from yesterday’s close"
        text="MOVING"
        unit="%"
        value={news.moving_pct}
        above={0}
        max={100}
        step={0.5}
        inline
        onCommit={(v) => {
          edit({ moving_pct: v });
        }}
      />
      <NumberField
        label="New and earnings headlines, days back"
        kind="count"
        value={news.days_back}
        min={1}
        max={90}
        step={1}
        inline
        onCommit={(v) => {
          edit({ days_back: Math.round(v) });
        }}
      />
      <NumberField
        label="Earnings headlines shown"
        kind="count"
        value={news.earnings_shown}
        min={1}
        max={10}
        step={1}
        inline
        onCommit={(v) => {
          edit({ earnings_shown: Math.round(v) });
        }}
      />
      <NumberField
        label="Bars with headlines listed"
        kind="count"
        value={news.bars_listed}
        min={5}
        max={200}
        step={5}
        inline
        onCommit={(v) => {
          edit({ bars_listed: Math.round(v) });
        }}
      />
      <label className={panel.check}>
        <input
          type="checkbox"
          checked={news.marks}
          onChange={(event) => {
            edit({ marks: event.target.checked });
          }}
        />
        Show news marks on the chart
      </label>
      <fieldset className={styles.group}>
        <legend className={panel.label}>Tags shown</legend>
        {NEWS_TAGS.map((tag) => (
          <label key={tag} className={panel.check}>
            <input
              type="checkbox"
              checked={shown.includes(tag)}
              onChange={(event) => {
                const on = event.target.checked;
                edit({ tags: NEWS_TAGS.filter((t) => (t === tag ? on : shown.includes(t))) });
              }}
            />
            {tag}
          </label>
        ))}
      </fieldset>
      <p className={styles.hint}>
        Tags are keyword rules, with no sentiment; hiding one changes only what the News tab shows,
        never a count.
      </p>
    </fieldset>
  );
}
