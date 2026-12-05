import { Component, type ErrorInfo, type ReactNode } from 'react';

import { Button } from './Button.tsx';
import styles from './RootErrorBoundary.module.css';

/**
 * Around the whole app (UX5, ADR 0105): a render error shows a screen that says so, with Try again,
 * instead of a blank page. Try again renders the app afresh; the error is in the console.
 */
export class RootErrorBoundary extends Component<{ children: ReactNode }, { error: Error | null }> {
  override state: { error: Error | null } = { error: null };

  static getDerivedStateFromError(error: Error) {
    return { error };
  }

  override componentDidCatch(error: Error, info: ErrorInfo) {
    console.error('ChartLab hit a render error', error, info.componentStack);
  }

  override render() {
    const { error } = this.state;
    if (error === null) return this.props.children;
    return (
      <main className={styles.screen} role="alert" aria-labelledby="root-error-title">
        <h1 id="root-error-title" className={styles.title}>
          Something went wrong on this screen
        </h1>
        <p className={styles.text}>
          Your layouts, drawings and settings are saved. Try again to reload the screen; if it
          happens again, reload the page.
        </p>
        <p className={styles.detail}>{error.message}</p>
        <div className={styles.actions}>
          <Button
            variant="primary"
            onClick={() => {
              this.setState({ error: null });
            }}
          >
            Try again
          </Button>
          <Button
            onClick={() => {
              window.location.reload();
            }}
          >
            Reload page
          </Button>
        </div>
      </main>
    );
  }
}
