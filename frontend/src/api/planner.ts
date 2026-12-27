import { type JobWatch, runJob } from './jobs.ts';
import { apiDelete, apiGet, apiPost, apiPut, isRecord, type Schemas } from './client.ts';

/** POST /api/planner/market: the body (snake_case, as the backend declares it). */
export type MarketRequest = Schemas['MarketRequest'];
/** The market account's result: summary, a row per deposit, the value path. */
export type MarketResult = Schemas['MarketResponse'];
export type DepositRuleIn = Schemas['DepositRuleIn'];
export type DepositRuleResult = Schemas['DepositRuleOut'];
export type AssetDepth = Schemas['AssetDepth'];
export type DepositRow = Schemas['DepositOut'];
export type MarketSummary = Schemas['Summary'];
export type TaxYearRow = Schemas['TaxYearOut'];

const SUMMARY_NUMBERS = [
  'deposited',
  'value',
  'proceeds',
  'gross_gain',
  'taxable_gain',
  'tax',
  'net_value',
  'net_gain',
  'deposit_fees',
  'commissions',
  'account_fees',
  'dividend_tax',
  'net_value_real',
  'inflation_yearly',
] as const satisfies readonly (keyof MarketSummary)[];

/** Checks the shape the page relies on (the lists and every summary number). */
export function parseMarket(body: unknown): MarketResult {
  if (!isRecord(body)) throw new Error('Unexpected /api/planner/market response');
  const { summary, deposits, assets, path, warnings, assumptions } = body;
  if (
    !isRecord(summary) ||
    !Array.isArray(deposits) ||
    !Array.isArray(assets) ||
    !Array.isArray(path) ||
    !Array.isArray(warnings) ||
    !Array.isArray(assumptions)
  ) {
    throw new Error('Unexpected /api/planner/market response');
  }
  for (const key of SUMMARY_NUMBERS) {
    if (typeof summary[key] !== 'number' || !Number.isFinite(summary[key])) {
      throw new Error(`Expected a finite number for ${key}`);
    }
  }
  // The lists and the summary were checked above; the rest follows the generated schema.
  return body as unknown as MarketResult;
}

export function parseDepths(body: unknown): AssetDepth[] {
  if (!Array.isArray(body) || !body.every(isRecord)) {
    throw new Error('Unexpected /api/planner/assets response');
  }
  return body as unknown as AssetDepth[];
}

export const runMarket = (request: MarketRequest) =>
  apiPost('/planner/market', request, parseMarket);

/** POST /api/planner/market/goal: what reaches a net goal in the same plan (CR3). */
export type GoalRequest = Schemas['GoalRequest'];
export type GoalResult = Schemas['GoalResponse'];

export function parseGoal(body: unknown): GoalResult {
  if (!isRecord(body) || !isRecord(body['one_off']) || !('reached' in body)) {
    throw new Error('Unexpected /api/planner/market/goal response');
  }
  return body as unknown as GoalResult;
}

export const fetchGoal = (request: GoalRequest) =>
  apiPost('/planner/market/goal', request, parseGoal);

export const assetDepths = (assets: MarketRequest['assets']) =>
  apiPost('/planner/assets', { assets }, parseDepths);

/** POST /api/planner/home: an apartment bought with a mortgage and sold on one day. */
export type HomeRequest = Schemas['HomeRequest'];
export type HomeResult = Schemas['HomeResponse'];
export type HomeSummary = Schemas['HomeSummary'];
export type TaxPresets = Schemas['TaxPresets'];
/** One slice of a tax table: the rate up to a bound (null: no bound). */
export type TaxBracket = Schemas['BracketIn'];
export type BettermentSpec = Schemas['BettermentIn'];

