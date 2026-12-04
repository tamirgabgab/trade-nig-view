import { render, screen } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { useState } from 'react';

import { axeViolations } from '../test/axe.ts';
import { Badge } from './Badge.tsx';
import { Button } from './Button.tsx';
import { ClaudeOff } from './ClaudeOff.tsx';
import { Kpi } from './Kpi.tsx';
import { SegmentedControl } from './SegmentedControl.tsx';

const PROFILES = [
  { value: 'day', label: 'Day' },
  { value: 'swing', label: 'Swing' },
  { value: 'position', label: 'Position' },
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

  it('moves with the arrows, round the ends, and with Home and End', async () => {
    const user = userEvent.setup();
    const seen: string[] = [];
    render(<Profiles onChange={(v) => seen.push(v)} />);
    await user.click(screen.getByRole('radio', { name: 'Swing' }));
    await user.keyboard('{ArrowRight}');
    expect(screen.getByRole('radio', { name: 'Position' })).toBeChecked();
    expect(screen.getByRole('radio', { name: 'Position' })).toHaveFocus();
    await user.keyboard('{End}{ArrowRight}'); // round to the first
    expect(screen.getByRole('radio', { name: 'Day' })).toBeChecked();
    await user.keyboard('{ArrowLeft}{Home}');
    expect(seen).toEqual(['position', 'long_term', 'day', 'long_term', 'day']);
  });

  it('with manual, moves the focus only: Enter or Space chooses', async () => {
    const user = userEvent.setup();
    const onChange = vi.fn();
    render(
      <SegmentedControl
        label="Profile"
        options={PROFILES}
        value="swing"
        onChange={onChange}
        manual
      />,
    );
    await user.tab();
    await user.keyboard('{ArrowRight}{ArrowRight}');
    expect(screen.getByRole('radio', { name: 'Long-term' })).toHaveFocus();
    expect(onChange).not.toHaveBeenCalled();
    await user.keyboard('{Enter}');
    expect(onChange).toHaveBeenCalledWith('long_term');
  });

  it('with no option chosen, goes forward to the first and back to the last', async () => {
    const user = userEvent.setup();
    const onChange = vi.fn();
    render(
      <SegmentedControl
        label="Profile"
        options={PROFILES}
        value={'none' as Profile}
        onChange={onChange}
      />,
    );
    await user.tab();
    await user.keyboard('{ArrowLeft}');
    await user.keyboard('{ArrowRight}');
    expect(onChange.mock.calls).toEqual([['long_term'], ['day']]);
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
