import { NotebookPen } from 'lucide-react';
import { useRef, useState } from 'react';

import { errorText } from '../api/client.ts';
import { useSymbols } from '../api/market.ts';
import {
  TAG_GROUPS,
  useJournal,
  useJournalActions,
  useJournalDays,
  useJournalTags,
  useTagActions,
  type JournalDiagram,
  type JournalTag,
  type JournalEntry,
  type JournalGroup,
} from '../api/journal.ts';
import { useChartStore } from '../store/chartStore.ts';
import { useUiStore } from '../store/uiStore.ts';
import { Badge } from './Badge.tsx';
import { Button } from './Button.tsx';
import { CsvButton } from './CsvButton.tsx';
import { csvFileName } from './csv.ts';
import { journalDecisions, journalNotes, zonesOf } from './csvTables.ts';
import { DayNote } from './DayNote.tsx';
import { EmptyState } from './EmptyState.tsx';
import { EventTime } from './EventTime.tsx';
import styles from './ForecastPanel.module.css';
import own from './JournalPanel.module.css';
import cols from './PanelColumns.module.css';
import { amountsIn, format } from './formatNumber.ts';
import { BROKE, calibrationOf, OUTCOMES } from './journalView.ts';
import { LearnLink } from './LearnLink.tsx';
import { LessonsSection } from './LessonsSection.tsx';
import { localToday } from './lessonsView.ts';
import { ReliabilityChart } from './ReliabilityChart.tsx';
import { Skeleton } from './Skeleton.tsx';
import { TagPicker } from './TagPicker.tsx';
import { useRowFocus } from './useRowFocus.ts';
import { LEVELS } from './sizingView.ts';
import { symbolName } from './symbolName.ts';
import { Term } from './Term.tsx';

const NOT_YET = 'Not enough yet';
const pct = (x: number | null) => format(x, 'fraction');

/**
 * The Trade plan's Journal tab (DT13, ADR 0133): every decision recorded in Check, of
 * every symbol, newest first, with what was known then and how it ended; how sure the user was
 * against how often they were right, beside DT11's model on the same decisions and a constant;
 * and the decisions that broke the user's own rules against the rest. Every number is the
 * backend's, shown through `format`.
 */
