import { useQuery, useQueryClient } from '@tanstack/react-query';
import { useRef, useState } from 'react';

import { previewTase, searchTase, type TaseFound } from '../api/addedSymbols.ts';
import { errorText } from '../api/client.ts';
import { activeWatchlist, useWatchlists } from '../api/watchlists.ts';
import { useChartStore } from '../store/chartStore.ts';
import { useUiStore } from '../store/uiStore.ts';
import { useWatchlistStore } from '../store/watchlistStore.ts';
import { addToUniverse } from './addedSymbol.ts';
import { Button } from './Button.tsx';
import confirm from './ConfirmDialog.module.css';
import { format } from './formatNumber.ts';
import shell from './ModalShell.module.css';
import { ModalShell } from './ModalShell.tsx';
import form from './NameDialog.module.css';
import styles from './TaseSearchDialog.module.css';
import { usePresence, type OverlayAttrs } from './usePresence.ts';

/** No watchlist: the symbol joins the universe only. */
const NONE = '';

/** Find a Tel Aviv share or ETF by Yahoo's search and add it to the universe (XY11b), opened
 *  from the symbol search. */
export function TaseSearchDialog() {
  const open = useUiStore((s) => (s.modal === 'taseSearch' ? s.symbolSeed : null));
  const closeModal = useUiStore((s) => s.closeModal);
  const { shown, attrs, key } = usePresence(open);
  if (shown === null) return null;
  return (
    <Finder
      key={key}
      seed={shown}
      attrs={attrs}
      onClose={() => {
        closeModal('taseSearch');
      }}
    />
  );
}

function Finder({
  seed,
  attrs,
  onClose,
}: {
  seed: string;
  attrs: OverlayAttrs;
  onClose: () => void;
}) {
  const [typed, setTyped] = useState(seed);
  // Yahoo is asked on Search only, never per key.
  const [asked, setAsked] = useState(seed.trim().length >= 2 ? seed.trim() : '');
  const [picked, setPicked] = useState<TaseFound | null>(null);
  const input = useRef<HTMLInputElement>(null);
  const found = useQuery({
    queryKey: ['tase-search', asked],
    queryFn: ({ signal }) => searchTase(asked, signal),
    enabled: asked !== '',
    staleTime: Infinity,
    retry: false,
  });
  const results = found.data ?? [];
  return (
    <ModalShell
      title="Find a Tel Aviv security"
      guide="guide-chart#a-tel-aviv-security-from-yahoo"
      attrs={attrs}
      initialFocus={input}
      onClose={onClose}
      className={styles.dialog}
    >
      <form
        className={form.form}
        onSubmit={(event) => {
          event.preventDefault();
          setPicked(null);
          // The same text again (after a failure): asked again, not a cached answer.
          if (typed.trim() === asked) void found.refetch();
          else setAsked(typed.trim());
        }}
      >
        <label className={form.label} htmlFor="tase-query">
          A name or a ticker in English, as Yahoo has it (a TASE number finds nothing)
        </label>
        <div className={styles.row}>
          <input
            id="tase-query"
            ref={input}
            className={shell.input}
            value={typed}
            placeholder="e.g. Elbit, Harel Sal or KSM-F74.TA"
            maxLength={50}
            onChange={(event) => {
              setTyped(event.target.value);
            }}
          />
          <Button type="submit" variant="primary" disabled={typed.trim().length < 2}>
            Search Yahoo
          </Button>
        </div>
        {found.isFetching && <p className={form.label}>Asking Yahoo…</p>}
        {found.error !== null && (
          <p className={form.error} role="alert">
            {errorText(found.error)}
          </p>
        )}
        {found.isSuccess && results.length === 0 && (
          <p className={form.label}>No Tel Aviv share or ETF found for “{asked}”.</p>
        )}
        {results.length > 0 && (
          <ul className={styles.results} aria-label="Tel Aviv securities found">
            {results.map((r) => (
              <li key={r.symbol}>
                <button
                  type="button"
                  className={styles.result}
                  aria-pressed={picked?.symbol === r.symbol}
                  onClick={() => {
                    setPicked(r);
                  }}
                >
                  <span className={styles.ticker}>{r.symbol}</span>
                  <span className={styles.name}>{r.name}</span>
                  <span className={styles.kind}>
                    {r.known ? 'In the universe' : r.type === 'etf' ? 'ETF' : 'Share'}
                  </span>
                </button>
              </li>
            ))}
          </ul>
        )}
      </form>
      {picked !== null && <Card key={picked.symbol} picked={picked} onDone={onClose} />}
    </ModalShell>
  );
}

