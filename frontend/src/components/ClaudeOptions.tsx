import { EFFORTS, type AssistantInfo, type Effort, type ModelId } from '../api/assistant.ts';
import f from './ForecastPanel.module.css';

/** The model and the effort Claude answers with (C1, C2): two selects, side by side. */
export function ClaudeOptions({
  models,
  model,
  effort,
  onModel,
  onEffort,
}: {
  models: AssistantInfo['models'];
  model: ModelId;
  effort: Effort;
  onModel: (model: ModelId) => void;
  onEffort: (effort: Effort) => void;
}) {
  return (
    <>
      <label className={f.field}>
        Model
        <select
          className={f.select}
          value={model}
          onChange={(event) => {
            onModel(models.find((m) => m.id === event.target.value)?.id ?? model);
          }}
        >
          {models.map((m) => (
            <option key={m.id} value={m.id}>
              {m.label}
            </option>
          ))}
        </select>
      </label>
      <label className={f.field}>
        Effort
        <select
          className={f.select}
          value={effort}
          onChange={(event) => {
            onEffort(EFFORTS.find((e) => e === event.target.value) ?? effort);
          }}
        >
          {EFFORTS.map((e) => (
            <option key={e} value={e}>
              {e}
            </option>
          ))}
        </select>
      </label>
    </>
  );
}
