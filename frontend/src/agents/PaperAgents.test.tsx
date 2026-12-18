import { screen } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { describe, expect, it } from 'vitest';

import { jsonResponse, renderWithQuery, stubApi } from '../test/render.tsx';
import { PaperAgents } from './PaperAgents.tsx';

describe('PaperAgents (UT1)', () => {
  it('with none yet: one action in the empty page, and the new-agent panel from it', async () => {
    stubApi({
      '/api/agents': () => jsonResponse([]),
      '/api/strategies': () => jsonResponse({ saved: [], examples: [], python: [] }),
    });
    renderWithQuery(<PaperAgents />);
    expect(await screen.findByText(/No paper agent yet/)).toBeInTheDocument();
    const create = screen.getByRole('button', { name: 'New paper agent' });
    expect(create).toHaveAttribute('aria-expanded', 'false');
    // No empty list column beside it: the list and its button come with the first agent.
    expect(screen.queryByRole('navigation', { name: 'Agent list' })).toBeNull();
    await userEvent.click(create);
    expect(await screen.findByRole('complementary', { name: 'New paper agent' })).toBeVisible();
  });
});
