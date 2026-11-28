import { useQueryClient } from '@tanstack/react-query';
import { useState } from 'react';

import { errorText } from '../api/client.ts';
import {
  deleteResearch,
  fetchResearch,
  saveResearch,
  useResearchList,
  type SavedResearch as Saved,
} from '../api/research.ts';
import f from './ForecastPanel.module.css';
import { ResearchView } from './ResearchView.tsx';
import styles from './StrategyPanel.module.css';
import { StrategyRules } from './StrategyRules.tsx';

/** Saved researches (C2): reopened as they were run, without running again. */
export function SavedResearch() {
  const list = useResearchList().data ?? [];
  const client = useQueryClient();
  const [open, setOpen] = useState<{ name: string; revision: number; research: Saved } | null>(
    null,
  );
  const [message, setMessage] = useState<string | null>(null);
  if (list.length === 0 && open === null && message === null) return null;

  const choose = (name: string) => {
    setMessage(null);
    if (name === '') {
      setOpen(null);
      return;
    }
    fetchResearch(name).then(
      ({ revision, research }) => {
        setOpen({ name, revision, research });
      },
      (e: unknown) => {
        setMessage(errorText(e));
      },
    );
  };

  const remove = () => {
    if (open === null) return;
    deleteResearch(open.name, open.revision).then(
      () => {
        setMessage(`Deleted “${open.name}”.`);
        setOpen(null);
        void client.invalidateQueries({ queryKey: ['research'] });
      },
      (e: unknown) => {
        setMessage(errorText(e));
      },
    );
  };

  /** Keep Claude's reading with the research it explained. */
  const explained = (text: string) => {
    if (open === null) return;
    const research = { ...open.research, explanation: text };
    saveResearch(open.name, open.revision, research).then(
      (revision) => {
        setOpen({ ...open, revision, research });
      },
      (e: unknown) => {
        setMessage(errorText(e));
      },
    );
  };

  const strategy = open?.research.request.strategy;
  return (
    <div className={f.section}>
      <h3 className={f.heading}>Saved research</h3>
      <div className={styles.actions}>
        <select
          className={f.select}
          aria-label="Saved research"
          value={open?.name ?? ''}
          onChange={(event) => {
            choose(event.target.value);
          }}
        >
          <option value="">Open…</option>
          {list.map((r) => (
            <option key={r.name} value={r.name}>
              {r.name} ({r.symbol}, {r.profile})
            </option>
          ))}
        </select>
        {open !== null && (
          <button type="button" className={f.button} onClick={remove}>
            Delete research
          </button>
        )}
      </div>
      {message !== null && (
        <p className={f.note} role="status">
          {message}
        </p>
      )}
      {open !== null && strategy !== undefined && (
        <>
          {strategy.kind === 'rules' ? (
            <StrategyRules strategy={strategy} />
          ) : (
            <p className={f.note}>Python file {strategy.module}.py</p>
          )}
          <ResearchView
            key={open.name}
            result={open.research.result}
            strategy={strategy}
            explanation={open.research.explanation ?? null}
            onExplained={explained}
          />
        </>
      )}
    </div>
  );
}
