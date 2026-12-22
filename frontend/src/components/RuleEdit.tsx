import { useState } from 'react';
import { createPortal } from 'react-dom';

import { type Interval } from '../api/bars.ts';
import { errorText } from '../api/client.ts';
import { writtenOut } from '../api/expressions.ts';
import { useIndicatorStore } from '../store/indicatorStore.ts';
import { carryLook } from '../store/laneLooks.ts';
import type { LaneTarget } from '../store/laneStore.ts';
import { useUiStore } from '../store/uiStore.ts';
import { Button } from './Button.tsx';
import { ExpressionEditor } from './ExpressionEditor.tsx';
import { clockOf, type Rules } from './ruleTarget.ts';

/**
 * Changing the rule that the Schematic tab shows (LK13): the chart's expression in the full
 * editor, a watcher as a copy of it (its log and its follow-ups are of the rule it has).
 */
export function RuleEdit({
  target,
  rules,
  interval,
}: {
  target: LaneTarget;
  rules: Rules;
  /** The chart's bars. */
  interval: Interval;
}) {
  const [editing, setEditing] = useState(false);
  const openWatcher = useUiStore((s) => s.openWatcher);
  const setParams = useIndicatorStore((s) => s.setParams);
  if (target.kind === 'watcher') {
    const watcher = rules.watchers.find((a) => a.id === target.alertId);
    return watcher === undefined ? null : (
      <Button
        onClick={() => {
          openWatcher(watcher);
        }}
      >
        Edit a copy
      </Button>
    );
  }
  const own = rules.expressions.find((i) => i.uid === target.uid);
  if (own === undefined) return null;
  const text = String(own.params['expression'] ?? '');
  const apply = async (typed: string) => {
    setEditing(false);
    if (typed.trim() === '') return;
    try {
      const full = await writtenOut(typed, interval, true);
      carryLook(text, full);
      setParams(own.uid, { ...own.params, expression: full });
    } catch (e) {
      useUiStore.getState().showError(`The expression is as it was: ${errorText(e)}`);
    }
  };
  return (
    <>
      <Button
        onClick={() => {
          setEditing(true);
        }}
      >
        Edit rule
      </Button>
      {editing &&
        createPortal(
          <ExpressionEditor
            text={text}
            interval={interval}
            reads={{ interval: own.interval ?? interval, ...clockOf(own.params) }}
            want="any"
            onApply={(typed) => void apply(typed)}
            onClose={() => {
              setEditing(false);
            }}
          />,
          document.body,
        )}
    </>
  );
}
