import { useUiStore } from '../store/uiStore.ts';
import { ModalShell } from './ModalShell.tsx';
import { SHORTCUT_SECTIONS } from './shortcuts.ts';
import styles from './ShortcutsDialog.module.css';
import { usePresence } from './usePresence.ts';

/** `?` dialog listing every keyboard shortcut. */
export function ShortcutsDialog() {
  const open = useUiStore((s) => s.modal === 'shortcuts');
  const closeModal = useUiStore((s) => s.closeModal);
  const { shown, attrs, key } = usePresence(open ? true : null);
  if (shown === null) return null;
  return (
    <ModalShell
      key={key}
      title="Keyboard shortcuts"
      attrs={attrs}
      guide="guide-reference#keyboard-shortcuts"
      onClose={() => {
        closeModal('shortcuts');
      }}
    >
      {/* Focusable: the keyboard can scroll the list (V6-13). */}
      <div className={styles.body} role="region" aria-label="Shortcut list" tabIndex={0}>
        {SHORTCUT_SECTIONS.map((section) => (
          <section key={section.title} aria-label={section.title}>
            <h3 className={styles.section}>{section.title}</h3>
            <dl className={styles.list}>
              {section.shortcuts.map((shortcut) => (
                <div key={shortcut.action} className={styles.row}>
                  <dt className={styles.keys}>
                    {shortcut.keys.map((key) => (
                      <kbd key={key} className={styles.kbd}>
                        {key}
                      </kbd>
                    ))}
                  </dt>
                  <dd className={styles.action}>{shortcut.action}</dd>
                </div>
              ))}
            </dl>
          </section>
        ))}
        <p className={styles.note}>On a Mac, Cmd stands for Ctrl.</p>
      </div>
    </ModalShell>
  );
}
