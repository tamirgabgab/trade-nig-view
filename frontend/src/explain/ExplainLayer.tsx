import { useEffect, useLayoutEffect } from 'react';

import { Button } from '../components/Button.tsx';
import { altKey } from '../components/keyTarget.ts';
import { useGlobalHotkey } from '../components/useGlobalHotkey.ts';
import { closeExplain, toggleExplainMode, useExplainStore } from '../store/explainStore.ts';
import { useUiStore } from '../store/uiStore.ts';
import styles from './Explain.module.css';
import { ExplainWindow } from './ExplainWindow.tsx';

/** `data-explain` on the root: the pointer over a number that has an explanation says so. */
const mark = (on: boolean) => {
  document.documentElement.toggleAttribute('data-explain', on);
};

/** Alt held, or Explain mode (Alt+W): the number picked is explained in a window beside it (WV8,
 *  ADR 0273). */
export function ExplainLayer() {
  const mode = useExplainStore((s) => s.mode);
  const shown = useExplainStore((s) => s.shown);
  const view = useUiStore((s) => s.view);
  const tab = useUiStore((s) => s.pageTabs[s.view]);
  const modal = useUiStore((s) => s.modal);
  useGlobalHotkey(altKey('KeyW'), toggleExplainMode, true);
  // The number it is beside went with its page (another day's or symbol's too), or is under a dialog.
  useEffect(() => closeExplain, [view, tab, modal]);

  // A number stops being a button with the mode: the focus goes to what it lies in, not away.
  useLayoutEffect(() => {
    if (mode) return;
    const at = document.activeElement?.closest('[data-explained]');
    at?.parentElement?.closest<HTMLElement>('button, a, [tabindex]')?.focus();
  }, [mode]);

  useEffect(() => {
    mark(mode);
    const held = (e: KeyboardEvent) => {
      // Ctrl+Alt is AltGr: a letter being typed.
      mark(mode || (e.altKey && !e.ctrlKey && !e.metaKey));
    };
    const up = (e: KeyboardEvent) => {
      held(e);
      // After Alt+click the key's release would open the browser's menu.
      if (e.key === 'Alt' && useExplainStore.getState().shown !== null) e.preventDefault();
    };
    const left = () => {
      mark(mode); // Alt+Tab: its release goes to the other window
    };
    const escape = (e: KeyboardEvent) => {
      // The window closes first (its own Esc).
      if (e.key !== 'Escape' || !mode || useExplainStore.getState().shown !== null) return;
      // A dialog over the numbers closes first, by its own Esc; of the rest one press ends the mode.
      const dialog = '[role="dialog"], [role="alertdialog"]';
      if (e.target instanceof Element && e.target.closest(dialog) !== null) return;
      e.preventDefault();
      e.stopPropagation();
      useExplainStore.setState({ mode: false });
    };
    window.addEventListener('keydown', held);
    window.addEventListener('keyup', up);
    window.addEventListener('blur', left);
    window.addEventListener('keydown', escape, true);
    return () => {
      mark(false);
      window.removeEventListener('keydown', held);
      window.removeEventListener('keyup', up);
      window.removeEventListener('blur', left);
      window.removeEventListener('keydown', escape, true);
    };
  }, [mode]);

  return (
    <>
      {mode && (
        <div className={styles.mode} role="status">
          <span>Explain mode: click a number, or Tab to it and press Enter.</span>
          <Button onClick={toggleExplainMode}>Turn off</Button>
        </div>
      )}
      {shown !== null && <ExplainWindow key={shown.id} {...shown} />}
    </>
  );
}
