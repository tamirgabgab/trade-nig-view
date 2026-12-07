import { Button } from '../components/Button.tsx';
import type { Agents } from '../store/agentSettings.ts';
import { useSettingsStore } from '../store/settingsStore.ts';
import { useUiStore } from '../store/uiStore.ts';

/**
 * A new account's form's "Save as my default" and "Reset to app default" (DEF7, ADR 0134): they
 * write `values` or `defaults` into Settings › Agents, the one source, and the form follows it
 * again (`onFollow` drops what was typed).
 */
export function AgentDefaultButtons({
  values,
  defaults,
  onFollow,
}: {
  values: Partial<Agents>;
  defaults: Partial<Agents>;
  onFollow: () => void;
}) {
  const showToast = useUiStore((s) => s.showToast);
  const write = (patch: Partial<Agents>, message: string) => {
    const { agents, set } = useSettingsStore.getState();
    set({ agents: { ...agents, ...patch } });
    onFollow();
    showToast(message);
  };
  return (
    <div>
      <Button
        size="sm"
        onClick={() => {
          write(values, 'Saved as my default; also in Settings › Agents.');
        }}
      >
        Save as my default
      </Button>{' '}
      <Button
        size="sm"
        onClick={() => {
          write(defaults, 'Back to the app’s default.');
        }}
      >
        Reset to app default
      </Button>
    </div>
  );
}
