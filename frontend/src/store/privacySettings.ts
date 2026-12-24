import { isRecord, type Schemas } from '../api/client.ts';

/** Settings › Keys & privacy (DEF11, ADR 0141): the log level (null: `LOG_LEVEL` of `.env`), and
 *  whether Claude may read the real portfolio (XY16, off at first). `hide_amounts` is the top bar's
 *  Hide amounts (QW5), kept until it is turned off. */
export type PrivacySettings = Required<Schemas['Privacy']>;
export type LogLevel = NonNullable<PrivacySettings['log_level']>;

export const LOG_LEVELS: readonly LogLevel[] = ['DEBUG', 'INFO', 'WARNING', 'ERROR'];
export const PRIVACY_DEFAULTS: PrivacySettings = {
  log_level: null,
  portfolio_tools: false,
  hide_amounts: false,
};

export function sanitizePrivacy(raw: unknown): PrivacySettings {
  const level = isRecord(raw) ? raw['log_level'] : null;
  return {
    log_level: LOG_LEVELS.find((l) => l === level) ?? null,
    // only a stored true turns it on
    portfolio_tools: isRecord(raw) && raw['portfolio_tools'] === true,
    hide_amounts: isRecord(raw) && raw['hide_amounts'] === true,
  };
}
