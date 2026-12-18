import { Bot } from 'lucide-react';
import { useEffect, useRef, useState } from 'react';

import { useAgents } from '../api/agents.ts';
import { errorText } from '../api/client.ts';
import research from '../research/Research.module.css';
import { AgentDetail } from './AgentDetail.tsx';
import styles from './Agents.module.css';
import { NewAgentPanel } from './NewAgentPanel.tsx';
import { Button } from '../components/Button.tsx';
import { EmptyState } from '../components/EmptyState.tsx';

/** The Paper agents tab (AG1b; mock 3A): the agents on the left, the chosen one on the right. */
export function PaperAgents() {
  const agents = useAgents();
  // The live accounts (AG2) are agents too: their tab is Accounts.
  const list = (agents.data ?? []).filter((a) => a.definition.account == null);
  const [picked, setPicked] = useState<string | null>(null);
  const [creating, setCreating] = useState(false);
  const opener = useRef<HTMLButtonElement>(null);
  const agent = list.find((a) => a.id === picked) ?? list[0] ?? null;
  const close = () => {
    setCreating(false);
    opener.current?.focus();
  };
  const open = () => {
    setCreating(true);
  };
  // None yet (UT1): no list, its action in the empty page, as on Accounts.
  const none = agents.isSuccess && list.length === 0;
  // The first agent created: the empty page's button is gone, so the focus goes to the list's.
  const refocus = useRef(false);
  useEffect(() => {
    if (refocus.current && !none) {
      refocus.current = false;
      opener.current?.focus();
    }
  }, [none]);
  return (
    <div className={styles.agents}>
      {!none && (
        <nav className={styles.agentList} aria-label="Agent list">
          <Button ref={opener} aria-expanded={creating} onClick={open}>
            New paper agent
          </Button>
          {agents.isError && (
            <p className={research.error} role="alert">
              {errorText(agents.error)}
            </p>
          )}
          <ul className={styles.tickets}>
            {list.map((a) => (
              <li key={a.id}>
                <button
                  type="button"
                  className={styles.item}
                  aria-current={a.id === agent?.id ? 'true' : undefined}
                  onClick={() => {
                    setPicked(a.id);
                  }}
                >
                  <strong>{a.name}</strong>
                  <span className={styles.muted}>
                    {a.definition.mode} · {a.hash != null ? 'started' : 'not started'}
                  </span>
                </button>
              </li>
            ))}
          </ul>
        </nav>
      )}
      <div className={research.page}>
        {none && (
          <EmptyState
            icon={<Bot size={24} />}
            action={{ label: 'New paper agent', onClick: open, expanded: creating }}
            actionRef={opener}
          >
            No paper agent yet. Create one from a saved model: it trades on paper only.
          </EmptyState>
        )}
        {agent !== null && (
          <AgentDetail
            key={agent.id}
            agent={agent}
            onDeleted={() => {
              setPicked(null);
            }}
          />
        )}
      </div>
      {creating && (
        <NewAgentPanel
          onClose={close}
          onCreated={(created) => {
            void agents.refetch();
            setPicked(created.id);
            refocus.current = none;
            close();
          }}
        />
      )}
    </div>
  );
}
