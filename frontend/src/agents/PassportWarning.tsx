import research from '../research/Research.module.css';

/** Models whose robustness was not checked or failed a test (BT3): told, and ticked before a start.
 *  Other warnings (another model) are ticked again. */
export function PassportWarning({
  warnings,
  seen,
  onSeen,
}: {
  warnings: readonly string[];
  /** The warnings ticked, as `unseen` reads them. */
  seen: string;
  onSeen: (seen: string) => void;
}) {
  if (warnings.length === 0) return null;
  const all = warnings.join();
  return (
    <div className={research.note} role="note" aria-label="Robustness warning">
      {warnings.map((w) => (
        <p key={w}>{w}</p>
      ))}
      <label>
        <input
          type="checkbox"
          checked={seen === all}
          onChange={(e) => {
            onSeen(e.target.checked ? all : '');
          }}
        />{' '}
        I have seen this
      </label>
    </div>
  );
}
