import { useMyDefaults, type MyDefaults, type MyForm } from '../store/myDefaultsStore.ts';
import { useUiStore } from '../store/uiStore.ts';
import { Button } from './Button.tsx';

/**
 * A form's "Save as my default" and "Reset to app default" (DEF0, ADR 0119): saving keeps the
 * form's values as the ones it opens with; resetting forgets them. The form follows its entry of
 * `useMyDefaults`, so a reset puts the app's values back in it.
 */
export function MyDefaultButtons<K extends MyForm>({
  form,
  values,
}: {
  form: K;
  values: MyDefaults[K];
}) {
  const saved = useMyDefaults((s) => s[form]);
  const save = useMyDefaults((s) => s.save);
  const showToast = useUiStore((s) => s.showToast);
  return (
    <>
      <Button
        size="sm"
        onClick={() => {
          save(form, values);
          showToast('Saved as my default; also in Settings › My defaults.');
        }}
      >
        Save as my default
      </Button>
      <Button
        size="sm"
        disabled={saved === null}
        onClick={() => {
          save(form, null);
          showToast('Back to the app’s default.');
        }}
      >
        Reset to app default
      </Button>
    </>
  );
}
