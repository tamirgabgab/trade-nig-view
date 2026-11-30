import { Component, type ReactNode } from 'react';

import styles from './LazyBoundary.module.css';

interface Props {
  children: ReactNode;
  className?: string | undefined;
}

/**
 * Around a panel loaded on demand (`lazy`): if its code cannot be loaded (the dev server stopped,
 * say), a message takes its place and the rest of the app stays.
 */
export class LazyBoundary extends Component<Props, { failed: boolean }> {
  override state = { failed: false };

  static getDerivedStateFromError() {
    return { failed: true };
  }

  override render() {
    if (!this.state.failed) return this.props.children;
    return (
      <p className={this.props.className} role="alert">
        Could not load this panel.
        <button
          type="button"
          className={styles.reload}
          onClick={() => {
            window.location.reload();
          }}
        >
          Reload page
        </button>
      </p>
    );
  }
}