/** Checks the shape the page relies on (the lists and the summary's numbers). */
export function parseHome(body: unknown): HomeResult {
  if (!isRecord(body)) throw new Error('Unexpected /api/planner/home response');
  const { summary, tracks, schedule, path, stress, warnings, assumptions } = body;
  if (
    !isRecord(summary) ||
    !Array.isArray(tracks) ||
    !Array.isArray(stress) ||
    !Array.isArray(schedule) ||
    !Array.isArray(path) ||
    !Array.isArray(warnings) ||
    !Array.isArray(assumptions)
  ) {
    throw new Error('Unexpected /api/planner/home response');
  }
  for (const [key, value] of Object.entries(summary)) {
    // Only the two returns may be null (no rate solves the flows).
    if (typeof value !== 'number' && !(value === null && key.startsWith('xirr'))) {
      throw new Error(`Expected a number for ${key}`);
    }
  }
  return body as unknown as HomeResult;
}

export function parseTaxPresets(body: unknown): TaxPresets {
  if (!isRecord(body) || !Array.isArray(body['purchase']) || !Array.isArray(body['betterment'])) {
    throw new Error('Unexpected /api/planner/tax-presets response');
  }
  return body as unknown as TaxPresets;
}

export const runHome = (request: HomeRequest) => apiPost('/planner/home', request, parseHome);

export const taxPresets = () => apiGet('/planner/tax-presets', parseTaxPresets);

/** POST /api/planner/run and /api/planner/study: two options on the same money. */
export type ScenarioRequest = Schemas['ScenarioRequest'];
export type StudyRequest = Schemas['StudyRequest'];
export type ScenarioResult = Schemas['RunResponse'];
export type StudyResult = Schemas['StudyResponse'];

/** Checks the shape the page relies on (both options, the lists, what the answer rests on). */
export function parseScenario(body: unknown): ScenarioResult {
  if (
    !isRecord(body) ||
    !isRecord(body['x']) ||
    !isRecord(body['y']) ||
    !isRecord(body['breakeven']) ||
    !isRecord(body['average']) ||
    !Array.isArray(body['average']['points']) ||
    !Array.isArray(body['sensitivity']) ||
    !isRecord(body['lead']) ||
    !isRecord(body['liquidity']) ||
    !isRecord(body['liquidity']['x']) ||
    !isRecord(body['liquidity']['y']) ||
    !isRecord(body['paths']) ||
    !Array.isArray(body['paths']['x']) ||
    !Array.isArray(body['paths']['y']) ||
    !Array.isArray(body['warnings']) ||
    !Array.isArray(body['assumptions']) ||
    typeof body['difference'] !== 'number'
  ) {
    throw new Error('Unexpected /api/planner/run response');
  }
  return body as unknown as ScenarioResult;
}

export function parseStudy(body: unknown): StudyResult {
  if (
    !isRecord(body) ||
    !isRecord(body['summary']) ||
    !isRecord(body['win_map']) ||
    !Array.isArray(body['win_map']['rows']) ||
    !Array.isArray(body['windows']) ||
    !Array.isArray(body['warnings']) ||
    !Array.isArray(body['assumptions'])
  ) {
    throw new Error('Unexpected /api/planner/study response');
  }
  return body as unknown as StudyResult;
}

export const runScenario = (request: ScenarioRequest) =>
  apiPost('/planner/run', request, parseScenario);

export const studyScenario = (request: StudyRequest) =>
  apiPost('/planner/study', request, parseStudy);

/** POST /api/planner/rates-path: a rate and inflation scenario's path beside history's. */
export type RatesPoint = Schemas['RatesPoint'];

export function parseRatesPath(body: unknown): RatesPoint[] {
  const ok =
    Array.isArray(body) &&
    body.every(
      (p) =>
        isRecord(p) &&
        typeof p['date'] === 'string' &&
        typeof p['rate_pct'] === 'number' &&
        typeof p['cpi'] === 'number',
    );
  if (!ok) throw new Error('Unexpected /api/planner/rates-path response');
  return body as RatesPoint[];
}

export const ratesPath = (request: Schemas['RatesPathRequest']) =>
  apiPost('/planner/rates-path', request, parseRatesPath);

