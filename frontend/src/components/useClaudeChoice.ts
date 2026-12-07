import { useState } from 'react';

import type { Effort, ModelId } from '../api/assistant.ts';
import type { ClaudeTaskId } from '../store/agentSettings.ts';
import { useSettingsStore } from '../store/settingsStore.ts';

/** A Claude picker's model and effort, starting at Settings › Claude's for its task (DEF7). */
export function useClaudeChoice(task: ClaudeTaskId) {
  const saved = useSettingsStore((s) => s.claude[task]);
  const [model, setModel] = useState<ModelId>(saved.model);
  const [effort, setEffort] = useState<Effort>(saved.effort);
  return { model, effort, setModel, setEffort };
}
