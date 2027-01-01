import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { StrictMode } from 'react';
import { createRoot } from 'react-dom/client';

import { ApiError, ServerDownError } from './api/client.ts';
import { DOWN_POLL_MS } from './api/health.ts';
import { keepMessage } from './api/inbox.ts';
import { App } from './App.tsx';
import { RootErrorBoundary } from './components/RootErrorBoundary.tsx';
import { startPhone } from './phone/start.ts';
import { onPhone } from './store/onPhone.ts';
import { openAtStart } from './store/startPlace.ts';
import { keepToasts } from './store/uiStore.ts';
import './styles/global.css';

// The notification centre keeps failures and toasts with Undo or Show (UT4), where they happened;
// not a request a reload or a closing window cut off ("Failed to fetch").
let leaving = false;
window.addEventListener('beforeunload', () => {
  leaving = true;
});
keepToasts((title, view) => {
  if (!leaving) keepMessage(title, { view });
});

// An update replaces the build and its chunks (OP1): a tab opened before it reloads, once, on the
// first panel it cannot load and takes the new build. Another failure within a minute (no server
// yet) is left to the panel's "Could not load" note, not a loop of reloads.
window.addEventListener('vite:preloadError', (event) => {
  try {
    const last = Number(sessionStorage.getItem('chartlab.reloadedForChunk') ?? 0);
    if (Date.now() - last < 60_000) return;
    sessionStorage.setItem('chartlab.reloadedForChunk', String(Date.now()));
  } catch {
    return; // no session storage: the note, not a reload that could repeat
  }
  event.preventDefault();
  window.location.reload();
});

const phone = onPhone();
const queryClient = new QueryClient({
  // The backend is on this computer: with no internet (the browser's `offline` event) React Query
  // would hold every read and save, and each page would stay on its "Reading…".
  defaultOptions: {
    mutations: { networkMode: 'always' },
    queries: {
      // A phone's app says itself when its computer does not answer, and asks nothing then (PH4).
      networkMode: phone ? 'online' : 'always',
      refetchOnReconnect: true, // off with 'always': what the server could not download is asked again
      staleTime: 60_000,
      // A phone's app is left and come back to (PH4): what it shows is asked again.
      refetchOnWindowFocus: phone,
      // A server that does not answer is waited for (QW2): what is on the screen stays, and what
      // is missing fills in when it is back. Any other failure is tried three times more, but for
      // what a phone may not read (PH1). A read
      // someone waits for (`client.query`) sets `retry: false`, a mutation uses `settled`.
      retry: (times, e) =>
        e instanceof ServerDownError ||
        (times < 3 && !(e instanceof ApiError && e.code === 'not_on_the_phone')),
      retryDelay: (times, e) =>
        e instanceof ServerDownError ? DOWN_POLL_MS : Math.min(1000 * 2 ** times, 30_000),
    },
  },
});

const rootElement = document.getElementById('root');
if (!rootElement) {
  throw new Error('Root element #root not found');
}

if (phone) startPhone();
openAtStart();
createRoot(rootElement).render(
  <StrictMode>
    <RootErrorBoundary>
      <QueryClientProvider client={queryClient}>
        <App />
      </QueryClientProvider>
    </RootErrorBoundary>
  </StrictMode>,
);
