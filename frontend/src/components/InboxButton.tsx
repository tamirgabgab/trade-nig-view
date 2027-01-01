import { Bell } from 'lucide-react';
import { useId, useRef, useState } from 'react';

import { useInbox, useInboxActions, type InboxKind, type InboxMessage } from '../api/inbox.ts';
import { onPhone } from '../store/onPhone.ts';
import { askFirst } from './askFirst.ts';
import { Button } from './Button.tsx';
import { EventTime } from './EventTime.tsx';
import { amountsIn, format } from './formatNumber.ts';
import { goToLink } from './goToLink.ts';
import { IconButton } from './IconButton.tsx';
import styles from './InboxButton.module.css';
import { symbolName } from './symbolName.ts';
import { unreadText } from './unreadText.ts';
import { usePopoverDismiss } from './usePopoverDismiss.ts';

const KIND_LABELS: Record<InboxKind, string> = {
  alert: 'Alert',
  watcher: 'Watcher',
  follow_up: 'Follow-up',
  account: 'Paper account',
  portfolio: 'Portfolio',
  backup: 'Backup',
  service: 'Background service',
  app: 'App',
};

/**
 * The notification centre (UT4, ADR 0189): a bell in the top bar with the unread count, and a
 * popover of every kept message, newest first: the alerts and watchers that fired, the
 * follow-ups, the paper accounts' notes, the real portfolio's rules, a failed backup, a
 * background service's fault, and the page's failures and toasts with Undo or Show. A click marks one read and goes where it happened.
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
  // Older messages than the listed ones are kept: a kind's own list reaches further back.
  const list = useInbox(open && data?.more ? kind : 'all').data ?? data;
  const messages = (list?.messages ?? []).filter((m) => kind === 'all' || m.kind === kind);
  const pick = (m: InboxMessage) => {
    if (!m.read && !onPhone()) read([m.id]);
    setOpen(false);
    if (m.link) goToLink(m.link);
  };

  return (
    <span className={styles.anchor}>
      <IconButton
        ref={button}
        label={unread > 0 ? `Notifications, ${format(unread, 'count')} unread` : 'Notifications'}
        tooltip="Alerts, follow-ups, the paper accounts and failures"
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
          {unreadText(unread)}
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
          <div data-edits="" className={styles.actions}>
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
                    message:
                      'They cannot be put back, and Today no longer lists the alerts among them.',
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
                      {m.link?.symbol ? ` · ${symbolName(m.link.symbol)}` : ''}
                      <span className={styles.time}>
                        <EventTime time={Math.round(m.created)} />
                      </span>
                    </span>
                    <span className={styles.text}>{amountsIn(m.title)}</span>
                    {m.body && <span className={styles.body}>{amountsIn(m.body)}</span>}
                  </button>
                </li>
              ))}
            </ul>
          )}
          {list?.more && (
            <p className={styles.empty}>
              Only the newest are listed. An older alert is on the page of its day.
            </p>
          )}
        </div>
      )}
    </span>
  );
}
