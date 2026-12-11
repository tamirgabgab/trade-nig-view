import { fireEvent, render, screen } from '@testing-library/react';

import { ODDS_DEFAULTS, sanitizeOddsKnobs } from './oddsView.ts';
import { ProbabilitySettingsFields } from './ProbabilitySettingsFields.tsx';

it('stores 99.9% as 0.999, within the server’s range (DT17, the code review)', () => {
  const edit = vi.fn();
  render(<ProbabilitySettingsFields odds={ODDS_DEFAULTS} edit={edit} />);
  const field = screen.getByLabelText(/Beats the constant with confidence/);
  fireEvent.change(field, { target: { value: '99.9' } });
  fireEvent.blur(field);
  expect(edit).toHaveBeenLastCalledWith({ beats_confidence: 0.999 });
  expect(sanitizeOddsKnobs({ beats_confidence: 0.999 }).beats_confidence).toBe(0.999);
});
