import type { Rules } from './ruleTarget.ts';

/** The rules of a select: the watchers with rows, then the chart's expressions (LK10, LK12). */
export function RuleOptions({ rules }: { rules: Rules }) {
  return (
    <>
      {rules.watchers.length > 0 && (
        <optgroup label="Watchers">
          {rules.watchers.map((a) => (
            <option key={a.id} value={`watcher:${a.id}`}>
              {a.title}
            </option>
          ))}
        </optgroup>
      )}
      {rules.expressions.length > 0 && (
        <optgroup label="Expressions on the chart">
          {rules.expressions.map((i) => (
            <option key={i.uid} value={`expression:${i.uid}`}>
              {String(i.params['expression'] ?? '')}
            </option>
          ))}
        </optgroup>
      )}
    </>
  );
}
