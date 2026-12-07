import { apiPost, isRecord, type Schemas } from './client.ts';
import { withHistory } from './historyLimit.ts';

/**
 * The setup's own history (DT1, ADR 0122): every past firing of a setup played to the Trade plan
 * drawing's target, stop and horizon, in R gross and net of costs, against every eligible bar.
 * A Run is a POST: it adds its configuration to the symbol's count (the interval's widening).
 */
export type SetupHistoryRequest = Schemas['SetupHistoryRequest'];
export type SetupHistory = Schemas['SetupHistoryResponse'];
export type SetupGroup = Schemas['SetupGroup'];
export type SetupKnobs = Schemas['SetupHistorySettings'];
export type SetupDefaults = Schemas['SetupHistoryDefaults'];
export type SetupSpec = Schemas['SetupSpec'];

/** The shape only (the numbers are the backend's, shown through `format`). */
function parse(body: unknown): SetupHistory {
  if (!isRecord(body) || !isRecord(body['all']) || !Array.isArray(body['cells'])) {
    throw new Error('Unexpected setup history response');
  }
  return body as SetupHistory;
}

export const runSetupHistory = (request: SetupHistoryRequest) =>
  apiPost('/setup-history', withHistory(request), parse);
