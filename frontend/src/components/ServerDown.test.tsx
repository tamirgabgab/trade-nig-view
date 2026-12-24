import { useQuery } from '@tanstack/react-query';
import { screen, waitFor } from '@testing-library/react';
import userEvent from '@testing-library/user-event';

import { apiGet } from '../api/client.ts';
import { HEALTH_OK, jsonResponse, renderWithQuery, stubApi } from '../test/render.tsx';
import { ServerDown } from './ServerDown.tsx';

afterEach(() => {
  vi.unstubAllGlobals();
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
