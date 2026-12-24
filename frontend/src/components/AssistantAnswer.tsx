import { useQueryClient } from '@tanstack/react-query';
import { useState } from 'react';

import {
  savePython,
  type DraftPython,
  type DraftRun,
  type TranslateResult,
} from '../api/assistant.ts';
import { errorText } from '../api/client.ts';
import type { PythonStrategy, Strategy } from '../api/strategies.ts';
import f from './ForecastPanel.module.css';
import styles from './StrategyPanel.module.css';
import { usageText } from './claudeUsage.ts';
import { StrategyRules } from './StrategyRules.tsx';
import { datesIn } from './calendar.ts';
import { Button } from './Button.tsx';
import { symbolName } from './symbolName.ts';

function runText(run: DraftRun): string {
  const symbol = run.symbol == null ? "the chart's symbol" : symbolName(run.symbol);
  const bars = run.interval ?? "the profile's default";
  return `${symbol}, ${bars} bars, from ${datesIn(run.start ?? 'the first bar')} to ${datesIn(run.end ?? 'the last bar')}`;
}

/** Claude's answer: what it understood, its assumptions and questions, the rules (to take into the
 * tab) or a Python file (to read, then save), the run it suggests, and what the answer cost. */
export function AssistantAnswer({
  result,
  modelLabel,
  onUse,
}: {
  result: TranslateResult;
  modelLabel: string;
  onUse: (strategy: Strategy, name: string, run: DraftRun) => void;
}) {
  const { translation: t, usage: u } = result;
  const { strategy, python } = t; // consts keep their narrowing inside the handlers
  const client = useQueryClient();
  const [module, setModule] = useState(python?.module ?? '');
  const [read, setRead] = useState(false);
  const [message, setMessage] = useState<string | null>(null);

  /** Save the file, then put it in the tab with Claude's profile and run (as for rules). */
  const save = (python: DraftPython) => {
    savePython(module, python.code).then(
      () => {
        void client.invalidateQueries({ queryKey: ['strategies'] });
        const strategy: PythonStrategy = {
          kind: 'python',
          profile: python.profile,
          module,
          description: '',
          params: {},
        };
        onUse(strategy, module, t.run);
        setMessage(`Saved strategies/${module}.py.`);
      },
      (e: unknown) => {
        setMessage(errorText(e));
      },
    );
  };

  return (
    <section className={styles.answer} aria-label="Claude's answer">
      <p dir="auto">{datesIn(t.understood)}</p>
      {(
        [
          ['Assumptions', t.assumptions],
          ['Open questions', t.questions],
        ] as const
      ).map(
        ([title, points]) =>
          points.length > 0 && (
            <div key={title}>
              <h4 className={styles.subheading}>{title}</h4>
              <ul className={styles.points} dir="auto">
                {points.map((point, i) => (
                  <li key={i}>{datesIn(point)}</li>
                ))}
              </ul>
            </div>
          ),
      )}
      {strategy !== null && (
        <>
          <StrategyRules strategy={strategy} />
          <p className={f.note}>Run on {runText(t.run)}.</p>
          <Button
            size="sm"
            onClick={() => {
              onUse(strategy, t.name, t.run);
            }}
          >
            Use this strategy
          </Button>
        </>
      )}
      {python !== null && (
        <>
          <p className={f.note}>
            Rules cannot express this, so Claude wrote a Python file. Read it: it runs inside the
            app with your rights, without a sandbox.
          </p>
          <p className={f.note}>
            For the {python.profile} profile, run on {runText(t.run)}.
          </p>
          <pre className={styles.code} aria-label="Proposed Python file">
            {python.code}
          </pre>
          <div className={styles.actions}>
            <label className={`${f.field} ${f.textField}`}>
              File name
              <input
                value={module}
                onChange={(event) => {
                  setModule(event.target.value);
                }}
              />
            </label>
            <label className={f.check}>
              <input
                type="checkbox"
                checked={read}
                onChange={(event) => {
                  setRead(event.target.checked);
                }}
              />
              I have read this code
            </label>
            <Button
              size="sm"
              disabled={!read || module === ''}
              onClick={() => {
                save(python);
              }}
            >
              Save to strategies/
            </Button>
          </div>
        </>
      )}
      {message !== null && (
        <p className={f.note} role="status">
          {message}
        </p>
      )}
      <p className={f.note}>{usageText(u, modelLabel)}</p>
    </section>
  );
}