/** The picked result: opened when it is in the universe, else its history and Add. */
function Card({ picked, onDone }: { picked: TaseFound; onDone: () => void }) {
  const client = useQueryClient();
  const setSymbol = useChartStore((s) => s.setSymbol);
  const lists = useWatchlists().data ?? [];
  const active = activeWatchlist(lists, useWatchlistStore.getState().active);
  // Unchosen: the shown watchlist, once the lists are read.
  const [chosen, setList] = useState<string | null>(null);
  const list = chosen ?? active?.name ?? NONE;
  const [adding, setAdding] = useState(false);
  const [failed, setFailed] = useState<string | null>(null);
  const preview = useQuery({
    queryKey: ['tase-preview', picked.symbol],
    queryFn: ({ signal }) => previewTase(picked.symbol, signal),
    enabled: !picked.known,
    retry: false,
  });
  if (picked.known) {
    return (
      <section className={styles.card} aria-label={picked.symbol}>
        <p className={styles.line}>{picked.symbol} is already in the universe.</p>
        <div className={confirm.actions}>
          <Button
            variant="primary"
            onClick={() => {
              setSymbol(picked.symbol);
              onDone();
            }}
          >
            Open {picked.symbol}
          </Button>
        </div>
      </section>
    );
  }
  const p = preview.data;
  return (
    <section className={styles.card} aria-label={picked.symbol} aria-busy={preview.isFetching}>
      {preview.isFetching && <p className={form.label}>Reading its history from Yahoo…</p>}
      {preview.error !== null && (
        <p className={form.error} role="alert">
          {errorText(preview.error)}
        </p>
      )}
      {p !== undefined && (
        <>
          <dl className={styles.facts}>
            <dt>Name</dt>
            <dd>{p.info.name}</dd>
            <dt>Daily bars</dt>
            <dd>
              {format(p.bars, 'count')}, {p.first} to {p.last}
            </dd>
            <dt>Unit</dt>
            <dd>
              Agorot on Yahoo, shown in shekels with {format(p.info.decimals, 'count')} decimals
            </dd>
            <dt>Days with no price</dt>
            <dd>
              {format(p.unpricedDays, 'count')} of {format(p.openDays, 'count')} open days
            </dd>
            <dt>Bars dropped</dt>
            <dd>
              {format(p.dropped, 'count')}
              {p.dropped > 0 && ' (an open outside the day’s range, such as a fund’s base price)'}
            </dd>
          </dl>
          <label className={form.label} htmlFor="tase-list">
            Also add it to the watchlist
          </label>
          <select
            id="tase-list"
            className={shell.input}
            value={list}
            onChange={(event) => {
              setList(event.target.value);
            }}
          >
            {lists.map((l) => (
              <option key={l.name} value={l.name}>
                {l.name}
              </option>
            ))}
            <option value={NONE}>None</option>
          </select>
          {failed !== null && (
            <p className={form.error} role="alert">
              {failed}
            </p>
          )}
          <div className={confirm.actions}>
            <Button
              variant="primary"
              disabled={adding}
              onClick={() => {
                setAdding(true);
                addToUniverse(client, p.info.symbol, list === NONE ? null : list)
                  .then((info) => {
                    setSymbol(info.symbol);
                    onDone();
                  })
                  .catch((e: unknown) => {
                    setFailed(errorText(e));
                    setAdding(false);
                  });
              }}
            >
              Add {p.info.symbol}
            </Button>
          </div>
        </>
      )}
    </section>
  );
}
