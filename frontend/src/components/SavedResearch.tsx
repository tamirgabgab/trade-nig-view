import { useQueryClient } from '@tanstack/react-query';
import { useRef, useState } from 'react';

import { errorText } from '../api/client.ts';
import {
  deleteResearch,
  fetchResearch,
  saveResearch,
  useResearchList,
  type SavedResearch as Saved,
} from '../api/research.ts';
import { ConfirmDialog } from './ConfirmDialog.tsx';
import f from './ForecastPanel.module.css';
import { ResearchView } from './ResearchView.tsx';
import styles from './StrategyPanel.module.css';
import { StrategyRules } from './StrategyRules.tsx';
import { Button } from './Button.tsx';
import { symbolName } from './symbolName.ts';

/** Saved researches (C2): reopened as they were run, without running again. */
export function SavedResearch() {
  const list = useResearchList().data ?? [];
  const client = useQueryClient();
  const [open, setOpen] = useState<{ name: string; revision: number; research: Saved } | null>(
    null,
  );
  const [deleting, setDeleting] = useState(false);
  const [message, setMessage] = useState<string | null>(null);
  /** The research chosen last: an earlier one that arrives after it is dropped. */
  const chosen = useRef('');
  if (list.length === 0 && open === null && message === null) return null;

  const fail = (e: unknown) => {
    setMessage(errorText(e));
  };

  const choose = (name: string) => {
    setMessage(null);
    chosen.current = name;
    if (name === '') {
      setOpen(null);
      return;
    }
    fetchResearch(name).then(({ revision, research }) => {
      if (chosen.current === name) setOpen({ name, revision, research });
    }, fail);
  };

  const remove = () => {
    setDeleting(false);
    if (open === null) return;
    deleteResearch(open.name, open.revision).then(() => {
      setMessage(`Deleted “${open.name}”.`);
      setOpen(null);
      void client.invalidateQueries({ queryKey: ['research'] });
    }, fail);
  };

  /** Keep Claude's reading with the research it explained. */
  const explained = (text: string) => {
    if (open === null) return;
    const research = { ...open.research, explanation: text };
    saveResearch(open.name, open.revision, research).then((revision) => {
      // Another research may have been opened since: it stays.
      setOpen((o) => (o?.name === open.name ? { ...o, revision, research } : o));
    }, fail);
  };

  return (
    <div className={f.section}>
      <h3 className={f.heading}>Saved research</h3>
      <div className={styles.actions}>
        <select
          aria-label="Saved research"
          value={open?.name ?? ''}
          onChange={(event) => {
            choose(event.target.value);
          }}
        >
          <option value="">Open…</option>
          {list.map((r) => (
            <option key={r.name} value={r.name}>
              {r.name} ({symbolName(r.symbol)}, {r.profile})
            </option>
          ))}
        </select>
        {open !== null && (
          <Button
            variant="danger"
            size="sm"
            onClick={() => {
              setDeleting(true);
            }}
          >
            Delete research
          </Button>
        )}
      </div>
      {message !== null && (
        <p className={f.note} role="status">
          {message}
        </p>
      )}
      {open !== null && (
        <>
          {open.research.request.strategy.kind === 'rules' ? (
            <StrategyRules strategy={open.research.request.strategy} />
          ) : (
            <p className={f.note}>Python file {open.research.request.strategy.module}.py</p>
          )}
          <ResearchView
            key={open.name}
            result={open.research.result}
            strategy={open.research.request.strategy}
            explanation={open.research.explanation ?? null}
            onExplained={explained}
          />
        </>
      )}
      {deleting && open !== null && (
        <ConfirmDialog
          title={`Delete the research “${open.name}”?`}
          message="The saved research is removed. Its strategy stays where it was."
          confirmLabel="Delete research"
          onConfirm={remove}
          onCancel={() => {
            setDeleting(false);
          }}
        />
      )}
    </div>
  );
}
