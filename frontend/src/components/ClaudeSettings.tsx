import { useAssistantInfo, useClaudeMonth, type ClaudeMonth } from '../api/assistant.ts';
import { useConversations } from '../api/chat.ts';
import {
  CLAUDE_RANGES,
  CLAUDE_TASKS,
  type ClaudeSettings as Claude,
} from '../store/agentSettings.ts';
import { useSettingsStore } from '../store/settingsStore.ts';
import { ClaudeOptions } from './ClaudeOptions.tsx';
import { format } from './formatNumber.ts';
import panel from './IndicatorSettingsPanel.module.css';
import { NumberField } from './NumberField.tsx';
import styles from './SettingsDialog.module.css';

const BUDGET = 20;
const dollars = (v: number) => format(v, 'money', { currency: '$' });

function Spent({
  title,
  rows,
  name,
}: {
  title: string;
  rows: ClaudeMonth['by_task'];
  name: (key: string) => string;
}) {
  return (
    <table className={styles.numbers} aria-label={title}>
      <thead>
        <tr>
          <th scope="col">{title}</th>
          <th scope="col">Calls</th>
          <th scope="col">Cost</th>
        </tr>
      </thead>
      <tbody>
        {rows.map((r) => (
          <tr key={r.key}>
            <th scope="row">{name(r.key)}</th>
            <td>{format(r.calls, 'count')}</td>
            <td>
              {r.at_least ? 'at least ' : ''}
              {dollars(r.cost_usd)}
            </td>
          </tr>
        ))}
      </tbody>
    </table>
  );
}

/**
 * Settings › Claude (DEF7, ADR 0134): each task's model and effort (a picker starts at them and
 * can change them for one answer), the answer's length, and a monthly budget above which no call
 * goes. The month's spend is estimated from list prices; the key never leaves the backend.
 * DEF12: the chat's limits, from the next answer.
 */
export function ClaudeSettings() {
  const c = useSettingsStore((s) => s.claude);
  const setAll = useSettingsStore((s) => s.set);
  const info = useAssistantInfo().data;
  const month = useClaudeMonth(c.budget_usd).data;
  const kept = useConversations().data?.length ?? 0;
  const set = (patch: Partial<Claude>) => {
    setAll({ claude: { ...c, ...patch } });
  };
  const models = info?.models ?? [];
  const label = (id: string) => models.find((m) => m.id === id)?.label ?? id;
  const tasks = Object.fromEntries(CLAUDE_TASKS);

  return (
    <>
      <fieldset className={styles.group}>
        <legend className={panel.label}>Each task</legend>
        {info?.enabled === false && (
          <p className={styles.hint}>
            No key in <code>.env</code>: Claude is off. These apply once it is on.
          </p>
        )}
        {CLAUDE_TASKS.map(([task, name]) => (
          <div key={task} className={styles.fields} role="group" aria-label={name}>
            <span className={panel.label}>{name}</span>
            <ClaudeOptions
              models={models}
              model={c[task].model}
              effort={c[task].effort}
              onModel={(model) => {
                set({ [task]: { ...c[task], model } });
              }}
              onEffort={(effort) => {
                set({ [task]: { ...c[task], effort } });
              }}
            />
          </div>
        ))}
        <NumberField
          label="Longest answer, tokens"
          text="Longest answer"
          unit="tokens"
          value={c.max_tokens}
          min={CLAUDE_RANGES.max_tokens[0]}
          max={CLAUDE_RANGES.max_tokens[1]}
          step={1000}
          onCommit={(v) => {
            set({ max_tokens: Math.round(v) });
          }}
        />
        <p className={styles.hint}>
          A picker by a Claude button starts at its task&apos;s model and effort. A longer answer
          can cost more; an answer cut at this length is billed and says so.
        </p>
      </fieldset>
      <fieldset className={styles.group}>
        <legend className={panel.label}>Chat</legend>
        {(
          [
            ['chat_tool_calls', 'Tool calls an answer', 'Tool calls', 'an answer'],
            ['chat_proposals', 'Proposals an answer', 'Proposals', 'an answer'],
            ['chat_research_a_day', 'Research runs a day', 'Research runs', 'a day'],
            ['chat_kept', 'Conversations kept', 'Conversations kept', undefined],
          ] as const
        ).map(([key, label, text, unit]) => (
          <NumberField
            key={key}
            label={label}
            text={text}
            unit={unit}
            value={c[key]}
            min={CLAUDE_RANGES[key][0]}
            max={CLAUDE_RANGES[key][1]}
            step={1}
            onCommit={(v) => {
              set({ [key]: Math.round(v) });
            }}
          />
        ))}
        {kept >= c.chat_kept && (
          <p className={styles.hint} role="status">
            {format(kept, 'count')} conversations are kept now: the next new one deletes the oldest{' '}
            {format(kept + 1 - c.chat_kept, 'count')}.
          </p>
        )}
        <p className={styles.hint}>
          From the next answer. Past the tool calls Claude answers from what it read; the research
          runs are the ones the chat starts on a UTC day; a new conversation past the number kept
          deletes the oldest.
        </p>
      </fieldset>
      <fieldset className={styles.group}>
        <legend className={panel.label}>Monthly budget</legend>
        <label className={panel.check}>
          <input
            type="checkbox"
            checked={c.budget_usd !== null}
            onChange={(event) => {
              set({ budget_usd: event.target.checked ? BUDGET : null });
            }}
          />
          Stop Claude above a monthly budget
        </label>
        {c.budget_usd !== null && (
          <NumberField
            label="Budget a month"
            unit="$"
            value={c.budget_usd}
            min={CLAUDE_RANGES.budget_usd[0]}
            max={CLAUDE_RANGES.budget_usd[1]}
            step={1}
            onCommit={(budget_usd) => {
              set({ budget_usd });
            }}
          />
        )}
        {month !== undefined && (
          <>
            <p className={styles.hint} role="status">
              {month.month} ({month.time_zone}): {month.at_least ? 'at least ' : ''}
              {dollars(month.cost_usd)}
              {month.budget_usd === null ? '' : ` of ${dollars(month.budget_usd)}`} ·{' '}
              {format(month.calls, 'count')} calls
              {month.blocked ? ' · the budget is spent: no call to Claude until next month' : ''}
            </p>
            {month.calls > 0 && (
              <>
                <Spent title="Task" rows={month.by_task} name={(k) => tasks[k] ?? k} />
                <Spent title="Model" rows={month.by_model} name={label} />
              </>
            )}
          </>
        )}
        <p className={styles.hint}>
          Estimated from list prices as each answer comes back; the month is the calendar month of
          Settings › Dates &amp; time&apos;s zone.
        </p>
      </fieldset>
    </>
  );
}
