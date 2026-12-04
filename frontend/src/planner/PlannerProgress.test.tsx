import { render, screen } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { PlannerProgress } from './PlannerProgress.tsx';

describe('PlannerProgress', () => {
  it('shows the share done, the time left once known, and stops the run', async () => {
    const onCancel = vi.fn();
    const { rerender } = render(
      <PlannerProgress label="Simulate" progress={null} onCancel={onCancel} />,
    );
    expect(screen.getByRole('status')).toHaveTextContent('0% · starting…');
    rerender(
      <PlannerProgress
        label="Simulate"
        progress={{ donePct: 42.7, leftSeconds: 7.6 }}
        onCancel={onCancel}
      />,
    );
    expect(screen.getByRole('progressbar', { name: 'Simulate progress' })).toHaveAttribute(
      'value',
      '42',
    );
    expect(screen.getByRole('status')).toHaveTextContent('42% · about 8 s left');
    await userEvent.setup().click(screen.getByRole('button', { name: 'Cancel' }));
    expect(onCancel).toHaveBeenCalledOnce();
  });
});
