import { isRecord, type Schemas } from '../api/client.ts';

/** Settings › Keys & privacy (DEF11, ADR 0140): the log level (null: `LOG_LEVEL` of `.env`). */
export type PrivacySettings = Required<Schemas['Privacy']>;
export type LogLevel = NonNullable<PrivacySettings['log_level']>;

export const LOG_LEVELS: readonly LogLevel[] = ['DEBUG', 'INFO', 'WARNING', 'ERROR'];
export const PRIVACY_DEFAULTS: PrivacySettings = { log_level: null };

export function sanitizePrivacy(raw: unknown): PrivacySettings {
  const level = isRecord(raw) ? raw['log_level'] : null;
  return { log_level: LOG_LEVELS.find((l) => l === level) ?? null };
}