/** POST /api/planner/simulate: the scenario over many simulated worlds. */
export type SimulateRequest = Schemas['SimulateRequest'];
export type SimulationResult = Schemas['SimulateResponse'];
export type OptionRisk = Schemas['OptionRisk'];

/** Checks the shape the page relies on (both options and the samples of every measure). */
export function parseSimulation(body: unknown): SimulationResult {
  const samples = isRecord(body) ? body['samples'] : null;
  if (
    !isRecord(body) ||
    !isRecord(body['x']) ||
    !isRecord(body['y']) ||
    !isRecord(samples) ||
    !Object.values(samples).every(Array.isArray) ||
    !Array.isArray(body['split']) ||
    !Array.isArray(body['warnings']) ||
    !Array.isArray(body['assumptions'])
  ) {
    throw new Error('Unexpected /api/planner/simulate response');
  }
  return body as unknown as SimulationResult;
}

/** In the background with its progress and Cancel; below Settings › Planner's threshold of
 *  worlds (`background` false, DEF8), in the request itself. */
export const simulateScenario = (request: SimulateRequest, watch?: JobWatch, background = true) =>
  background
    ? runJob('/planner/simulate/job', request, '/planner/simulate/jobs', parseSimulation, watch)
    : apiPost('/planner/simulate', request, parseSimulation);

/** POST /api/planner/simulate/world and /api/planner/study/window: one clicked world's or start's
 *  net worth along the plan (TY8). */
export type PathResult = Schemas['PathOut'];
export type FanResult = Schemas['FanOut'];
export type WaterfallStep = Schemas['WaterfallStep'];

export function parsePath(body: unknown): PathResult {
  if (
    !isRecord(body) ||
    !isRecord(body['paths']) ||
    !Array.isArray(body['paths']['x']) ||
    !Array.isArray(body['paths']['y']) ||
    !Array.isArray(body['wealth'])
  ) {
    throw new Error('Unexpected /api/planner world or window response');
  }
  return body as unknown as PathResult;
}

export const simulateWorld = (request: Schemas['WorldRequest']) =>
  apiPost('/planner/simulate/world', request, parsePath);

export const studyWindow = (request: Schemas['WindowRequest']) =>
  apiPost('/planner/study/window', request, parsePath);

/** POST /api/planner/map/job: the pair's difference over appreciation × market return (TY9), in
 *  the background with its progress and Cancel. */
export type BreakevenMap = Schemas['BreakevenMapOut'];

export function parseBreakevenMap(body: unknown): BreakevenMap {
  if (
    !isRecord(body) ||
    !Array.isArray(body['cells']) ||
    !Array.isArray(body['line']) ||
    !Array.isArray(body['appreciations']) ||
    !Array.isArray(body['market_returns'])
  ) {
    throw new Error('Unexpected /api/planner/map response');
  }
  return body as unknown as BreakevenMap;
}

export const breakevenMap = (request: ScenarioRequest, watch?: JobWatch) =>
  runJob('/planner/map/job', request, '/planner/map/jobs', parseBreakevenMap, watch);

/** POST /api/planner/constant: the pair at constant rates, along one of its inputs (CR2). */
export type ConstantRequest = Schemas['ConstantRequest'];
export type ConstantResult = Schemas['ConstantOut'];

export function parseConstant(body: unknown): ConstantResult {
  if (
    !isRecord(body) ||
    !Array.isArray(body['axes']) ||
    !Array.isArray(body['parts']) ||
    !Array.isArray(body['curve']) ||
    !Array.isArray(body['ranges'])
  ) {
    throw new Error('Unexpected /api/planner/constant response');
  }
  return body as unknown as ConstantResult;
}

export const fetchConstant = (request: ConstantRequest) =>
  apiPost('/planner/constant', request, parseConstant);

/** POST /api/planner/withdraw: a starting capital, a withdrawal rule, and what is left. */
export type WithdrawRequest = Schemas['WithdrawRequest'];
export type WithdrawResult = Schemas['WithdrawResponse'];
export type WithdrawSummary = Schemas['WithdrawSummary'];
export type WithdrawRow = Schemas['WithdrawRow'];

