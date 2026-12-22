import type { Schemas } from './client.ts';
import { useRuleQuery } from './ruleQuery.ts';

/**
 * The phase plane (LK10, ADR 0227), `POST /api/plane`: two numbers a rule compares on its last
 * bars, and the region where the rule is true. The backend evaluates all of it.
 */
export type Plane = Schemas['PlaneResponse'];
export type PlaneAxis = Schemas['PlaneAxis'];
export type PlaneBody = Schemas['PlaneRequest'];

/** Two bodies ask the same of the same rule, a replay's step apart. */
const step = (a: PlaneBody, b: PlaneBody) =>
  JSON.stringify({ ...a, at: null }) === JSON.stringify({ ...b, at: null });

/** Other axes, a new bar or a replay's step keep the plane on screen until the new one is in. */
const keeps = (a: PlaneBody, b: PlaneBody) =>
  a.symbol === b.symbol && JSON.stringify(a.of) === JSON.stringify(b.of);

export const usePlane = (body: PlaneBody | null, live: boolean) =>
  useRuleQuery<PlaneBody, Plane>('/plane', body, { live, has: 'x', keeps, step });
