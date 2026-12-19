import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { act, renderHook, waitFor } from '@testing-library/react';
import type { ReactNode } from 'react';

import { useUiStore } from '../store/uiStore.ts';
import { useWatchlistStore } from '../store/watchlistStore.ts';
import { defaultWatchlists, jsonResponse, stubApi, SYMBOLS } from '../test/render.tsx';
import { useWatchlistEditor } from './useWatchlistEditor.ts';

const CONFLICT = { title: 'Conflict', status: 409, detail: 'stale', code: 'revision_conflict' };

function renderEditor() {
  const client = new QueryClient({ defaultOptions: { queries: { retry: false, gcTime: 0 } } });
  const wrapper = ({ children }: { children: ReactNode }) => (
    <QueryClientProvider client={client}>{children}</QueryClientProvider>
  );
  return renderHook(() => useWatchlistEditor(), { wrapper });
}

async function loaded(editor: ReturnType<typeof renderEditor>) {
  await waitFor(() => {
    expect(editor.result.current.active?.name).toBe('Default');
  });
  return editor.result.current.active?.sections.length ?? 0;
}

beforeEach(() => {
  useUiStore.setState(useUiStore.getInitialState());
  useWatchlistStore.setState(useWatchlistStore.getInitialState());
});

afterEach(() => {
  vi.unstubAllGlobals();
});

it('shows edits at once and saves them in order, each on the last revision (V0-6)', async () => {
  const sent: number[] = [];
  let release = (): void => undefined;
  const held = new Promise<void>((resolve) => {
    release = resolve;
  });
  stubApi({
    '/api/symbols': { body: SYMBOLS },
    '/api/watchlists': { body: defaultWatchlists() },
    '/api/watchlists/Default': async (_url, init) => {
      const body = JSON.parse(init?.body as string) as { revision: number; sections: unknown };
      sent.push(body.revision);
      if (sent.length === 1) await held; // the second edit comes while the first is saving
      return jsonResponse({
        name: 'Default',
        revision: body.revision + 1,
        sections: body.sections,
      });
    },
  });
  const editor = renderEditor();
  const before = await loaded(editor);
  for (const left of [before - 1, before - 2]) {
    act(() => {
      editor.result.current.edit((s) => s.slice(1));
    });
    await waitFor(() => {
      expect(editor.result.current.active?.sections).toHaveLength(left); // shown before saved
    });
  }
  expect(sent).toEqual([0]);
  release();
  await waitFor(() => {
    expect(editor.result.current.active?.revision).toBe(2);
  });
  expect(sent).toEqual([0, 1]);
  expect(editor.result.current.active?.sections).toHaveLength(before - 2);
});

it('says a save lost to another window, and shows that version (V0-6)', async () => {
  let gets = 0;
  stubApi({
    '/api/symbols': { body: SYMBOLS },
    '/api/watchlists': () => {
      gets += 1;
      return jsonResponse(defaultWatchlists());
    },
    '/api/watchlists/Default': () => jsonResponse(CONFLICT, 409),
  });
  const editor = renderEditor();
  const before = await loaded(editor);
  act(() => {
    editor.result.current.edit((s) => s.slice(1));
  });
  await waitFor(() => {
    expect(useUiStore.getState().toast?.message).toBe(
      'Could not save the watchlist: it was changed in another window; showing that version',
    );
  });
  await waitFor(() => {
    expect(editor.result.current.active?.sections).toHaveLength(before);
  });
  expect(gets).toBe(2);
});

it("lists each account's holdings read-only: no edit is sent, a copy is a list of your own (XY16)", async () => {
  const sent: string[] = [];
  stubApi({
    '/api/symbols': { body: SYMBOLS },
    '/api/watchlists': { body: defaultWatchlists() },
    '/api/watchlists/holdings': {
      body: {
        watchlists: [
          {
            name: 'Holdings: Leumi',
            revision: 0,
            sections: [{ title: 'Leumi', symbols: ['AAPL'] }],
          },
        ],
      },
    },
    '/api/watchlists/Mine': (_url, init) => {
      sent.push(init?.method ?? 'GET');
      const body = JSON.parse(init?.body as string) as { sections: unknown };
      return jsonResponse({ name: 'Mine', revision: 1, sections: body.sections });
    },
  });
  const editor = renderEditor();
  await loaded(editor);
  await waitFor(() => {
    expect(editor.result.current.lists.map((l) => l.name)).toContain('Holdings: Leumi');
  });
  act(() => {
    editor.result.current.select('Holdings: Leumi');
  });
  expect(editor.result.current.readOnly).toBe(true);
  act(() => {
    editor.result.current.edit(() => []);
  });
  expect(editor.result.current.active?.sections[0]?.symbols).toEqual(['AAPL']);
  expect(useUiStore.getState().toast?.message).toMatch(/kept in step with the ledger/);
  await act(async () => {
    await editor.result.current.copy('Mine');
  });
  expect(sent).toEqual(['PUT']);
  expect(editor.result.current.active?.name).toBe('Mine');
  expect(editor.result.current.readOnly).toBe(false);
});
