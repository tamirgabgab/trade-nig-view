import type { DemoDay, DemoStep } from '../api/demo.ts';
import type { Mark } from '../api/marks.ts';
import { format, plural } from '../components/formatNumber.ts';
import type { Shown } from '../store/demoStore.ts';

export type Marks = ReadonlyMap<string, Mark>;

/** A mark with a result; a note alone leaves its step to check. */
export const isMarked = (marks: Marks, step: DemoStep): boolean =>
  marks.get(step.id)?.result != null;

export const SHOWN_NAMES: Record<Shown, string> = {
  manual: 'Only you can check',
  interface: 'Screens',
  video: 'In a video',
  demo_day: 'Demo day',
  all: 'All steps',
};

export const stepsOf = (steps: readonly DemoStep[], shown: Shown): DemoStep[] =>
  shown === 'all' ? [...steps] : steps.filter((s) => s.kind === shown);

export interface Group {
  name: string;
  steps: DemoStep[];
}

/** The steps by phase, in the document's order; the ones with a last day first, on their own. */
export function groupsOf(steps: readonly DemoStep[]): Group[] {
  const groups = new Map<string, DemoStep[]>();
  const dated = steps.filter((s) => s.due !== null);
  if (dated.length > 0) groups.set('With a last day', dated);
  for (const step of steps) {
    if (step.due !== null) continue;
    const name = step.phase === '' ? 'Other' : `Phase ${step.phase}`;
    const group = groups.get(name);
    if (group === undefined) groups.set(name, [step]);
    else group.push(step);
  }
  return [...groups].map(([name, of]) => ({ name, steps: of }));
}

export const VERDICTS = ['PASS', 'FAIL', 'SKIP'] as const;

/** `60 PASS, 1 FAIL, 4 SKIP`. */
export const daySummary = (day: DemoDay): string =>
  VERDICTS.map(
    (v) => `${format(day.lines.filter((x) => x.verdict === v).length, 'count')} ${v}`,
  ).join(', ');

/**
 * The report to paste into a Claude session: each marked step by its number, the result and, with
 * `notes`, the note as it was written; then the demo day's checks. No step's text: Claude has the
 * document. `when` writes a time.
 */
export function reportText(
  steps: readonly DemoStep[],
  marks: Marks,
  day: DemoDay | undefined,
  notes: boolean,
  when: (seconds: number) => string,
): string {
  const with_ = (result: Mark['result']) =>
    steps.flatMap((s) => {
      const mark = marks.get(s.id);
      return mark !== undefined && (mark.result ?? null) === result ? [mark] : [];
    });
  const line = (m: Mark) =>
    notes && m.note !== '' ? `- ${m.id}: ${m.note.replace(/\s*\n\s*/g, ' / ')}` : `- ${m.id}`;
  const [failed, passed, noted] = [with_('failed'), with_('passed'), with_(null)];
  const parts = [
    `ChartLab demo report, ${when(Date.now() / 1000)}: ${format(passed.length, 'count')} passed, ${format(failed.length, 'count')} failed, of ${plural(steps.length, 'open step')}.`,
  ];
  const section = (title: string, of: Mark[]) => {
    if (of.length > 0) parts.push(`${title}:\n${of.map(line).join('\n')}`);
  };
  section('Failed', failed);
  section('Passed', passed);
  if (notes) section('A note, no result yet', noted);
  if (day !== undefined && day.at !== null) {
    parts.push(
      [
        `Demo day, ${when(day.at)}: ${daySummary(day)}${day.total === null || day.lines.length === day.total ? '' : `, only ${format(day.lines.length, 'count')} of ${format(day.total, 'count')} checks ran`}.`,
        ...day.lines
          .filter((x) => x.verdict !== 'PASS')
          .map((x) => `- ${x.verdict} ${x.step}: ${x.text}`),
        `Passed: ${
          day.lines
            .filter((x) => x.verdict === 'PASS')
            .map((x) => x.step)
            .join(', ') || 'none'
        }`,
      ].join('\n'),
    );
  }
  return parts.join('\n\n');
}
