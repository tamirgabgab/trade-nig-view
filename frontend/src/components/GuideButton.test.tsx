import { screen } from '@testing-library/react';
import userEvent from '@testing-library/user-event';

import { useUiStore } from '../store/uiStore.ts';
import { renderWithQuery } from '../test/render.tsx';
import { ModalShell } from './ModalShell.tsx';

afterEach(() => {
  useUiStore.setState(useUiStore.getInitialState());
});

it("a dialog's ? closes it and opens the guide at its section, past which the focus starts", async () => {
  const user = userEvent.setup();
  const onClose = vi.fn();
  renderWithQuery(
    <ModalShell title="Layouts" guide="guide-chart#layouts" onClose={onClose}>
      <input aria-label="Name" />
    </ModalShell>,
  );
  // The focus starts past the header's ?, on the first control after it (as before the ?).
  expect(screen.getByRole('button', { name: 'Close' })).toHaveFocus();

  await user.click(screen.getByRole('button', { name: 'Open its guide section' }));
  expect(onClose).toHaveBeenCalledOnce();
  expect(useUiStore.getState().learnFor).toBe('page:guide-chart#layouts');
});
