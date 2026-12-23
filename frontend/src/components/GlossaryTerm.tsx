import { useId, useRef, useState, type CSSProperties, type ReactNode } from 'react';
import { createPortal } from 'react-dom';

import { useLearnPage } from '../api/learn.ts';
import { PAGE_PREFIX, useUiStore } from '../store/uiStore.ts';
import { floatAt } from './floatAt.ts';
import styles from './GlossaryTerm.module.css';
import { GLOSSARY_SLUG, parseGlossary } from './learnLinks.ts';

const WIDTH = 320;

/**
 * A glossary term in a page, a table's header or a card: its definition on hover or focus, the
 * glossary on click. `note`, what the label's own tooltip said, stands above the definition.
 */
export function GlossaryTerm({
  term,
  note,
  children,
}: {
  term: string;
  note?: string | undefined;
  children: ReactNode;
}) {
  const id = useId();
  const openLearn = useUiStore((s) => s.openLearn);
  // Where the definition is drawn while the pointer is on the term, and while the focus is.
  const [hoverAt, setHoverAt] = useState<CSSProperties | null>(null);
  const [focusAt, setFocusAt] = useState<CSSProperties | null>(null);
  const at = hoverAt ?? focusAt;
  const clicked = useRef(false);
  // On the side with more room: at a large text size a long definition is over 300px tall.
  const place = (link: Element) =>
    floatAt(link.getBoundingClientRect(), WIDTH, window.innerHeight / 2);
  const hide = () => {
    setHoverAt(null);
    setFocusAt(null);
  };
  return (
    <>
      <a
        className={styles.term}
        href={`#${GLOSSARY_SLUG}-${term}`}
        aria-describedby={at === null ? undefined : id}
        onMouseEnter={(event) => {
          setHoverAt(place(event.currentTarget));
        }}
        onMouseLeave={() => {
          setHoverAt(null);
        }}
        onFocus={(event) => {
          // The drawer a click opened gives the focus back as it closes (from no other element):
          // the reader has just read the entry, so that one shows nothing.
          if (!clicked.current || event.relatedTarget !== null) {
            setFocusAt(place(event.currentTarget));
          }
          clicked.current = false;
        }}
        onBlur={() => {
          setFocusAt(null);
        }}
        onKeyDown={(event) => {
          if (event.key !== 'Escape' || at === null) return;
          event.stopPropagation(); // the definition alone, not the drawer the term is in
          hide();
        }}
        onClick={(event) => {
          event.preventDefault();
          hide();
          clicked.current = true;
          openLearn(`${PAGE_PREFIX}${GLOSSARY_SLUG}#${term}`);
        }}
      >
        {children}
      </a>
      {at !== null && <Definition id={id} term={term} note={note} at={at} />}
    </>
  );
}

/** Mounted while it is shown, so a table of terms asks for no glossary (FL1, ADR 0245); on the
 *  body, where no table's frame cuts it and no sticky header covers it. */
function Definition({
  id,
  term,
  note,
  at,
}: {
  id: string;
  term: string;
  note: string | undefined;
  at: CSSProperties;
}) {
  const glossary = useLearnPage(GLOSSARY_SLUG);
  const definition =
    glossary.data === undefined
      ? glossary.isError
        ? 'Definition unavailable.'
        : 'Loading…'
      : (parseGlossary(glossary.data).get(term) ?? 'Not in the glossary.');
  return createPortal(
    <div id={id} role="tooltip" className={styles.definition} style={{ ...at, width: WIDTH }}>
      {note !== undefined && <p className={styles.note}>{note}</p>}
      <p>{definition}</p>
    </div>,
    document.body,
  );
}
