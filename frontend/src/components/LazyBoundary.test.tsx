import { fireEvent, screen } from '@testing-library/react';

import { QUOTES, renderWithQuery, stubApi, SYMBOLS } from '../test/render.tsx';
import { RightSidebar } from './RightSidebar.tsx';

// The Strategy tab's chunk cannot be loaded (the dev server stopped, say).
vi.mock('./StrategyPanel.tsx', () =>
  Promise.reject(new Error('Failed to fetch dynamically imported module')),
);

afterEach(() => {
  vi.unstubAllGlobals();
});

it('says a panel could not load and keeps the rest of the app', async () => {
  vi.stubGlobal(
    'matchMedia',
    vi.fn(() => ({ matches: false, addEventListener: vi.fn(), removeEventListener: vi.fn() })),
  );
  vi.spyOn(console, 'error').mockImplementation(() => undefined);
  stubApi({ '/api/symbols': { body: SYMBOLS }, '/api/quotes': { body: QUOTES } });
  renderWithQuery(<RightSidebar />);
  fireEvent.click(screen.getByRole('button', { name: 'Show strategy' }));
  expect(await screen.findByRole('alert')).toHaveTextContent('Could not load this panel');
  expect(screen.getByRole('toolbar', { name: 'Sidebar widgets' })).toBeInTheDocument();
  // V6-8: the way out is a button, not only a sentence.
  const reload = vi.fn();
  vi.stubGlobal('location', { reload });
  fireEvent.click(screen.getByRole('button', { name: 'Reload page' }));
  expect(reload).toHaveBeenCalledOnce();
});
