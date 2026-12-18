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
    // In the empty page, not the list's column (the list shows its button once there are agents).
    expect(screen.getByRole('navigation', { name: 'Agent list' })).not.toContainElement(create);
    await userEvent.click(create);
    expect(await screen.findByRole('complementary', { name: 'New paper agent' })).toBeVisible();
  });
});
