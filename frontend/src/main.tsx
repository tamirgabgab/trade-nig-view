import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { StrictMode } from 'react';
import { createRoot } from 'react-dom/client';

import { keepMessage } from './api/inbox.ts';
import { App } from './App.tsx';
import { RootErrorBoundary } from './components/RootErrorBoundary.tsx';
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

const queryClient = new QueryClient({
  defaultOptions: { queries: { staleTime: 60_000, refetchOnWindowFocus: false } },
});

const rootElement = document.getElementById('root');
if (!rootElement) {
  throw new Error('Root element #root not found');
}

createRoot(rootElement).render(
  <StrictMode>
    <RootErrorBoundary>
      <QueryClientProvider client={queryClient}>
        <App />
      </QueryClientProvider>
    </RootErrorBoundary>
  </StrictMode>,
);
