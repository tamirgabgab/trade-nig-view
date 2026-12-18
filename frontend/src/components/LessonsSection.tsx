import type { ReactNode } from 'react';

import {
  TAG_GROUPS,
  type JournalGroup,
  type JournalLessons,
  type JournalTag,
} from '../api/journal.ts';
import styles from './ForecastPanel.module.css';
import own from './LessonsSection.module.css';
import cols from './PanelColumns.module.css';
import { format } from './formatNumber.ts';
import { LearnLink } from './LearnLink.tsx';
import { LessonsCalendar } from './LessonsCalendar.tsx';
import { LessonsHeatmap } from './LessonsHeatmap.tsx';
import { LessonsTable } from './LessonsTable.tsx';
import { PaperLessonsTable } from './PaperLessonsTable.tsx';

/**
 * The journal's lessons (LP4, ADR 0153), above the decisions: what each tag made or cost against
 * the decisions without it, the mean R by weekday and hour, each day's total R, and the paper
 * trades by strategy. Every number is the backend's; no advice and no score. A tag's row or a
 * day filters the decisions below.
 */
export function LessonsSection({
  lessons,
  skipped,
  tags,
  tagged,
  pickTag,
  day,
  pickDay,
  notes,
  note,
}: {
  lessons: JournalLessons;
  skipped: JournalGroup;
  tags: readonly JournalTag[];
  tagged: number | null;
  pickTag: (id: number | null) => void;
  day: string | null;
  pickDay: (day: string) => void;
  /** Each noted day's text (XY4). */
  notes: ReadonlyMap<string, string>;
  /** The picked day's note, under the calendar. */
  note: ReactNode;
}) {
  const byId = new Map(tags.map((t) => [t.id, t]));
  const pct = (x: number | null) => format(x, 'fraction');
  return (
    <section className={`${styles.section} ${cols.span}`} aria-label="Lessons">
      <h3 className={styles.heading}>
        Lessons
        <span className={styles.how}>
          <LearnLink target="decision-journal">how they are counted</LearnLink>
        </span>
      </h3>
      <p className={styles.note}>
        {format(lessons.decisions, 'count')} entered decisions closed with an R: void, open and
        skipped ones are left out. A tag is called worse or better only when it survives the family
        test across every tag (the false discovery rate of Settings, Quant).
      </p>
      {/* The tag tables two by two when the panel is wide (UT3). */}
      <div className={cols.columns}>
        {TAG_GROUPS.map(([group, name]) => {
          const rows = lessons.tags.flatMap((c) => {
            const t = byId.get(c.tag);
            if (t?.group !== group) return [];
            const pick = () => {
              pickTag(tagged === t.id ? null : t.id);
            };
            return [{ key: String(t.id), name: t.name, c, picked: tagged === t.id, pick }];
          });
          return (
            rows.length > 0 && (
              <div key={group} role="group" aria-label={name}>
                <LessonsTable label={`${name} tags`} head={name} kind="ratio" rows={rows} />
              </div>
            )
          );
        })}
      </div>
      <h4 className={own.part}>Skipped, as if taken</h4>
      <p className={styles.note}>
        {format(skipped.decisions, 'count')} skipped decisions, apart from the rest
        {skipped.hit === null
          ? ''
          : `: target first ${pct(skipped.hit)} (${pct(skipped.low)} to ${pct(skipped.high)})`}
        {skipped.mean_r === null ? '' : `, mean R ${format(skipped.mean_r, 'ratio')}`}.
      </p>
      <h4 className={own.part}>Mean R by weekday and hour of the decision</h4>
      {lessons.hours.length === 0 ? (
        <p className={styles.note}>No decision yet.</p>
      ) : (
        <LessonsHeatmap hours={lessons.hours} />
      )}
      <h4 className={own.part}>Total R by day</h4>
      <LessonsCalendar days={lessons.days} notes={notes} picked={day} pick={pickDay} />
      {note}
      <PaperLessonsTable />
      <p className={styles.note}>
        The exchange&apos;s clock, not the display&apos;s: the hour the decision was recorded, the
        day its outcome closed. A few decisions say little: the intervals are wide and a tag under
        its minimum (Settings, Day trading, Journal) says too few. An outcome is known only
        afterwards; these say what happened, not what to do.
      </p>
    </section>
  );
}
