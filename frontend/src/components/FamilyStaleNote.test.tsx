import { render, screen } from '@testing-library/react';
import { beforeEach, describe, expect, it } from 'vitest';

import { familyFrom } from '../api/calc.ts';
import { CALCULATIONS_DEFAULTS } from '../store/calcSettings.ts';
import { QUANT_DEFAULTS } from '../store/quantSettings.ts';
import { useSettingsStore } from '../store/settingsStore.ts';
import { FamilyStaleNote } from './FamilyStaleNote.tsx';

const RAN = familyFrom(QUANT_DEFAULTS, CALCULATIONS_DEFAULTS);

describe('FamilyStaleNote (QB9 review)', () => {
  beforeEach(() => {
    useSettingsStore.setState({ quant: QUANT_DEFAULTS, calculations: CALCULATIONS_DEFAULTS });
  });

  it('says nothing while the settings are the ones the tests ran with', () => {
    render(<FamilyStaleNote params={RAN} />);
    expect(screen.queryByRole('note')).toBeNull();
  });

  it('marks the tests once Settings › Quant moved', () => {
    useSettingsStore.setState({ quant: { ...QUANT_DEFAULTS, fdr_q: 0.05 } });
    render(<FamilyStaleNote params={RAN} />);
    expect(screen.getByRole('note')).toHaveTextContent('Other settings');
  });
});
