import { render, screen } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { useState, type ComponentProps } from 'react';
import { describe, expect, it } from 'vitest';

import { tabPanel } from './tabPanel.ts';
import { Tabs } from './Tabs.tsx';

const TABS = [
  ['one', 'One'],
  ['two', 'Two'],
  ['three', 'Three'],
] as const;

type Tab = (typeof TABS)[number][0];

function Strip(props: Pick<ComponentProps<typeof Tabs<Tab>>, 'groups' | 'groupClassName'>) {
  const [tab, setTab] = useState<Tab>('one');
  return (
    <>
      <Tabs id="t" label="Things" tabs={TABS} value={tab} onChange={setTab} {...props} />
      <div {...tabPanel('t', tab)}>{tab}</div>
    </>
  );
}

describe('Tabs (UX9)', () => {
  it('is one Tab stop; the arrows, Home and End select and focus', async () => {
    const user = userEvent.setup();
    render(<Strip />);
    const tab = (name: string) => screen.getByRole('tab', { name });
    expect(tab('One')).toHaveAttribute('tabindex', '0');
    expect(tab('Two')).toHaveAttribute('tabindex', '-1');
    expect(tab('One')).toHaveAttribute('aria-controls', 't-panel');
    expect(screen.getByRole('tabpanel', { name: 'One' })).toHaveTextContent('one');
    await user.tab();
    expect(tab('One')).toHaveFocus();
    await user.keyboard('{ArrowRight}');
    expect(tab('Two')).toHaveFocus();
    expect(tab('Two')).toHaveAttribute('aria-selected', 'true');
    expect(screen.getByRole('tabpanel', { name: 'Two' })).toHaveTextContent('two');
    await user.keyboard('{End}');
    expect(tab('Three')).toHaveFocus();
    await user.keyboard('{ArrowRight}');
    expect(tab('One')).toHaveFocus();
    await user.keyboard('{ArrowLeft}');
    expect(tab('Three')).toHaveAttribute('aria-selected', 'true');
    await user.keyboard('{Home}');
    expect(tab('One')).toHaveAttribute('aria-selected', 'true');
  });

  it('draws a group’s name before its first tab, for the eye only (FL1)', async () => {
    const user = userEvent.setup();
    const { rerender } = render(<Strip groups={{ two: 'Group' }} />);
    const group = () => screen.getByText('Group');
    expect(group()).toHaveAttribute('aria-hidden', 'true');
    expect(group().nextElementSibling).toBe(screen.getByRole('tab', { name: 'Two' }));
    // One mark, not one a tab.
    expect(screen.getByRole('tablist').children).toHaveLength(4);
    expect(screen.getAllByRole('tab').map((t) => t.textContent)).toEqual(['One', 'Two', 'Three']);
    await user.tab();
    await user.keyboard('{ArrowRight}');
    expect(screen.getByRole('tab', { name: 'Two' })).toHaveFocus();
    await user.keyboard('{ArrowLeft}');
    expect(screen.getByRole('tab', { name: 'One' })).toHaveFocus();

    expect(group()).toHaveClass('group');
    rerender(<Strip groups={{ two: 'Group' }} groupClassName="heading" />);
    expect(group().className).toBe('heading');
  });
});
