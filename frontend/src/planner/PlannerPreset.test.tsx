import { render, screen } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { describe, expect, it, vi } from 'vitest';

import { savedKey } from '../store/plannerHomeStore.ts';
import { PlannerPreset } from './PlannerPreset.tsx';

describe('PlannerPreset', () => {
  it('asks before it deletes a saved table, naming it (V6-7)', async () => {
    const onDelete = vi.fn();
    const user = userEvent.setup();
    render(
      <PlannerPreset
        label="Purchase tax"
        preset={savedKey('Mine')}
        edited={false}
        builtIn={[]}
        saved={['Mine']}
        onPick={vi.fn()}
        onSave={vi.fn()}
        onDelete={onDelete}
      />,
    );
    await user.click(screen.getByRole('button', { name: 'Delete it' }));
    const ask = screen.getByRole('alertdialog', { name: 'Delete purchase tax table' });
    expect(ask).toHaveTextContent('“Mine”');
    await user.click(screen.getByRole('button', { name: 'Cancel' }));
    expect(onDelete).not.toHaveBeenCalled();
    await user.click(screen.getByRole('button', { name: 'Delete it' }));
    await user.click(screen.getByRole('button', { name: 'Delete table' }));
    expect(onDelete).toHaveBeenCalledWith('Mine');
    // The deleted table's button goes away: the focus goes to the table picker.
    expect(screen.getByRole('combobox')).toHaveFocus();
  });
});
