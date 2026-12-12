import { render, screen } from '@testing-library/react';

import { TagPicker } from './TagPicker.tsx';

const noop = () => undefined;

it('says where to add tags only once they are read and a group is empty', () => {
  const { rerender } = render(
    <TagPicker tags={[]} ready={false} value={[]} onChange={noop} label="Decision tags" />,
  );
  expect(screen.queryByText(/none yet/)).toBeNull(); // loading or failed: not "none"
  rerender(<TagPicker tags={[]} ready value={[]} onChange={noop} label="Decision tags" />);
  expect(screen.getAllByText(/none yet/)).toHaveLength(3);
});