export function JournalPanel() {
  const journal = useJournal();
  const symbol = useChartStore((s) => s.symbol);
  const symbols = useSymbols().data;
  const [mine, setMine] = useState(false);
  const tagList = useJournalTags();
  const tags = tagList.data ?? [];
  const [picked, setTagged] = useState<number | null>(null);
  // A tag deleted since it was picked filters nothing (the list reads Any tag again).
  const tagged = tags.some((t) => t.id === picked) ? picked : null;
  // A day of the lessons' calendar (LP4); its decisions are the backend's, read at each render.
  // Any day picked opens its note (XY4), one with a result filters the decisions too.
  const [day, setDay] = useState<string | null>(null);
  const notesQuery = useJournalDays();
  const days = notesQuery.data ?? []; // a deleted note's row too, empty, with its revision
  const noted = days.filter((n) => n.text !== '');
  const notes = new Map(noted.map((n) => [n.day, n.text]));
  const [noteFocus, setNoteFocus] = useState(0);
  const note =
    day === null ? null : (
      <>
        <DayNote key={day} day={day} note={days.find((n) => n.day === day)} focus={noteFocus} />
        {day <= localToday() && (
          <Button
            size="sm"
            title="Everything the app has of this day: the portfolio, the market, what fired"
            onClick={() => {
              useUiStore.getState().openPage('day', day);
            }}
          >
            Open the day’s page
          </Button>
        )}
      </>
    );
  const noteButton = (
    <Button
      size="sm"
      title="The picked day's note, else today's"
      onClick={() => {
        setDay(day ?? localToday());
        setNoteFocus((n) => n + 1);
      }}
    >
      Day note
    </Button>
  );
  const box = useRef<HTMLUListElement>(null);
  const focus = useRowFocus((go) => (go.place === 'journal' ? go.id : null), { box });

  if (journal.isError) {
    return (
      <p className={styles.empty} role="alert">
        No journal: {errorText(journal.error)}
      </p>
    );
  }
  if (journal.data === undefined) return <Skeleton label="Reading the journal…" />;
  const j = journal.data;
  if (j.entries.length === 0) {
    return (
      <div className={styles.panel}>
        <EmptyState icon={<NotebookPen size={20} />}>
          No decisions yet. Record one in Check: your probability that the target comes before the
          stop, entered or skipped.
        </EmptyState>
        <section className={styles.section} aria-label="Day note">
          {noteButton}
          {note}
        </section>
      </div>
    );
  }
  // A day without a result filters nothing: it was picked for its note.
  const dayIds = day === null ? null : (j.lessons.days.find((d) => d.day === day)?.ids ?? null);
  const shown = j.entries.filter(
    (e) =>
      (!mine || e.decision.symbol === symbol) &&
      (tagged === null || e.tags.includes(tagged)) &&
      (dayIds === null || dayIds.includes(e.id)),
  );
  return (
    // Its sections two by two when the panel is wide (UT3).
    <div className={`${styles.panel} ${cols.columns}`}>
      <section className={styles.section} aria-label="Calibration">
        <h3 className={styles.heading}>
          How sure against how often right
          <span className={styles.how}>
            <LearnLink target="decision-journal">how it is scored</LearnLink>
          </span>
        </h3>
        <div className={own.diagrams}>
          <figure className={own.diagram}>
            <figcaption>You, {format(j.user.n, 'count')} closed</figcaption>
            <ReliabilityChart
              calibration={calibrationOf(j.user)}
              label="Your reliability: your probability against how often the target came first"
            />
          </figure>
          <figure className={own.diagram}>
            <figcaption>DT11, the same {format(j.model.n, 'count')}</figcaption>
            <ReliabilityChart
              calibration={calibrationOf(j.model)}
              label="DT11's reliability on the same decisions"
            />
          </figure>
        </div>
        <Briers j={j} />
        <Bins user={j.user} model={j.model} />
        <p className={styles.note}>
          Scored on the decisions closed at the target or the stop, not voided; neither and not
          filled are counted below. The constant is the share hit among the decisions known before
          each one. A bin or a Brier under its minimum (Settings, Day trading, Journal) shows none.
        </p>
      </section>
      <Rules j={j} />
      <LessonsSection
        lessons={j.lessons}
        skipped={j.skipped}
        tags={tags}
        tagged={tagged}
        pickTag={setTagged}
        day={day}
        pickDay={(d) => {
          setDay(day === d ? null : d);
          setNoteFocus(0); // a pick in the calendar keeps the focus there
        }}
        notes={notes}
        note={note}
      />
      <section className={styles.section} aria-label="Decisions">
        <h3 className={styles.heading}>Decisions</h3>
        <label className={styles.check}>
          <input
            type="checkbox"
            checked={mine}
            onChange={(event) => {
              setMine(event.target.checked);
            }}
          />
          Only {symbolName(symbol)}
        </label>
        <label className={`${styles.field} ${own.field}`}>
          Tag
          <select
            value={tagged ?? ''}
            onChange={(event) => {
              setTagged(event.target.value === '' ? null : Number(event.target.value));
            }}
          >
            <option value="">Any tag</option>
            {TAG_GROUPS.map(([group, name]) => (
              <optgroup key={group} label={name}>
                {tags
                  .filter((t) => t.group === group)
                  .map((t) => (
                    <option key={t.id} value={t.id}>
                      {t.name}
                    </option>
                  ))}
              </optgroup>
            ))}
          </select>
        </label>
        {shown.length > 0 && tagList.isSuccess && (
          <CsvButton
            size="sm"
            name="decisions"
            table={() => journalDecisions(shown, tags, zonesOf(symbols))}
            file={() => csvFileName(['journal', mine ? symbol : null])}
          />
        )}
        {noteButton}
        {noted.length > 0 && (
          <CsvButton
            size="sm"
            name="day notes"
            table={() => journalNotes(noted)}
            file={() => csvFileName(['journal', 'notes'])}
          />
        )}
        {dayIds !== null && (
          <p className={styles.note}>
            Outcomes closed on {day}{' '}
            <Button
              variant="ghost"
              size="sm"
              onClick={() => {
                setDay(null);
              }}
            >
              Clear the day
            </Button>
          </p>
        )}
        {shown.length === 0 && <p className={styles.note}>No decision matches.</p>}
        <ul ref={box} className={styles.reasons} aria-label="Recorded decisions">
          {shown.map((e) => (
            <Decision
              key={e.id}
              e={e}
              focused={focus === e.id}
              tags={tags}
              ready={tagList.isSuccess}
            />
          ))}
        </ul>
      </section>
    </div>
  );
}

