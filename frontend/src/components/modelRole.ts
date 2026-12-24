/**
 * What a leaderboard's models are for (BT1, ADR 0259), as the backend says it (`app.api.leaderboard`):
 * a saved model's name ends with its role when it passed as "cuts risk", or with what it does not do.
 */
export const ROLES = {
  beat: 'Beats the index',
  risk: 'Cuts risk',
} as const;
export type ModelRole = keyof typeof ROLES;

/** Beside a model that passed as "cuts risk", wherever an account can start or runs on it. */
export const CUTS_RISK_NOTE =
  'It cuts risk: a better Sharpe and a smaller fall than holding, not expected to beat holding.';

export const cutsRisk = (name: string | null | undefined): boolean =>
  name?.endsWith(' · cuts risk') ?? false;

/** Why no account starts on it: what its name says it does not do. */
export const noEdgeText = (name: string): string =>
  name.endsWith('(does not cut risk)')
    ? 'does not cut risk against holding'
    : 'does not beat buy-and-hold';
