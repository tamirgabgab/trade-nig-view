import { Search } from 'lucide-react';
import { useState } from 'react';

import { useUiStore } from '../store/uiStore.ts';
import { filterCommands, type Command } from './commands.ts';
import { copyText } from './copyText.ts';
import { amountsIn } from './formatNumber.ts';
import styles from './IndicatorsDialog.module.css';
import { SearchDialog, type SearchGroup } from './SearchDialog.tsx';
import { useCalculation } from './useCalculation.ts';
import { usePaletteCommands } from './usePaletteCommands.ts';
import type { OverlayAttrs } from './usePresence.ts';

const CALCULATOR = 'calculator';

function grouped(commands: readonly Command[]): SearchGroup<Command>[] {
  const byGroup = new Map<string, Command[]>();
  for (const c of commands) byGroup.set(c.group, [...(byGroup.get(c.group) ?? []), c]);
  return [...byGroup].map(([label, items]) => ({ label, items }));
}

/** The palette's search (mounted only while open, so its store subscriptions are too). */
export function CommandPaletteSearch({
  attrs,
  onClose,
}: {
  attrs: OverlayAttrs;
  onClose: () => void;
}) {
  const commands = usePaletteCommands();
  // As the palette opened: a pick does not move the rows of the list that closes.
  const [recent] = useState(() => useUiStore.getState().recentCommands);
  // What is typed worked out (WV3): the first result, which Enter copies.
  const [typed, setTyped] = useState('');
  const answer = useCalculation(typed);
  const result: Command[] =
    answer === null || 'why' in answer
      ? []
      : [
          {
            id: CALCULATOR,
            group: 'Calculator',
            label: `= ${answer.shown}`,
            detail: answer.used,
            hint: 'Enter copies it',
            run: () => {
              void copyText(answer.copy);
            },
          },
        ];
  // Commands are rebuilt per render (cheap), so this is new per render too: fine at ~100 items.
  const search = (query: string) =>
    grouped([...result, ...filterCommands(commands, query, recent)]);
  return (
    <SearchDialog
      title="Command palette"
      icon={<Search size={16} />}
      inputLabel="Search commands"
      listLabel="Commands"
      placeholder="Symbol, action, setting, note or sum, e.g. NVDA, light, 15% of 2400"
      attrs={attrs}
      onQuery={setTyped}
      search={search}
      itemKey={(command) => command.id}
      renderItem={(command) => (
        <>
          <span className={styles.name}>
            {/* What was written (a note, a watcher's name) can say amounts; a sum's result is typed. */}
            {command.id === CALCULATOR ? command.label : amountsIn(command.label)}
            {command.detail !== undefined && command.detail !== '' && (
              <span className={styles.used}>{command.detail}</span>
            )}
          </span>
          <span className={styles.short}>{command.hint}</span>
        </>
      )}
      onPick={(command) => {
        onClose();
        // An indicator's own commands are of this chart only, a result of what was typed: not kept.
        if (command.group !== 'On the chart' && command.id !== CALCULATOR)
          useUiStore.getState().noteCommand(command.id);
        command.run();
      }}
      onClose={onClose}
      status={(query, count) =>
        answer !== null && 'why' in answer
          ? answer.why
          : count === 0
            ? `Nothing matches “${query.trim()}”. Try a ticker, an indicator, a word like “log” or a sum like “15% of 2400”.`
            : null
      }
    />
  );
}
