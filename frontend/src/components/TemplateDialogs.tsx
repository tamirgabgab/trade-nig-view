import { useQueryClient } from '@tanstack/react-query';

import { useIndicatorList } from '../api/indicators.ts';
import { TEMPLATES_KEY, type Template } from '../api/templates.ts';
import { useUiStore } from '../store/uiStore.ts';
import { NameDialog } from './NameDialog.tsx';
import { renameTemplateWithUndo, saveAsTemplate } from './templateActions.ts';
import { usePresence } from './usePresence.ts';

/** The template dialogs of the Indicators dialog (LP6): Save as template and Rename. */
export function TemplateDialogs() {
  const modal = useUiStore((s) => s.modal);
  // The template being renamed travels in the modal's seed (as a symbol search's text).
  const seed = useUiStore((s) => s.symbolSeed);
  const closeModal = useUiStore((s) => s.closeModal);
  const client = useQueryClient();
  const specs = useIndicatorList().data ?? [];
  const naming = usePresence(modal === 'templateSave' || modal === 'templateRename' ? modal : null);
  if (naming.shown === null) return null;
  const renaming = naming.shown === 'templateRename';
  const close = () => {
    closeModal(naming.shown ?? 'templateSave');
  };
  return (
    <NameDialog
      key={naming.key}
      attrs={naming.attrs}
      title={renaming ? 'Rename template' : 'Save as template'}
      label="Template name"
      initial={renaming ? seed : ''}
      submitLabel={renaming ? 'Rename template' : 'Save template'}
      onSubmit={async (name) => {
        const templates = client.getQueryData<Template[]>(TEMPLATES_KEY) ?? [];
        if (!renaming) {
          close(); // a name that exists asks first (its question is a modal of its own)
          await saveAsTemplate(client, name, specs);
          return null;
        }
        const template = templates.find((t) => t.name === seed);
        if (template === undefined || name === seed) return null;
        if (templates.some((t) => t.name === name)) {
          return `A template named “${name}” already exists.`;
        }
        await renameTemplateWithUndo(client, template, name);
        return null;
      }}
      onClose={close}
    />
  );
}