function Briers({
  j,
}: {
  j: { user: JournalDiagram; paired_user: JournalDiagram; model: JournalDiagram };
}) {
  const brier = (x: number | null) => (x === null ? NOT_YET : format(x, 'stat'));
  const rows = [
    ['You, all', j.user],
    ['You, with DT11', j.paired_user],
    ['DT11', j.model],
  ] as const;
  return (
    <div className={styles.scroll}>
      <table className={`${styles.table} ${own.wrap}`} aria-label="Brier scores">
        <thead>
          <tr>
            <th scope="col">
              <Term>Brier score</Term>
            </th>
            <th scope="col">n</th>
            <th scope="col">Forecast</th>
            <th scope="col">Constant</th>
          </tr>
        </thead>
        <tbody>
          {rows.map(([name, d]) => (
            <tr key={name}>
              <th scope="row">{name}</th>
              <td>{format(d.n, 'count')}</td>
              <td>{brier(d.brier)}</td>
              <td>{brier(d.brier_constant)}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

function Bins({ user, model }: { user: JournalDiagram; model: JournalDiagram }) {
  const k = user.bins.length;
  // A bin's edge in percent: whole with 10 bins, 12.50 with 8.
  const whole = (x: number) => {
    const v = (100 * x) / k;
    return format(v, Number.isInteger(v) ? 'count' : 'number');
  };
  const cell = (d: JournalDiagram, i: number) => {
    const b = d.bins[i];
    if (b === undefined) return '—';
    const n = format(b.count, 'count');
    return b.observed === null
      ? `${n}: not enough yet`
      : `${n}: ${pct(b.observed)} (${pct(b.low)} to ${pct(b.high)})`;
  };
  return (
    <div className={styles.scroll}>
      <table className={`${styles.table} ${own.wrap}`} aria-label="Reliability bins">
        <thead>
          <tr>
            <th scope="col">Bin</th>
            <th scope="col">You: n, hit</th>
            <th scope="col">DT11: n, hit</th>
          </tr>
        </thead>
        <tbody>
          {user.bins.map((_, i) => (
            <tr key={i}>
              <th scope="row">
                {whole(i)} to {whole(i + 1)}%
              </th>
              <td>{cell(user, i)}</td>
              <td>{cell(model, i)}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

function Rules({ j }: { j: { broke: JournalGroup; kept: JournalGroup; skipped: JournalGroup } }) {
  const rows = [
    ['Entered, broke a rule', j.broke],
    ['Entered, kept the rules', j.kept],
    ['Skipped', j.skipped],
  ] as const;
  return (
    <section className={styles.section} aria-label="Rules">
      <h3 className={styles.heading}>Your rules</h3>
      <div
        className={styles.scroll}
        tabIndex={0}
        role="group"
        aria-label="Decisions by the rules, scrolls sideways"
      >
        <table className={styles.table} aria-label="Decisions by the rules">
          <thead>
            <tr>
              <th scope="col">Decisions</th>
              <th scope="col">n</th>
              <th scope="col">Target</th>
              <th scope="col">Stop</th>
              <th scope="col">Neither</th>
              <th scope="col">Not filled</th>
              <th scope="col">Open</th>
              <th scope="col">Target first</th>
              <th scope="col">Mean R</th>
            </tr>
          </thead>
          <tbody>
            {rows.map(([name, g]) => (
              <tr key={name}>
                <th scope="row">{name}</th>
                <td>{format(g.decisions, 'count')}</td>
                <td>{format(g.target, 'count')}</td>
                <td>{format(g.stop, 'count')}</td>
                <td>{format(g.neither, 'count')}</td>
                <td>{format(g.not_filled, 'count')}</td>
                <td>{format(g.open, 'count')}</td>
                <td>{g.hit === null ? '—' : `${pct(g.hit)} (${pct(g.low)} to ${pct(g.high)})`}</td>
                <td>{format(g.mean_r, 'ratio')}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      <p className={styles.note}>
        A rule broken: entered against a BLOCK of the pre-trade check, or with more units than the
        size. Skipped decisions are scored as if taken: what the plan would have done.
      </p>
    </section>
  );
}

function Decision({
  e,
  focused,
  tags,
  ready,
}: {
  e: JournalEntry;
  focused: boolean;
  tags: readonly JournalTag[];
  ready: boolean;
}) {
  const d = e.decision;
  const o = e.outcome;
  const actions = useJournalActions();
  const [line, setLine] = useState<'note' | 'void' | 'tags' | null>(null);
  const [text, setText] = useState('');
  const act = line === 'void' ? actions.void : actions.note;
  const price = (x: number | null) => format(x, 'price', { decimals: d.decimals });
  const mineTags = tags.filter((t) => e.tags.includes(t.id));
  return (
    <li
      aria-label={`${symbolName(d.symbol)} ${d.side}`}
      aria-current={focused || undefined}
      data-focused={focused || undefined}
    >
      <p className={styles.summary}>
        <EventTime time={d.time} /> {symbolName(d.symbol)} {d.interval} {d.side}{' '}
        <Badge>{d.entered ? 'Entered' : 'Skipped'}</Badge> at your {pct(d.confidence / 100)}
        {d.odds?.p != null ? `, DT11 ${pct(d.odds.p)}` : ''}.{' '}
        {o === null ? (
          <Badge tone="warning">Open</Badge>
        ) : (
          <>
            <Badge tone={o.code === 'target' ? 'up' : o.code === 'stop' ? 'down' : 'neutral'}>
              {OUTCOMES[o.code]}
            </Badge>
            {o.r !== null && ` ${format(o.r, 'ratio')} R`}
            {o.both && ' (the bar touched both: the stop)'}
          </>
        )}
        {e.void !== null && (
          <>
            {' '}
            <Badge tone="warning">Void</Badge>: {amountsIn(e.void.text)}
          </>
        )}
      </p>
      <p className={styles.note}>
        Entry {price(d.entry)} {d.immediate ? '(now)' : '(resting)'}, stop {price(d.stop)}, target{' '}
        {price(d.target)}, {format(d.h, 'count')} bars; {format(d.units, 'quantity')} units of{' '}
        {format(d.size.units, 'quantity')} sized, evidence {LEVELS[d.size.level]}; check{' '}
        {d.check.passed ? 'PASS' : 'BLOCK'}
        {d.broke.length > 0 && ` (${d.broke.map((b) => BROKE[b]).join(', ')})`}.
        {d.odds === null && ` DT11: none (${d.odds_missing ?? ''}).`}
        {d.odds !== null && d.odds.p === null && ` DT11: none (${d.odds.why ?? ''}).`}
        {d.note !== '' && ` Note: ${amountsIn(d.note)}`}
        {e.notes.map((n) => ` Later: ${amountsIn(n.text)}`).join('')}
      </p>
      {mineTags.length > 0 && (
        <p className={styles.note}>
          Tags:{' '}
          <span className={own.tags}>
            {mineTags.map((t) => (
              <Badge key={t.id}>{t.name}</Badge>
            ))}
          </span>
        </p>
      )}
      {line === 'tags' ? (
        <EditTags
          e={e}
          tags={tags}
          ready={ready}
          close={() => {
            setLine(null);
          }}
        />
      ) : line === null ? (
        <div className={styles.check}>
          <Button
            size="sm"
            variant="ghost"
            onClick={() => {
              setLine('note');
            }}
          >
            Add a note
          </Button>
          <Button
            size="sm"
            variant="ghost"
            onClick={() => {
              setLine('tags');
            }}
          >
            Edit tags
          </Button>
          {e.void === null && (
            <Button
              size="sm"
              variant="ghost"
              onClick={() => {
                setLine('void');
              }}
            >
              Void it
            </Button>
          )}
        </div>
      ) : (
        <form
          className={styles.check}
          onSubmit={(event) => {
            event.preventDefault();
            act.mutate(
              { id: e.id, text: text.trim() },
              {
                onSuccess: () => {
                  setLine(null);
                  setText('');
                },
              },
            );
          }}
        >
          <label className={styles.field}>
            {line === 'void' ? 'Why it is void (it leaves the scores)' : 'Note'}
            <input
              type="text"
              maxLength={500}
              required
              value={text}
              onChange={(event) => {
                setText(event.target.value);
              }}
            />
          </label>
          <Button size="sm" type="submit" disabled={text.trim() === '' || act.isPending}>
            {line === 'void' ? 'Void it' : 'Add it'}
          </Button>
          <Button
            size="sm"
            variant="ghost"
            onClick={() => {
              setLine(null);
              setText('');
            }}
          >
            Cancel
          </Button>
          {act.isError && <span role="alert">Not saved: {errorText(act.error)}</span>}
        </form>
      )}
    </li>
  );
}

/** A decision's tags, changed and saved at once (LP3): a label, its numbers stay as recorded. */
function EditTags({
  e,
  tags,
  ready,
  close,
}: {
  e: JournalEntry;
  tags: readonly JournalTag[];
  ready: boolean;
  close: () => void;
}) {
  const { setFor } = useTagActions();
  const [checked, setPicked] = useState<number[]>(e.tags);
  const picked = checked.filter((id) => tags.some((t) => t.id === id)); // a deleted one: out
  return (
    <form
      onSubmit={(event) => {
        event.preventDefault();
        setFor.mutate({ id: e.id, tags: picked }, { onSuccess: close });
      }}
    >
      <TagPicker
        tags={tags}
        ready={ready}
        value={picked}
        onChange={setPicked}
        label="Tags of this decision"
      />
      <div className={styles.check}>
        <Button size="sm" type="submit" disabled={setFor.isPending}>
          Save tags
        </Button>
        <Button size="sm" variant="ghost" onClick={close}>
          Cancel
        </Button>
        {setFor.isError && <span role="alert">Not saved: {errorText(setFor.error)}</span>}
      </div>
    </form>
  );
}