/** Checks the shape the tab relies on (the rows, and every number of the three summaries). */
export function parseWithdraw(body: unknown): WithdrawResult {
  if (
    !isRecord(body) ||
    !Array.isArray(body['rows']) ||
    !Array.isArray(body['warnings']) ||
    !Array.isArray(body['assumptions'])
  ) {
    throw new Error('Unexpected /api/planner/withdraw response');
  }
  for (const part of ['summary', 'floor', 'ceiling']) {
    const summary = body[part];
    // From a Market plan's lots the tax is known: the two bounds are null.
    if (summary === null && part !== 'summary') continue;
    if (!isRecord(summary)) throw new Error('Unexpected /api/planner/withdraw response');
    for (const key of ['balance', 'taken', 'tax', 'liquidation', 'lowest_net_real']) {
      if (typeof summary[key] !== 'number') throw new Error(`Expected a number for ${key}`);
    }
  }
  return body as unknown as WithdrawResult;
}

export const runWithdraw = (request: WithdrawRequest) =>
  apiPost('/planner/withdraw', request, parseWithdraw);

export type WithdrawManyRequest = Schemas['ManyRequest'];
export type WithdrawSimulateRequest = Schemas['WithdrawSimulateRequest'];
export type WithdrawManyResult = Schemas['WithdrawManyResponse'];
export type WithdrawRealization = Schemas['RealizationOut'];
export type WithdrawBound = Schemas['BoundOut'];
export type WithdrawRetireRequest = Schemas['RetireRequest'];
export type WithdrawVehicle = Schemas['VehicleManyOut'];
export type WithdrawTargets = Schemas['TargetsOut'];
export type WithdrawDrawn = Schemas['DrawnOut'];

/** Checks the shape the report relies on: its lists, and the three bounds. */
function parseWithdrawMany(body: unknown): WithdrawManyResult {
  const lists = ['realizations', 'bounds', 'survival', 'income', 'warnings', 'assumptions'];
  if (!isRecord(body) || lists.some((key) => !Array.isArray(body[key]))) {
    throw new Error('Unexpected /api/planner/withdraw study response');
  }
  // Three bounds, or none when the tax is known lot by lot (both phases, M6).
  const bounds = (body['bounds'] as unknown[]).length;
  if ((bounds !== 3 && bounds !== 0) || typeof body['start_worth'] !== 'number') {
    throw new Error('Unexpected /api/planner/withdraw study response');
  }
  return body as unknown as WithdrawManyResult;
}

/** TY6's crises, each with why a plan cannot play it: a list, or the request failed. */
function parseCrises(body: unknown): Schemas['CrisisOut'][] {
  if (!Array.isArray(body) || !body.every((c) => isRecord(c) && typeof c['id'] === 'string')) {
    throw new Error('Unexpected crises response');
  }
  return body as Schemas['CrisisOut'][];
}

export const simulateCrises = (request: SimulateRequest) =>
  apiPost('/planner/simulate/crises', request, parseCrises);

export const withdrawCrises = (request: WithdrawSimulateRequest) =>
  apiPost('/planner/withdraw/simulate/crises', request, parseCrises);

export const runWithdrawStudy = (request: WithdrawManyRequest) =>
  apiPost('/planner/withdraw/study', request, parseWithdrawMany);

export const runWithdrawSimulate = (request: WithdrawSimulateRequest) =>
  apiPost('/planner/withdraw/simulate', request, parseWithdrawMany);

/**
 * Both phases of a plan, the Market tab's deposits then the withdrawals, on every start: a
 * background run with its progress (seconds long).
 */
export const runWithdrawRetireStudy = (request: WithdrawRetireRequest, watch?: JobWatch) =>
  runJob(
    '/planner/withdraw/retire/study/job',
    request,
    '/planner/withdraw/jobs',
    parseWithdrawMany,
    watch,
  );

/** Both phases of a plan on simulated worlds, in the background (below Settings' threshold of
 *  worlds, in the request, as `simulateScenario`). */
