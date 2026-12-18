import { X } from 'lucide-react';
import { useEffect } from 'react';

import { GuideButton } from '../components/GuideButton.tsx';
import { IconButton } from '../components/IconButton.tsx';
import { useUiStore } from '../store/uiStore.ts';
import { ChatPanel } from './ChatPanel.tsx';
import styles from './ChatDrawer.module.css';

/** The chat over a page (XY8): the same panel as the chart's side panel tab, at the right edge. */
export function ChatDrawer() {
  const close = () => {
    useUiStore.setState({ chatOver: false });
  };
  // Esc closes it, unless a dialog, menu or field used that Esc first (they preventDefault). On the
  // document, it runs before a page's panels (on the window): the drawer lies over them.
  useEffect(() => {
    const onKeyDown = (event: KeyboardEvent) => {
      if (event.key !== 'Escape' || event.defaultPrevented) return;
      event.preventDefault();
      close();
    };
    document.addEventListener('keydown', onKeyDown);
    return () => {
      document.removeEventListener('keydown', onKeyDown);
    };
  }, []);
  return (
    <aside className={styles.drawer} aria-labelledby="chat-drawer-title">
      <div className={styles.header}>
        <span id="chat-drawer-title">Claude chat</span>
        <span>
          <GuideButton section="guide-skills#the-chat-panel" />
          <IconButton
            label="Close the chat"
            shortcut="Esc"
            tooltipSide="bottom-end"
            icon={<X size={16} />}
            onClick={close}
          />
        </span>
      </div>
      <ChatPanel />
    </aside>
  );
}
