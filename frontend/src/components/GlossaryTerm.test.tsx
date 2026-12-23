import { act, render, screen, waitFor } from '@testing-library/react';
import userEvent from '@testing-library/user-event';

import { useUiStore } from '../store/uiStore.ts';
import { renderWithQuery, stubApi } from '../test/render.tsx';
import { Term } from './Term.tsx';

const NOTE = 'E[R] / E[R²]';
const DEFINITION = 'The fraction that grows it fastest.';

const kelly = () => screen.getByRole('link', { name: 'Kelly' });

beforeEach(() => {
  const markdown = `# Glossary\n\n### Kelly fraction\n\n${DEFINITION}\n`;
  stubApi({ '/api/learn/glossary': { body: { slug: 'glossary', markdown } } });
});

afterEach(() => {
  vi.unstubAllGlobals();
});

describe('Term and GlossaryTerm (FL1)', () => {
  it('asks for nothing and draws nothing before a hover', () => {
    // With no QueryClient, as the tables' own tests render them.
    render(<Term note={NOTE}>Kelly</Term>);
    expect(kelly()).not.toHaveAttribute('aria-describedby');
    expect(screen.queryByRole('tooltip')).not.toBeInTheDocument();
    expect(fetch).not.toHaveBeenCalled();
  });

  it('shows the note and the definition on hover, outside the table, and takes them away', async () => {
    const user = userEvent.setup();
    renderWithQuery(<Term note={NOTE}>Kelly</Term>);
    await user.hover(kelly());
    await waitFor(() => {
      expect(kelly()).toHaveAccessibleDescription(`${NOTE} ${DEFINITION}`);
    });
    expect(screen.getByRole('tooltip').parentElement).toBe(document.body);
    expect(kelly()).not.toHaveAttribute('title');
    await user.unhover(kelly());
    expect(screen.queryByRole('tooltip')).not.toBeInTheDocument();
    expect(kelly()).not.toHaveAttribute('aria-describedby');
  });

  it('shows them on focus; Esc closes the box alone', async () => {
    const user = userEvent.setup();
    const onKeyDown = vi.fn();
    renderWithQuery(
      <div onKeyDown={onKeyDown}>
        <Term note={NOTE}>Kelly</Term>
      </div>,
    );
    await user.tab();
    expect(kelly()).toHaveFocus();
    await waitFor(() => {
      expect(kelly()).toHaveAccessibleDescription(`${NOTE} ${DEFINITION}`);
    });
    // The pointer passing over it leaves the box, which the focus still holds.
    await user.hover(kelly());
    await user.unhover(kelly());
    expect(screen.getByRole('tooltip')).toBeInTheDocument();

    await user.keyboard('{Escape}');
    expect(screen.queryByRole('tooltip')).not.toBeInTheDocument();
    expect(kelly()).toHaveFocus();
    expect(onKeyDown).not.toHaveBeenCalled();
    // With no box, Esc is the drawer's.
    await user.keyboard('{Escape}');
    expect(onKeyDown).toHaveBeenCalledOnce();
  });

  it('opens the glossary at the entry on click; the focus its drawer gives back shows nothing', async () => {
    const user = userEvent.setup();
    renderWithQuery(<Term>Kelly</Term>);
    await user.click(kelly());
    expect(useUiStore.getState().learnFor).toBe('page:glossary#kelly-fraction');
    // The drawer takes the focus, and gives it back as it closes.
    await user.tab();
    expect(kelly()).not.toHaveFocus();
    expect(screen.queryByRole('tooltip')).not.toBeInTheDocument();
    act(() => {
      kelly().focus();
    });
    expect(screen.queryByRole('tooltip')).not.toBeInTheDocument();
    // The next focus is the reader's own.
    await user.tab();
    await user.tab();
    expect(kelly()).toHaveFocus();
    expect(screen.getByRole('tooltip')).toBeInTheDocument();
  });

  // The window is jsdom's, 1024 x 768; the box is 320 wide and 8 from every edge.
  it.each([
    ['at the left edge', new DOMRect(0, 100, 40, 16), { left: '8px', top: '124px' }],
    ['at the right edge', new DOMRect(1000, 100, 60, 16), { left: '696px', top: '124px' }],
    ['at the bottom', new DOMRect(500, 700, 40, 16), { left: '220px', bottom: '76px' }],
  ])('stays inside the window %s', async (_, rect, place) => {
    const user = userEvent.setup();
    renderWithQuery(<Term>Kelly</Term>);
    vi.spyOn(kelly(), 'getBoundingClientRect').mockReturnValue(rect);
    await user.hover(kelly());
    expect(screen.getByRole('tooltip')).toHaveStyle({
      position: 'fixed',
      width: '320px',
      ...place,
    });
  });

  it('leaves a label with no entry as plain text, its note in its tooltip', () => {
    const { container, rerender } = render(<Term>Sharpe</Term>);
    expect(container.innerHTML).toBe('Sharpe');
    rerender(<Term note={NOTE}>Sharpe</Term>);
    expect(screen.getByTitle(NOTE)).toHaveTextContent('Sharpe');
    expect(screen.queryByRole('link')).not.toBeInTheDocument();
  });
});
