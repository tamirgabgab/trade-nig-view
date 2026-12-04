import { render, screen, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';

import { IconButton } from './IconButton.tsx';

describe('IconButton', () => {
  it('uses the label as accessible name and tooltip, with the shortcut', () => {
    render(<IconButton label="Trend line" shortcut="Alt+T" />);
    const button = screen.getByRole('button', { name: 'Trend line' });

    expect(within(button).getByTestId('tooltip')).toHaveTextContent('Trend lineAlt+T');
    expect(within(button).getByText('Alt+T').tagName).toBe('KBD');
    expect(button).toHaveAttribute('aria-keyshortcuts', 'Alt+T');
  });

  it('is named by its visible word, the tooltip keeping the longer label (V6-11)', () => {
    render(
      <IconButton label="Indicators" tooltip="Add indicator" text="Indicators" icon={<span />} />,
    );
    const button = screen.getByRole('button', { name: 'Indicators' });
    expect(screen.getByTestId('tooltip')).toHaveTextContent('Add indicator');
    expect(button).toHaveTextContent(/^Indicators/);
  });

  it('calls onClick when enabled', async () => {
    const onClick = vi.fn();
    render(<IconButton label="Save" onClick={onClick} />);

    await userEvent.click(screen.getByRole('button', { name: 'Save' }));

    expect(onClick).toHaveBeenCalledOnce();
  });

  it('is inert and skipped by Tab when the feature is coming later', async () => {
    const onClick = vi.fn();
    render(<IconButton label="Replay" comingIn="R7" onClick={onClick} />);
    const button = screen.getByRole('button', { name: 'Replay' });

    await userEvent.tab();
    expect(button).not.toHaveFocus();
    await userEvent.click(button);

    expect(onClick).not.toHaveBeenCalled();
    expect(button).toHaveAttribute('aria-disabled', 'true');
    expect(button).toHaveAccessibleDescription('Coming in R7');
    expect(within(button).getByTestId('tooltip')).toHaveTextContent('Replaycoming in R7');
  });

  it('exposes toggle state through aria-pressed', () => {
    render(<IconButton label="Magnet" pressed />);

    expect(screen.getByRole('button', { name: 'Magnet' })).toHaveAttribute('aria-pressed', 'true');
  });
});
