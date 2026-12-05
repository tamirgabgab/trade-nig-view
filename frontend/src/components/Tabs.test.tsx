import { render, screen } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { useState } from 'react';
import { describe, expect, it } from 'vitest';

import { tabPanel } from './tabPanel.ts';
import { Tabs } from './Tabs.tsx';

const TABS = [
  ['one', 'One'],
  ['two', 'Two'],
  ['three', 'Three'],
] as const;

function Strip() {
  const [tab, setTab] = useState<(typeof TABS)[number][0]>('one');
  return (
    <>
      <Tabs id="t" label="Things" tabs={TABS} value={tab} onChange={setTab} />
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
});
