import { useState } from 'react';

import type { Effort, ModelId } from '../api/assistant.ts';
import type { ClaudeTaskId } from '../store/agentSettings.ts';
import { useSettingsStore } from '../store/settingsStore.ts';

/**
 * A Claude picker's model and effort: Settings › Claude's for its task (DEF7), followed until the
 * picker itself is changed.
 */
export function useClaudeChoice(task: ClaudeTaskId) {
  const saved = useSettingsStore((s) => s.claude[task]);
  const [model, setModel] = useState<ModelId | null>(null);
  const [effort, setEffort] = useState<Effort | null>(null);
  return { model: model ?? saved.model, effort: effort ?? saved.effort, setModel, setEffort };
}