export const runWithdrawRetireSimulate = (
  request: WithdrawRetireRequest,
  watch?: JobWatch,
  background = true,
) =>
  background
    ? runJob(
        '/planner/withdraw/retire/simulate/job',
        request,
        '/planner/withdraw/jobs',
        parseWithdrawMany,
        watch,
      )
    : apiPost('/planner/withdraw/retire/simulate', request, parseWithdrawMany);

/** One withdrawal plan on every way of drawing the worlds, side by side (TY11). */
export type ModelRiskRequest = Schemas['ModelRiskRequest'];
export type ModelRisk = Schemas['ModelRiskResponse'];
export type ModelRiskRow = Schemas['ModelRiskRow'];

function parseModelRisk(body: unknown): ModelRisk {
  if (!isRecord(body) || !Array.isArray(body['rows']) || !isRecord(body['spread'])) {
    throw new Error('Unexpected /api/planner/withdraw/model-risk response');
  }
  return body as unknown as ModelRisk;
}

/** Model risk in the background: each method a run of its own (seconds each). */
export const runModelRisk = (request: ModelRiskRequest, watch?: JobWatch) =>
  runJob(
    '/planner/withdraw/model-risk/job',
    request,
    '/planner/withdraw/model-risk/jobs',
    parseModelRisk,
    watch,
  );

/** A withdrawal plan saved to track against its actual balances (TY10). */
export type TrackedPlan = Schemas['TrackedPlan'];
export type TrackedSummary = Schemas['TrackedSummary'];
export type TrackedEntry = Schemas['TrackedEntry'];
export type TrackedToday = Schemas['FromToday'];

/** The tracked plans and each one's document; today's run has a key of its own, by revision. */
export const TRACKED_KEY = ['planner', 'tracked'];

const trackedPath = (name: string) => `/planner/tracked/${encodeURIComponent(name)}`;

function parseTracked(body: unknown): TrackedPlan {
  if (
    !isRecord(body) ||
    !Array.isArray(body['days']) ||
    !Array.isArray(body['balances']) ||
    !isRecord(body['bands'])
  ) {
    throw new Error('Unexpected tracked plan response');
  }
  return body as unknown as TrackedPlan;
}

export const listTracked = () =>
  apiGet('/planner/tracked', (body) => {
    if (!isRecord(body) || !Array.isArray(body['plans'])) {
      throw new Error('Unexpected tracked plans response');
    }
    return body['plans'] as TrackedSummary[];
  });

export const getTracked = (name: string) => apiGet(trackedPath(name), parseTracked);

/** Simulate the plan and save it with its fan; a name taken is a 409. */
export const trackPlan = (name: string, plan: WithdrawSimulateRequest) =>
  apiPost(trackedPath(name), { plan }, parseTracked);

export const deleteTracked = (plan: TrackedPlan) =>
  apiDelete(trackedPath(plan.name), plan.revision);

export const putTrackedBalance = (
  plan: TrackedPlan,
  month: number,
  balance: number,
  source: TrackedEntry['source'],
) =>
  apiPut(
    `${trackedPath(plan.name)}/balances/${String(month)}`,
    { revision: plan.revision, balance, source },
    parseTracked,
  );

export const deleteTrackedBalance = (plan: TrackedPlan, month: number) =>
  apiDelete(`${trackedPath(plan.name)}/balances/${String(month)}`, plan.revision);

/** The plan again from the last month put down: seconds for a long plan. */
export const trackedToday = (name: string) =>
  apiPost(`${trackedPath(name)}/today`, {}, (body) => {
    if (!isRecord(body) || typeof body['survival_now'] !== 'number') {
      throw new Error('Unexpected tracked plan response');
    }
    return body as unknown as TrackedToday;
  });

/** POST /api/planner/income-tax (ES2): an employee's year through ES1's engine. */
export type IncomeTaxRequest = Schemas['IncomeTaxRequest'];
export type IncomeTax = Schemas['IncomeTaxResponse'];

