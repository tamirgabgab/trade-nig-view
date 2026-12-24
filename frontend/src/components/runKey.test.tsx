import { render, screen } from '@testing-library/react';
import userEvent from '@testing-library/user-event';

import { isRunKey } from './runKey.ts';

it('is Ctrl+Enter or ⌘+Enter in a field, not in a dialog or a field that took it (UI1)', async () => {
  const user = userEvent.setup();
  const run = vi.fn();
  render(
    <section
      onKeyDown={(event) => {
        if (isRunKey(event)) run();
      }}
    >
      <input aria-label="Amount" />
      <input
        aria-label="Run name"
        onKeyDown={(event) => {
          if (event.key === 'Enter') event.preventDefault();
        }}
      />
      <div role="dialog" aria-label="Fill">
        <button type="button">Fill the plan</button>
      </div>
    </section>,
  );
  await user.type(screen.getByLabelText('Amount'), '1{Enter}');
  await user.type(screen.getByLabelText('Run name'), 'a{Control>}{Enter}{/Control}');
  screen.getByRole('button', { name: 'Fill the plan' }).focus();
  await user.keyboard('{Control>}{Enter}{/Control}');
  expect(run).not.toHaveBeenCalled();
  await user.type(screen.getByLabelText('Amount'), '{Control>}{Enter}{/Control}');
  await user.type(screen.getByLabelText('Amount'), '{Meta>}{Enter}{/Meta}');
  expect(run).toHaveBeenCalledTimes(2);
});
