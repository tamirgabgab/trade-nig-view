import { isRecord, type Schemas } from '../api/client.ts';
import { STEP_ORDER, type StepId } from './deskSteps.ts';

/** Settings › Day trading › Desk (DT14, ADR 0135), as the backend's `DeskSettings`. */
export type DeskKnobs = Required<Schemas['DeskSettings']>;

export const DESK_DEFAULTS: DeskKnobs = {
  require_history: true,
  no_entered_on_block: true,
  hidden: [],
};

/** Only well-formed knobs survive (storage, the server, a file); the rest are the defaults. */
export function sanitizeDeskKnobs(v: unknown): DeskKnobs {
  const r = isRecord(v) ? v : {};
  const hidden: unknown[] = Array.isArray(r['hidden']) ? r['hidden'] : [];
  return {
    require_history: r['require_history'] !== false,
    no_entered_on_block: r['no_entered_on_block'] !== false,
    // In the steps' order, each once.
    hidden: STEP_ORDER.filter((id: StepId) => hidden.includes(id)),
  };
}
