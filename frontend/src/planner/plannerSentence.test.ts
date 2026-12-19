import { describe, expect, it } from 'vitest';

import type {
  EquityPlan,
  EquityWorlds,
  HomeResult,
  MarketResult,
  ScenarioResult,
  SimulationResult,
  StudyResult,
  WithdrawManyResult,
  WithdrawResult,
} from '../api/planner.ts';
import { SCENARIO_RESULT, SIMULATION_RESULT, STUDY_RESULT } from '../test/plannerCompareBody.ts';
import { HOME_RESULT } from '../test/plannerHomeBody.ts';
import { WITHDRAW_MANY_RESULT, WITHDRAW_RESULT } from '../test/plannerWithdrawBody.ts';
import { percent, shekels, signedShekels } from './plannerFormat.ts';
import {
  equityStory,
  equityWorldsStory,
  homeStory,
  marketStory,
  scenarioStory,
  simulationStory,
  studyStory,
  withdrawManyStory,
  withdrawStory,
} from './plannerSentence.ts';

const NAMES: [string, string] = ['Apartment', 'Market'];

describe("each Planner result's sentence (UT7)", () => {
  it('Market: the net value real and nominal, what went in and the yearly return', () => {
    const summary = { net_value: 432_671.45, net_value_real: 301_000, deposited: 188_500 };
    const result = {
      summary: { ...summary, xirr_net: 0.0712 },
      path: [{ date: '2025-01-02' }],
    } as unknown as MarketResult;
    expect(marketStory(result)).toBe(
      `Sold on 02/01/2025, the deposits leave ${shekels(301_000)} real (${shekels(432_671.45)}) ` +
        `after fees and tax, from ${shekels(188_500)} put in: ${percent(0.0712)} a year, net.`,
    );
  });

  it('the apartment: its net worth at the sale and the return on the cash', () => {
    const result = HOME_RESULT as unknown as HomeResult;
    const s = result.summary;
    const text = homeStory(result);
    expect(text).toContain(`${shekels(s.net_worth_real)} real (${shekels(s.net_worth)})`);
    expect(text).toContain(`${percent(s.xirr)} a year on the cash put in`);
  });

  it('Compare: the option ahead and by how much, and the share of starts and worlds won', () => {
    const run = SCENARIO_RESULT as unknown as ScenarioResult;
    const ahead = run.difference_real >= 0 ? 'Apartment' : 'Market';
    const text = scenarioStory(run, NAMES);
    expect(text).toContain(`${ahead} ends ${shekels(Math.abs(run.difference_real))} real`);
    expect(text).toContain(`from the same ${shekels(run.spent)} put in by each`);
    const study = STUDY_RESULT as unknown as StudyResult;
    expect(studyStory(study, NAMES)).toContain(
      `in ${percent(study.summary.p_win)} of them; the median gap, apartment less market, is ` +
        `${signedShekels(study.summary.median_difference_real)} real`,
    );
    const sim = SIMULATION_RESULT as unknown as SimulationResult;
    expect(simulationStory(sim, NAMES)).toContain(
      `In ${String(sim.runs)} worlds, Apartment ended above market in ${percent(sim.p_win)}`,
    );
  });

  it('Withdraw: how long the money lasted and what is left, or the day it ran out', () => {
    const result = WITHDRAW_RESULT as unknown as WithdrawResult;
    const s = result.summary;
    const text = withdrawStory(result, true);
    expect(text).toMatch(/ a month, net, (lasted all|ran out on)/);
    if (s.depleted_month === null) {
      expect(text).toContain(`${shekels(s.balance_real)} real (${shekels(s.balance)}) is left`);
    }
    const ended = {
      ...result,
      summary: { ...s, depleted_month: 30, depleted_on: '2012-06-30', months_paid: 29 },
    } as WithdrawResult;
    expect(withdrawStory(ended, true)).toContain('ran out on 30/06/2012: 29 months of the');
  });

  it('Withdraw over many starts: the share that lasted and the median left', () => {
    const result = WITHDRAW_MANY_RESULT as unknown as WithdrawManyResult;
    const text = withdrawManyStory(result, 0.97, result.start_worth / 2);
    expect(text).toContain(`in ${percent(0.97)} of them`);
    expect(text).toContain(`${shekels(result.start_worth / 2)} real, ${percent(0.5)} of the start`);
  });

  it('Equity: the lots net of tax against the index, and diversify against hold', () => {
    const plan = {
      index_symbol: 'SPY',
      summary: {
        net: 120_000,
        tax: 30_000,
        contributed: 50_000,
        refunded: 2_000,
        index_net: 90_000,
      },
    } as unknown as EquityPlan;
    expect(equityStory(plan, 'ESPP')).toBe(
      `The ESPP lots are worth ${shekels(120_000)} after ${shekels(30_000)} of tax, from ` +
        `${shekels(48_000)} put in; the same shekels in SPY would be ${shekels(90_000)}.`,
    );
    expect(equityStory(plan, 'RSU')).not.toContain('put in');
    const way = (median: number) => ({ stats: { median }, stats_real: { median: median / 2 } });
    const worlds = {
      mode: 'history',
      years: [1, 2, 3],
      count: 40,
      won: 0.6,
      won_real: 0.55,
      hold: way(100_000),
      diversify: way(140_000),
    } as unknown as EquityWorlds;
    expect(equityWorldsStory(worlds, true)).toBe(
      `After 3 years, diversifying ended above holding in ${percent(0.55)} of 40 starts: a ` +
        `median ${shekels(70_000)} against ${shekels(50_000)}, real.`,
    );
  });
});
