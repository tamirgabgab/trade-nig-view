import { describe, expect, it } from 'vitest';

import { DEFAULT_FORM, toRequest } from './plannerStore.ts';
import { sanitizePlanner } from './plannerSettings.ts';
import { PORTFOLIO_DEFAULTS } from './portfolioSettings.ts';
import { useSettingsStore } from './settingsStore.ts';
import {
  boughtBack,
  LOSS_DEFAULTS,
  LOSS_MODES,
  lossesSentence,
  lossMode,
  type LossRules,
  sanitizeLosses,
} from './taxSettings.ts';

describe('Settings › Tax: a year’s losses (RM0)', () => {
  it('names each preset, any other mix Custom, and no set-off at all Strict', () => {
    expect(lossMode(LOSS_MODES.strict)).toBe('strict');
    expect(lossMode(LOSS_MODES.law)).toBe('law');
    expect(lossMode(LOSS_MODES.lenient)).toBe('lenient');
    expect(lossMode({ ...LOSS_MODES.law, carry: false })).toBe('custom');
    expect(lossMode({ ...LOSS_MODES.lenient, set_off: false })).toBe('strict');
  });

  it('starts by the law, and a broken value falls back to it', () => {
    expect(sanitizePlanner({}).losses).toEqual(LOSS_DEFAULTS);
    expect(sanitizeLosses({ carry: false, funds: 'yes', other: 1 })).toEqual({
      ...LOSS_DEFAULTS,
      carry: false,
    });
  });

  it('settings saved before the credit was a choice keep their mode (ADR 0250)', () => {
    for (const mode of ['strict', 'law', 'lenient'] as const) {
      const saved: Partial<LossRules> = { ...LOSS_MODES[mode] };
      delete saved.pro_rata_credit;
      expect(lossMode(sanitizeLosses(saved))).toBe(mode);
    }
    expect(lossMode({ ...LOSS_MODES.law, pro_rata_credit: true })).toBe('custom');
  });

  it('a rule about the dividends’ tax changes no mode while no loss is set against them', () => {
    for (const rule of ['funds', 'pro_rata_credit'] as const) {
      const rules = { ...LOSS_MODES.strict, [rule]: true };
      expect(lossMode(rules)).toBe('strict');
      expect(boughtBack(PORTFOLIO_DEFAULTS, rules)).toBe('exclude');
    }
  });

  it('a loss bought back is as the mode has it until one is picked (RM2)', () => {
    const none = PORTFOLIO_DEFAULTS;
    expect(boughtBack(none, LOSS_MODES.law)).toBe('mark');
    expect(boughtBack(none, LOSS_MODES.strict)).toBe('exclude');
    expect(boughtBack(none, LOSS_MODES.lenient)).toBe('count');
    expect(boughtBack(none, { ...LOSS_MODES.law, carry: false })).toBe('mark');
    expect(boughtBack({ ...none, bought_back: 'count' }, LOSS_MODES.strict)).toBe('count');
  });

  it('says what the rules do', () => {
    expect(lossesSentence(LOSS_MODES.law)).toBe(
      "A year's losses are set against its gains, one from abroad first against gains and " +
        'dividends from abroad, then against its dividends taxed in Israel (their tax comes ' +
        'back), and the rest is carried forward only.',
    );
    expect(lossesSentence(LOSS_MODES.lenient)).toContain("Israeli funds' payouts");
    expect(lossesSentence(LOSS_MODES.strict)).toMatch(/the rest is not counted\.$/);
    expect(lossesSentence({ ...LOSS_MODES.law, pro_rata_credit: true })).toContain(
      '(their tax comes back, foreign tax credited only on what is left)',
    );
    expect(lossesSentence({ ...LOSS_MODES.strict, set_off: false })).toBe(
      'Every gain is taxed whole: no loss is counted.',
    );
  });

  it('a plan is sent with the rules of Settings, whenever it is taxed', () => {
    const planner = useSettingsStore.getState().planner;
    useSettingsStore.getState().set({ planner: { ...planner, losses: LOSS_MODES.strict } });
    const taxes = { ...DEFAULT_FORM.taxes, timing: 'yearly' as const };
    expect(toRequest({ ...DEFAULT_FORM, taxes }).taxes.losses).toEqual(LOSS_MODES.strict);
    // Withdraw follows them for a plan taxed once too.
    expect(toRequest(DEFAULT_FORM).taxes.losses).toEqual(LOSS_MODES.strict);
    useSettingsStore.getState().set({ planner });
  });
});
