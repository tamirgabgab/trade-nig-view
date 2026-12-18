import { useQueryClient } from '@tanstack/react-query';
import { useEffect, useRef, useState } from 'react';

import { useAssistantInfo } from '../api/assistant.ts';
import { Button } from '../components/Button.tsx';
import { ClaudeMeter } from '../components/ClaudeMeter.tsx';
import { useChatStore } from '../store/chatStore.ts';
import styles from './ChatPanel.module.css';
import { ChatMessageView } from './ChatMessageView.tsx';
import { ConversationList } from './ConversationList.tsx';
import { ask, show, stop, useLiveChat } from './liveChat.ts';

/**
 * The chat beside every view (XY8 and XY9, ADR 0180): Claude answers about the interface from the
 * user guide and about the data through the app's read-only tools, streamed, with Stop. Every
 * tool call is a row of the conversation; every answer says what it cost. Nothing changes the app.
 */
export function ChatPanel() {
  const client = useQueryClient();
  const enabled = useAssistantInfo().data?.enabled;
  const { messages, streaming, error, loaded } = useLiveChat();
  const conversationId = useChatStore((s) => s.conversationId);
  const waiting = conversationId !== null && conversationId !== loaded; // being opened
  const screen = useChatStore((s) => s.screen);
  const setScreen = useChatStore((s) => s.setScreen);
  const [text, setText] = useState('');
  const [listing, setListing] = useState(false);
  const input = useRef<HTMLTextAreaElement>(null);
  const end = useRef<HTMLDivElement>(null);

  // The conversation kept from the last visit, once.
  useEffect(() => {
    if (conversationId !== null && conversationId !== loaded && !streaming) {
      void show(conversationId, client);
    }
  }, [conversationId, loaded, streaming, client]);

  useEffect(() => {
    input.current?.focus();
  }, []);

  useEffect(() => {
    end.current?.scrollIntoView({ block: 'end' });
  }, [messages]);

  const send = () => {
    const question = text.trim();
    if (question === '' || streaming || waiting || enabled !== true) return;
    setText('');
    void ask(question, client);
  };

  return (
    <div className={styles.panel}>
      <div className={styles.bar}>
        <Button
          size="sm"
          variant="ghost"
          disabled={streaming}
          onClick={() => {
            setListing(false);
            void show(null, client);
            input.current?.focus();
          }}
        >
          New chat
        </Button>
        <Button
          size="sm"
          variant="ghost"
          aria-expanded={listing}
          onClick={() => {
            setListing(!listing);
          }}
        >
          Conversations
        </Button>
        <label className={styles.switch}>
          <input
            type="checkbox"
            checked={screen}
            onChange={(e) => {
              setScreen(e.target.checked);
            }}
          />
          This screen
        </label>
      </div>
      {listing && (
        <ConversationList
          onPicked={() => {
            setListing(false);
          }}
        />
      )}
      {enabled === false && (
        <p className={styles.off} role="status">
          Claude is off: put ANTHROPIC_API_KEY in the .env file and restart ChartLab (Settings ›
          Keys &amp; privacy).
        </p>
      )}
      <div className={styles.log} role="log" aria-label="Conversation" aria-busy={streaming}>
        {messages.length === 0 && enabled === true && (
          <p className={styles.muted}>
            Ask about a screen or a control (answered from the user guide), or about your data:
            “What is AAPL’s RSI?”. Claude only reads; it changes nothing.
          </p>
        )}
        {messages.map((m, i) => (
          <ChatMessageView
            key={`${String(i)}-${m.role}`}
            message={m}
            live={streaming && i === messages.length - 1}
          />
        ))}
        <div ref={end} />
      </div>
      {error !== null && (
        <p className={styles.error} role="alert">
          {error}
        </p>
      )}
      <form
        className={styles.composer}
        onSubmit={(e) => {
          e.preventDefault();
          send();
        }}
      >
        <textarea
          ref={input}
          aria-label="Ask Claude"
          dir="auto"
          rows={3}
          maxLength={8000}
          placeholder="Ask in Hebrew or English · Enter sends, Shift+Enter a new line"
          value={text}
          disabled={enabled !== true}
          onChange={(e) => {
            setText(e.target.value);
          }}
          onKeyDown={(e) => {
            if (e.key === 'Enter' && !e.shiftKey && !e.nativeEvent.isComposing) {
              e.preventDefault();
              send();
            }
          }}
        />
        {streaming ? (
          <Button size="sm" variant="danger" onClick={() => void stop()}>
            Stop
          </Button>
        ) : (
          <Button
            size="sm"
            variant="primary"
            type="submit"
            disabled={enabled !== true || waiting || text.trim() === ''}
          >
            Send
          </Button>
        )}
      </form>
      {enabled === true && <ClaudeMeter pending={streaming} />}
    </div>
  );
}
