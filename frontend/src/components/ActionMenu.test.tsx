import { render, screen } from '@testing-library/react';

import { ActionMenu } from './ActionMenu.tsx';

const noop = () => undefined;

describe('ActionMenu', () => {
  it('keeps a column for the tick on every row of a menu with a toggle, ticked when on (ER7)', () => {
    render(
      <ActionMenu
        label="Snapshot"
        onClose={noop}
        items={[
          { label: 'Download PNG', onSelect: noop },
          { label: 'With the background', checked: false, onSelect: noop },
          { label: 'Logarithmic scale', checked: true, onSelect: noop },
        ]}
      />,
    );
    const slots = [
      screen.getByRole('menuitem', { name: 'Download PNG' }),
      screen.getByRole('menuitemcheckbox', { name: 'With the background' }),
      screen.getByRole('menuitemcheckbox', { name: 'Logarithmic scale' }),
    ].map((row) => row.firstElementChild);
    for (const slot of slots) expect(slot).toHaveAttribute('aria-hidden', 'true');
    expect(slots.map((slot) => slot?.querySelector('svg') != null)).toEqual([false, false, true]);
  });

  it('keeps the column for a choice of several too, and none in a menu of actions only', () => {
    const { unmount } = render(
      <ActionMenu
        label="Chart type"
        onClose={noop}
        items={[
          { label: 'Candles', radio: true, checked: true, onSelect: noop },
          { label: 'Bars', radio: true, checked: false, onSelect: noop },
        ]}
      />,
    );
    const bars = screen.getByRole('menuitemradio', { name: 'Bars' }).firstElementChild;
    expect(bars).toHaveAttribute('aria-hidden', 'true');
    expect(bars).toBeEmptyDOMElement();
    unmount();

    render(
      <ActionMenu label="Actions" onClose={noop} items={[{ label: 'Copy', onSelect: noop }]} />,
    );
    expect(screen.getByRole('menuitem', { name: 'Copy' }).firstElementChild).toHaveTextContent(
      'Copy',
    );
  });
});
