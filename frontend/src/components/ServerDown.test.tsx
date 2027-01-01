import { QueryClient, QueryClientProvider, useQuery } from '@tanstack/react-query';
import { render, screen, waitFor } from '@testing-library/react';
import userEvent from '@testing-library/user-event';

import { apiGet, ServerDownError } from '../api/client.ts';
import { useSymbolNoteActions, useSymbolNotes } from '../api/symbolNotes.ts';
import { HEALTH_OK, jsonResponse, renderWithQuery, stubApi } from '../test/render.tsx';
import { ServerDown } from './ServerDown.tsx';

afterEach(() => {
  vi.unstubAllGlobals();
  localStorage.removeItem('chartlab.phone');
});

/** A page's query that gave up (`retry: false`), as the ledger's are. */
function Page() {
  const { data, error } = useQuery({
    queryKey: ['page'],
    queryFn: () => apiGet('/page', (body) => String(body)),
  });
  return <p>{error?.message ?? data ?? 'Reading'}</p>;
}

it('says the server does not answer, and fills the page in by itself once it is back (QW2)', async () => {
  let up = false;
  const answer = (body: unknown) => () =>
    up ? jsonResponse(body) : Promise.reject(new TypeError('Failed to fetch'));
  stubApi({ '/api/health': answer(HEALTH_OK), '/api/page': answer('The page') });
  renderWithQuery(
    <>
      <ServerDown />
      <Page />
    </>,
  );
  const note = await screen.findByRole('alert');
  expect(note).toHaveTextContent("ChartLab's server does not answer.");
  expect(note).not.toHaveTextContent('from before'); // it never answered: nothing is old
  // The page says it in the same words, not the browser's "Failed to fetch".
  expect(screen.getAllByText(/ChartLab's server does not answer\./)).toHaveLength(2);
  up = true;
  await userEvent.click(screen.getByRole('button', { name: 'Retry' }));
  expect(await screen.findByText('The page')).toBeVisible();
  expect(screen.queryByRole('alert')).toBeNull();
});

it('what was read stays, said to be from before', async () => {
  let up = true;
  stubApi({
    '/api/health': () =>
      up ? jsonResponse(HEALTH_OK) : Promise.reject(new TypeError('Failed to fetch')),
  });
  const { client } = renderWithQuery(<ServerDown />);
  await waitFor(() => {
    expect(client.getQueryData(['health'])).toBeDefined();
  });
  expect(screen.queryByRole('alert')).toBeNull();
  up = false;
  await client.refetchQueries({ queryKey: ['health'] });
  expect(await screen.findByRole('alert')).toHaveTextContent(
    /What is on the screen is from before/,
  );
});

/** A form as the symbol's note: a list on the screen that waits for the server, and a Save. */
function NoteForm() {
  useSymbolNotes();
  const save = useSymbolNoteActions('AAPL');
  return (
    <>
      <button
        type="button"
        disabled={save.isPending}
        onClick={() => {
          save.mutate('Cut below 20');
        }}
      >
        Save note
      </button>
      <p>{save.error?.message}</p>
    </>
  );
}

it('a form says why it did not save, though the lists it refreshes wait for the server', async () => {
  vi.stubGlobal(
    'fetch',
    vi.fn(() => Promise.reject(new TypeError('Failed to fetch'))),
  );
  const client = new QueryClient({
    // main.tsx's rule for a server that does not answer.
    defaultOptions: { queries: { retry: (_, e) => e instanceof ServerDownError } },
  });
  render(
    <QueryClientProvider client={client}>
      <NoteForm />
    </QueryClientProvider>,
  );
  await userEvent.click(screen.getByRole('button', { name: 'Save note' }));
  expect(await screen.findByText("ChartLab's server does not answer.")).toBeInTheDocument();
  expect(screen.getByRole('button', { name: 'Save note' })).toBeEnabled();
  client.clear();
});

it('on the phone says what can be wrong there, not to open the computer’s icon (PH2)', async () => {
  localStorage.setItem('chartlab.phone', '1');
  stubApi({ '/api/health': () => Promise.reject(new TypeError('Failed to fetch')) });
  renderWithQuery(<ServerDown />);
  const note = await screen.findByRole('alert');
  expect(note).toHaveTextContent('The computer is off or asleep');
  expect(note).not.toHaveTextContent('desktop icon');
});
