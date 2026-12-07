import { apiPost, isRecord, type Schemas } from './client.ts';
import { withHistory } from './historyLimit.ts';

/**
 * One calibrated probability and conformal ranges (DT11, ADR 0130): a stacked logistic over F1,
 * AG6, G1, DT1 and DT2, walked forward with purging and an embargo and calibrated on earlier
 * windows only; and the move's split and normalised conformal ranges over the drawing's horizon.
 */
export type OddsRequest = Schemas['OddsRequest'];
export type Odds = Schemas['OddsResponse'];
export type OddsSource = Schemas['OddsSource'];
export type OddsRange = Schemas['OddsRange'];

/** The shape only (the numbers are the backend's, shown through `format`). */
function parse(body: unknown): Odds {
  if (!isRecord(body) || !Array.isArray(body['sources']) || !Array.isArray(body['ranges'])) {
    throw new Error('Unexpected odds response');
  }
  return body as Odds;
}

export const runOdds = (request: OddsRequest) => apiPost('/odds', withHistory(request), parse);