const INCOME_TAX_NUMBERS = [
  'income',
  'surtax',
  'insurance',
  'total',
  'net',
  'marginal',
] as const satisfies readonly (keyof IncomeTax)[];

export function parseIncomeTax(body: unknown): IncomeTax {
  if (!isRecord(body) || typeof body['verified'] !== 'boolean') {
    throw new Error('Unexpected /api/planner/income-tax response');
  }
  for (const key of INCOME_TAX_NUMBERS) {
    if (typeof body[key] !== 'number' || !Number.isFinite(body[key])) {
      throw new Error(`Expected a finite number for ${key}`);
    }
  }
  // The numbers were checked above; the rest follows the generated schema.
  return body as unknown as IncomeTax;
}

export const fetchIncomeTax = (request: IncomeTaxRequest) =>
  apiPost('/planner/income-tax', request, parseIncomeTax);

/** POST /api/planner/equity-plan (ES3 and ES4, ADRs 0113 and 0114): the ESPP's, the RSU's or both
 *  plans' lots over history. */
export type EquityPlanRequest = Schemas['EquityPlanRequest'];
export type EquityPlan = Schemas['EquityPlanResponse'];
export type EquityLot = Schemas['EquityLotOut'];
export type EquityYear = Schemas['EquityYearOut'];
export type EquityRule = Schemas['EquityRuleOut'];

const EQUITY_SUMMARY_NUMBERS = [
  'contributed',
  'refunded',
  'spent',
  'unvested',
  'proceeds',
  'tax',
  'unsold_value',
  'unsold_tax',
  'net',
  'gain',
  'index_net',
  'index_gain',
] as const satisfies readonly (keyof EquityPlan['summary'])[];

/** Checks the shape the tab relies on (the lists, the curve and every summary number). */
export function parseEquityPlan(body: unknown): EquityPlan {
  const summary = isRecord(body) ? body['summary'] : undefined;
  const curve = isRecord(body) ? body['curve'] : undefined;
  if (
    !isRecord(body) ||
    !isRecord(summary) ||
    !isRecord(curve) ||
    typeof body['verified'] !== 'boolean' ||
    !['lots', 'years', 'rules', 'warnings', 'assumptions'].every((key) =>
      Array.isArray(body[key]),
    ) ||
    !['time', 'contributed', 'plan', 'index'].every((key) => Array.isArray(curve[key]))
  ) {
    throw new Error('Unexpected /api/planner/equity-plan response');
  }
  for (const key of EQUITY_SUMMARY_NUMBERS) {
    if (typeof summary[key] !== 'number' || !Number.isFinite(summary[key])) {
      throw new Error(`Expected a finite number for ${key}`);
    }
  }
  // Checked above: the lists and every number the tab reads.
  return body as unknown as EquityPlan;
}

export const fetchEquityPlan = (request: EquityPlanRequest) =>
  apiPost('/planner/equity-plan', request, parseEquityPlan);

export type EquityWorldsRequest = Schemas['EquityWorldsRequest'];
export type EquityWorlds = Schemas['EquityWorldsResponse'];
export type EquityWay = Schemas['WayOut'];

/** Checks the shape the Worlds view relies on (the years and both ways). */
export function parseEquityWorlds(body: unknown): EquityWorlds {
  if (
    !isRecord(body) ||
    !Array.isArray(body['years']) ||
    !Array.isArray(body['assumptions']) ||
    !isRecord(body['hold']) ||
    !isRecord(body['diversify'])
  ) {
    throw new Error('Unexpected /api/planner/equity-worlds response');
  }
  // The shape was checked above; the rest follows the generated schema.
  return body as unknown as EquityWorlds;
}

/** The Equity tab's Worlds (ES5, ADR 0116): every start of history or simulated worlds, hold
 *  against diversify, in the background. */
export const runEquityWorlds = (request: EquityWorldsRequest, watch?: JobWatch) =>
  runJob(
    '/planner/equity-worlds/job',
    request,
    '/planner/equity-worlds/jobs',
    parseEquityWorlds,
    watch,
  );
