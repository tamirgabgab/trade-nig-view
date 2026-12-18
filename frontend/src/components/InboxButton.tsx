import { Bell } from 'lucide-react';
import { useId, useRef, useState } from 'react';

import {
  useInbox,
  useInboxActions,
  type InboxKind,
  type InboxLink,
  type InboxMessage,
} from '../api/inbox.ts';
import { useChartStore } from '../store/chartStore.ts';
import { SIDEBAR_TABS, VIEW_ORDER, useUiStore } from '../store/uiStore.ts';
import { askFirst } from './askFirst.ts';
import { Button } from './Button.tsx';
import { EventTime } from './EventTime.tsx';
import { format } from './formatNumber.ts';
import { IconButton } from './IconButton.tsx';
import styles from './InboxButton.module.css';
import { usePopoverDismiss } from './usePopoverDismiss.ts';

const KIND_LABELS: Record<InboxKind, string> = {
  alert: 'Alert',
  watcher: 'Watcher',
  follow_up: 'Follow-up',
  account: 'Paper account',
  backup: 'Backup',
  app: 'App',
};

/** Go where a message happened: its symbol's chart (and a side panel tab), a view, a Settings
 *  section. */
function go(link: InboxLink): void {
  const ui = useUiStore.getState();
  if (link.symbol) {
    useChartStore.getState().setSymbol(link.symbol);
    ui.setView('chart');
  }
  const view = VIEW_ORDER.find((v) => v === link.view);
  if (view) ui.setView(view);
  const tab = SIDEBAR_TABS.find((t) => t === link.tab);
  if (tab) {
    ui.setView('chart');
    ui.openSidebar(tab);
  }
  if (link.settings) ui.openSettingsSection(link.settings);
}

/**
 * The notification centre (UT4, ADR 0185): a bell in the top bar with the unread count, and a
 * popover of every kept message, newest first: the alerts and watchers that fired, the
 * follow-ups, the paper accounts' notes, a failed backup, and the page's failures and toasts with
 * Undo or Show. A click marks one read and goes where it happened.
 */
export function InboxButton() {
  const data = useInbox().data;
  const { read, clear } = useInboxActions();
  const [open, setOpen] = useState(false);
  const [kind, setKind] = useState<InboxKind | 'all'>('all');
  const button = useRef<HTMLButtonElement>(null);
  const box = useRef<HTMLDivElement>(null);
  const id = useId();
  usePopoverDismiss(open, box, button, setOpen);

  const unread = data?.unread ?? 0;
  const messages = (data?.messages ?? []).filter((m) => kind === 'all' || m.kind === kind);
  const pick = (m: InboxMessage) => {
    if (!m.read) read([m.id]);
    setOpen(false);
    if (m.link) go(m.link);
  };

  return (
    <span className={styles.anchor}>
      <IconButton
        ref={button}
        label={unread > 0 ? `Notifications, ${format(unread, 'count')} unread` : 'Notifications'}
        tooltip="What happened: alerts, follow-ups, the paper accounts and failures"
        tooltipSide="bottom-end"
        icon={<Bell size={18} />}
        aria-haspopup="dialog"
        aria-expanded={open}
        aria-controls={open ? id : undefined}
        onClick={() => {
          setOpen(!open);
        }}
      />
      {unread > 0 && (
        <span className={styles.count} aria-hidden="true">
          {unread > 99 ? '99+' : format(unread, 'count')}
        </span>
      )}
      {open && (
        <div
          ref={box}
          id={id}
          role="dialog"
          aria-label="Notifications"
          tabIndex={-1}
          className={styles.box}
        >
          <div className={styles.head}>
            <h2 className={styles.title}>Notifications</h2>
            <label className={styles.filter}>
              Show
              <select
                value={kind}
                onChange={(e) => {
                  setKind(e.target.value as InboxKind | 'all');
                }}
              >
                <option value="all">All</option>
                {Object.entries(KIND_LABELS).map(([k, label]) => (
                  <option key={k} value={k}>
                    {label}
                  </option>
                ))}
              </select>
            </label>
          </div>
          <div className={styles.actions}>
            <Button
              size="sm"
              disabled={unread === 0}
              onClick={() => {
                read(null);
              }}
            >
              Mark all read
            </Button>
            <Button
              size="sm"
              disabled={data === undefined || data.messages.length === 0}
              onClick={() => {
                askFirst(
                  {
                    title: 'Clear every notification?',
                    message: 'They cannot be put back.',
                    confirmLabel: 'Clear notifications',
                    run: () => {
                      clear();
                    },
                  },
                  true,
                );
              }}
            >
              Clear all
            </Button>
          </div>
          {messages.length === 0 ? (
            <p className={styles.empty}>
              {kind === 'all'
                ? 'Nothing yet. Alerts that fire, follow-ups, the paper accounts’ notes and failures land here.'
                : `No ${KIND_LABELS[kind].toLowerCase()} notifications.`}
            </p>
          ) : (
            <ul className={styles.list}>
              {messages.map((m) => (
                <li key={m.id}>
                  <button
                    type="button"
                    className={styles.item}
                    data-unread={!m.read || undefined}
                    onClick={() => {
                      pick(m);
                    }}
                  >
                    <span className={styles.meta}>
                      {!m.read && <span className={styles.dot} aria-label="Unread" />}
                      {KIND_LABELS[m.kind]}
                      {m.link?.symbol ? ` · ${m.link.symbol}` : ''}
                      <span className={styles.time}>
                        <EventTime time={Math.round(m.created)} />
                      </span>
                    </span>
                    <span className={styles.text}>{m.title}</span>
                    {m.body && <span className={styles.body}>{m.body}</span>}
                  </button>
                </li>
              ))}
            </ul>
          )}
        </div>
      )}
    </span>
  );
}
