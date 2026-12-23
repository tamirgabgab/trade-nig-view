import { GlossaryTerm } from './GlossaryTerm.tsx';
import { TERMS } from './learnLinks.ts';

/** A label, marked as a glossary term when it is one of `TERMS` (FL1, ADR 0245). `note` says what
 *  it means where it stands: a line above the definition, or the tooltip of a label without one. */
export function Term({ children, note }: { children: string; note?: string | undefined }) {
  const term = TERMS[children];
  if (term !== undefined) {
    return (
      <GlossaryTerm term={term} note={note}>
        {children}
      </GlossaryTerm>
    );
  }
  return note === undefined ? children : <span title={note}>{children}</span>;
}
