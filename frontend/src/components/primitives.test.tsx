import { render, screen } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { useState } from 'react';

import { axeViolations } from '../test/axe.ts';
import { Badge } from './Badge.tsx';
import { Button } from './Button.tsx';
import { ClaudeOff } from './ClaudeOff.tsx';
import { Kpi } from './Kpi.tsx';
import { Notice } from './Notice.tsx';
import { SegmentedControl } from './SegmentedControl.tsx';

const PROFILES = [
  { value: 'day', label: 'Day' },
  { value: 'swing', label: 'Swing' },
  { value: 'position', label: 'Position', disabled: true },
  { value: 'long_term', label: 'Long-term' },
] as const;
type Profile = (typeof PROFILES)[number]['value'];

function Profiles({ onChange }: { onChange?: (value: Profile) => void }) {
  const [value, setValue] = useState<Profile>('swing');
  return (
    <SegmentedControl
      label="Profile"
      options={PROFILES}
      value={value}
      onChange={(next) => {
        setValue(next);
        onChange?.(next);
      }}
    />
  );
}

/** One of each, as a screen shows them. */
function Gallery() {
  return (
    <main>
      <Button variant="primary">Run</Button>
      <Button>Save</Button>
      <Button variant="ghost" size="sm">
        Details
      </Button>
      <Button variant="danger">Delete</Button>
      <Button variant="danger" filled>
        Delete the agent
      </Button>
      <Profiles />
      <Badge>Synthetic</Badge>
      <Badge tone="down">Halted</Badge>
      <dl>
        <Kpi label="Return" value="12.5 %" sub="buy and hold 8.1 %" lead />
        <Kpi label="Trades" value="42" />
      </dl>
      <Notice tone="warning">The source is offline.</Notice>
      <ClaudeOff to="translate a strategy" />
    </main>
  );
}

describe('Button', () => {
  it.each(['primary', 'secondary', 'ghost', 'danger'] as const)(
    'is a %s button that is never a submit by default',
    (variant) => {
      render(<Button variant={variant}>Go</Button>);
      const button = screen.getByRole('button', { name: 'Go' });
      expect(button).toHaveAttribute('data-variant', variant);
      expect(button).toHaveAttribute('type', 'button');
      expect(button).toHaveAttribute('data-size', 'md');
    },
  );

  it('fills a danger only when asked, and passes clicks and its own class', async () => {
    const onClick = vi.fn();
    render(
      <Button variant="danger" filled size="sm" className="mine" onClick={onClick}>
        Delete
      </Button>,
    );
    const button = screen.getByRole('button', { name: 'Delete' });
    expect(button).toHaveAttribute('data-filled', '');
    expect(button).toHaveAttribute('data-size', 'sm');
    expect(button).toHaveClass('mine');
    await userEvent.click(button);
    expect(onClick).toHaveBeenCalledOnce();
  });
});

describe('SegmentedControl', () => {
  it('is a radio group whose one tab stop is the chosen option', () => {
    render(<Profiles />);
    expect(screen.getByRole('radiogroup', { name: 'Profile' })).toBeInTheDocument();
    const swing = screen.getByRole('radio', { name: 'Swing' });
    expect(swing).toBeChecked();
    expect(swing).toHaveAttribute('tabindex', '0');
    expect(screen.getByRole('radio', { name: 'Day' })).toHaveAttribute('tabindex', '-1');
  });

  it('moves with the arrows, Home and End, skipping a disabled option', async () => {
    const user = userEvent.setup();
    const seen: string[] = [];
    render(<Profiles onChange={(v) => seen.push(v)} />);
    await user.click(screen.getByRole('radio', { name: 'Swing' }));
    await user.keyboard('{ArrowRight}');
    expect(screen.getByRole('radio', { name: 'Long-term' })).toBeChecked();
    expect(screen.getByRole('radio', { name: 'Long-term' })).toHaveFocus();
    await user.keyboard('{ArrowRight}'); // wraps to the first
    expect(screen.getByRole('radio', { name: 'Day' })).toBeChecked();
    await user.keyboard('{End}{ArrowLeft}');
    expect(screen.getByRole('radio', { name: 'Swing' })).toBeChecked();
    await user.keyboard('{Home}');
    expect(seen).toEqual(['long_term', 'day', 'long_term', 'swing', 'day']);
  });

  it('does not choose a disabled option on a click', async () => {
    const seen: string[] = [];
    render(<Profiles onChange={(v) => seen.push(v)} />);
    await userEvent.click(screen.getByRole('radio', { name: 'Position' }));
    expect(seen).toEqual([]);
  });
});

describe('Badge, Kpi and Notice', () => {
  it('gives a badge its tone, neutral by default', () => {
    render(
      <>
        <Badge>Synthetic</Badge>
        <Badge tone="up">Buy</Badge>
      </>,
    );
    expect(screen.getByText('Synthetic')).toHaveAttribute('data-tone', 'neutral');
    expect(screen.getByText('Buy')).toHaveAttribute('data-tone', 'up');
  });

  it('lists a key number as a term and its value, with the line under it', () => {
    render(
      <dl>
        <Kpi label="Return" value="12.5 %" sub="buy and hold 8.1 %" lead />
      </dl>,
    );
    expect(screen.getByRole('term')).toHaveTextContent('Return');
    expect(screen.getAllByRole('definition').map((d) => d.textContent)).toEqual([
      '12.5 %',
      'buy and hold 8.1 %',
    ]);
  });

  it('says Claude is off in one line, with the guide’s link', () => {
    render(<ClaudeOff to="explain this" />);
    expect(screen.getByText(/Claude is off, so it cannot explain this\./)).toBeInTheDocument();
    expect(screen.getByRole('link', { name: 'How to turn it on' })).toBeInTheDocument();
  });

  it('keeps the role it is given', () => {
    render(
      <Notice tone="error" role="alert">
        Not saved.
      </Notice>,
    );
    expect(screen.getByRole('alert')).toHaveAttribute('data-tone', 'error');
  });
});

describe('the shared components and axe', () => {
  afterEach(() => {
    delete document.documentElement.dataset['theme'];
  });

  it.each(['dark', 'light'] as const)('pass axe in the %s theme', async (theme) => {
    const { container } = render(<Gallery />);
    expect(await axeViolations(container, theme)).toEqual([]);
  });
});
