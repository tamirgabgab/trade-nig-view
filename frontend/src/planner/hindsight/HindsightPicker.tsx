import { useQuery } from '@tanstack/react-query';
import { useState } from 'react';

import { hindsightLists } from '../../api/hindsight.ts';
import { Button } from '../../components/Button.tsx';
import { formatDay } from '../../components/calendar.ts';
import { format } from '../../components/formatNumber.ts';
import panel from '../../components/IndicatorSettingsPanel.module.css';
import { MOST_STOCKS } from '../../store/hindsightStore.ts';
import styles from '../Planner.module.css';
import { PlannerSelect } from '../PlannerSelect.tsx';
import own from './Hindsight.module.css';

/** Stocks picked by name out of an index, or whole ETFs (MX7). A tick is the plan's own list. */
export function HindsightPicker({
  picked,
  onAdd,
  onRemove,
}: {
  picked: readonly string[];
  onAdd: (symbols: readonly string[]) => void;
  onRemove: (symbol: string) => void;
}) {
  const [open, setOpen] = useState(false);
  return (
    <>
      <div className={own.buttons}>
        <Button
          size="sm"
          aria-expanded={open}
          onClick={() => {
            setOpen(!open);
          }}
        >
          {open ? 'Close the lists' : 'Pick from an index or ETFs'}
        </Button>
      </div>
      {open && <Lists picked={picked} onAdd={onAdd} onRemove={onRemove} />}
    </>
  );
}

function Lists({ picked, onAdd, onRemove }: Parameters<typeof HindsightPicker>[0]) {
  const { data, error } = useQuery({
    queryKey: ['planner', 'hindsight', 'lists'],
    queryFn: ({ signal }) => hindsightLists(signal),
    staleTime: Infinity,
  });
  const [name, setName] = useState('');
  const [kind, setKind] = useState('');
  const [query, setQuery] = useState('');
  if (data === undefined) {
    return <p className={styles.note}>{error === null ? 'Reading the lists…' : error.message}</p>;
  }
  const list = data.find((l) => l.name === name) ?? data[0];
  if (list === undefined) return <p className={styles.note}>There is no list to pick from.</p>;
  const kinds = [...new Set(list.members.map((m) => m.kind))].sort();
  // Another list may not have the kind picked.
  const of = kinds.includes(kind) ? kind : '';
  const wanted = query.trim().toLowerCase();
  const shown = list.members.filter(
    (m) =>
      (of === '' || m.kind === of) &&
      (m.symbol.toLowerCase().startsWith(wanted) || m.name.toLowerCase().includes(wanted)),
  );
  const missing = shown.filter((m) => !picked.includes(m.symbol)).map((m) => m.symbol);
  return (
    <fieldset className={own.every}>
      <legend>Pick from a list</legend>
      <div className={own.filters}>
        <PlannerSelect
          label="From"
          value={list.name}
          options={data.map((l) => [l.name, l.name] as const)}
          onChange={setName}
        />
        <PlannerSelect
          label="Kind"
          value={of}
          options={[['', 'Every kind'], ...kinds.map((k) => [k, k] as const)]}
          onChange={setKind}
        />
        <label>
          Find
          <input
            type="search"
            className={panel.control}
            aria-label="Find a name or a ticker"
            placeholder="A name or a ticker"
            value={query}
            onChange={(event) => {
              setQuery(event.target.value);
            }}
            onKeyDown={(event) => {
              // The box is inside the plan's form: Enter would run it. Ctrl+Enter does, as always.
              if (event.key === 'Enter' && !event.ctrlKey && !event.metaKey) event.preventDefault();
            }}
          />
        </label>
      </div>
      <ul className={own.picks} aria-label={`The members of ${list.name}`} tabIndex={0}>
        {shown.map((m) => (
          <li key={m.symbol}>
            <label className={panel.check}>
              <input
                type="checkbox"
                checked={picked.includes(m.symbol)}
                disabled={picked.length >= MOST_STOCKS && !picked.includes(m.symbol)}
                onChange={(event) => {
                  if (event.target.checked) onAdd([m.symbol]);
                  else onRemove(m.symbol);
                }}
              />
              <b>{m.symbol}</b> {m.name === m.symbol ? '' : m.name}
            </label>
          </li>
        ))}
      </ul>
      {shown.length === 0 && <p className={styles.note}>Nothing here has that name.</p>}
      <p className={styles.note}>
        {format(shown.length, 'count')} of {format(list.members.length, 'count')}.{' '}
        {list.as_of !== null &&
          `The index as of ${formatDay(list.as_of)}: those that left it since are not here, so picking from it is already knowing who did well. `}
        <Button
          size="sm"
          disabled={missing.length === 0 || missing.length > MOST_STOCKS - picked.length}
          onClick={() => {
            onAdd(missing);
          }}
        >
          Add all shown
        </Button>
      </p>
    </fieldset>
  );
}
