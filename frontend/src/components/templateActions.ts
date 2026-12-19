import type { QueryClient } from '@tanstack/react-query';

import { effectiveParams, instanceLabel, type IndicatorInfo } from '../api/indicators.ts';
import {
  deleteTemplate,
  importTemplates,
  renameTemplate,
  saveTemplate,
  TEMPLATES_KEY,
  type Template,
  type TemplateItem,
} from '../api/templates.ts';
import { activeStretches, setActiveStretches } from '../store/layoutSync.ts';
import {
  MAX_INSTANCES,
  useIndicatorStore,
  withInterval,
  type IndicatorInstance,
} from '../store/indicatorStore.ts';
import { useUiStore } from '../store/uiStore.ts';
import { useWorkspaceStore } from '../store/workspaceStore.ts';
import { ApiError } from '../api/client.ts';
import { format } from './formatNumber.ts';
import { askFirst, removeAsk } from './askFirst.ts';

/**
 * Indicator templates (LP6, ADR 0156): save the chart's indicators under a name, apply one to the
 * active chart (Replace or Add, one undo step), rename and delete them with Undo. Plain functions
 * over the stores, shared by the Indicators dialog and the palette.
 */

export type ApplyMode = 'replace' | 'add';

const quoted = (name: string) => `“${name}”`;
const count = (n: number) => `${format(n, 'count')} indicator${n === 1 ? '' : 's'}`;

/** The chart's indicators as a template's items: every param, the registry version, the look and
 *  the pane heights. An indicator the registry no longer lists is left out. */
export function templateItems(
  instances: readonly IndicatorInstance[],
  specs: readonly IndicatorInfo[],
  stretches: Readonly<Record<string, number>>,
): TemplateItem[] {
  return instances.flatMap((i) => {
    const spec = specs.find((s) => s.id === i.id);
    if (spec === undefined) return [];
    return [
      {
        id: i.id,
        version: spec.version,
        params: effectiveParams(spec, i.params),
        // Only the outputs the indicator has now (a layout may carry a renamed one's style).
        styles: Object.fromEntries(
          Object.entries(i.styles).filter(([o]) => spec.outputs.some((out) => out.name === o)),
        ),
        visible: i.visible,
        paneStretch: stretches[i.uid] ?? null,
        // A blocked indicator's stale interval (an older layout's) is drawn on the chart's bars.
        ...withInterval(spec.higherInterval ? i.interval : undefined),
      },
    ];
  });
}

/** Each item's label as the legend shows it ("EMA 50"); the bare id when the registry lacks it. */
export const itemLabels = (items: readonly TemplateItem[], specs: readonly IndicatorInfo[]) =>
  items.map((i) => {
    const spec = specs.find((s) => s.id === i.id);
    if (spec === undefined) return i.id;
    const label = instanceLabel(spec, effectiveParams(spec, i.params));
    return i.interval === undefined ? label : `${label} (${i.interval})`;
  });

export interface ApplyPlan {
  instances: IndicatorInstance[];
  seq: number;
  /** Labels of the indicators put on the chart. */
  added: string[];
  /** Add: indicators already on the chart (same id, effective params and interval), not added
   *  again. */
  skipped: number;
  /** Add: labels of the indicators past the limit. */
  left: string[];
  /** Pane heights of the new indicators, by uid. */
  stretches: Record<string, number>;
}

const sameParams = (spec: IndicatorInfo, a: IndicatorInstance, params: TemplateItem['params']) =>
  JSON.stringify(effectiveParams(spec, a.params)) === JSON.stringify(effectiveParams(spec, params));

/** What applying `items` makes of the chart (every item known to `specs`); new uids past `seq`. */
export function planApply(
  instances: readonly IndicatorInstance[],
  items: readonly TemplateItem[],
  specs: readonly IndicatorInfo[],
  mode: ApplyMode,
  seq: number,
): ApplyPlan {
  const plan: ApplyPlan = {
    instances: mode === 'replace' ? [] : [...instances],
    seq,
    added: [],
    skipped: 0,
    left: [],
    stretches: {},
  };
  for (const item of items) {
    const spec = specs.find((s) => s.id === item.id);
    if (spec === undefined) continue;
    const label = itemLabels([item], specs)[0] ?? item.id;
    if (
      mode === 'add' &&
      instances.some(
        (i) => i.id === item.id && i.interval === item.interval && sameParams(spec, i, item.params),
      )
    ) {
      plan.skipped += 1;
    } else if (plan.instances.length >= MAX_INSTANCES) {
      plan.left.push(label);
    } else {
      plan.seq += 1;
      const uid = `${item.id}-${String(plan.seq)}`;
      plan.instances.push({
        uid,
        id: item.id,
        params: item.params,
        styles: item.styles,
        visible: item.visible,
        ...withInterval(item.interval),
      });
      if (item.paneStretch !== null) plan.stretches[uid] = item.paneStretch;
      plan.added.push(label);
    }
  }
  return plan;
}

/** Apply `template` to the active chart, in one step with an Undo; a template that is not
 *  exactly what the registry takes today changes nothing and says why (answers 4 and 9). */
export function applyTemplate(
  template: Template,
  mode: ApplyMode,
  specs: readonly IndicatorInfo[],
): void {
  const ui = useUiStore.getState();
  // The backend names a missing indicator too; this catches an indicator list loaded earlier.
  const unknown = template.items
    .filter((i) => !specs.some((s) => s.id === i.id))
    .map((i) => `${i.id}: not in the indicator list`);
  const problems = template.problems.length > 0 ? template.problems : unknown;
  if (problems.length > 0) {
    ui.showError(`Can't apply ${quoted(template.name)}: ${problems.join('; ')}.`);
    return;
  }
  const before = useIndicatorStore.getState();
  const plan = planApply(before.instances, template.items, specs, mode, before.seq);
  const notes = [
    ...(plan.skipped > 0
      ? [`${format(plan.skipped, 'count')} already on the chart, skipped.`]
      : []),
    ...(plan.left.length > 0
      ? [`No room for ${plan.left.join(', ')} (${format(MAX_INSTANCES, 'count')} at most).`]
      : []),
  ];
  if (plan.added.length === 0) {
    ui.showToast([`Nothing to add from ${quoted(template.name)}:`, ...notes].join(' '));
    return;
  }
  if (mode === 'replace') ui.forgetIndicator();
  const slot = useWorkspaceStore.getState().active;
  useIndicatorStore.setState({ instances: plan.instances, seq: plan.seq });
  setActiveStretches(plan.stretches);
  const label = mode === 'replace' ? 'Replace' : 'Add';
  ui.showToast(
    [`Applied ${quoted(template.name)} (${label}): ${count(plan.added.length)}.`, ...notes].join(
      ' ',
    ),
    () => {
      // The indicator store holds the active chart's: undo only on the chart it was applied to.
      if (useWorkspaceStore.getState().active === slot) {
        useIndicatorStore.setState({ instances: before.instances });
      } else {
        useUiStore
          .getState()
          .showToast('Select the chart the template went on, then press Ctrl+Z.');
      }
    },
  );
}

const cached = (client: QueryClient) => client.getQueryData<Template[]>(TEMPLATES_KEY) ?? [];
const refresh = (client: QueryClient) => client.invalidateQueries({ queryKey: TEMPLATES_KEY });

/** Says why, and reads the templates again (a 409: another window changed them). */
function failed(client: QueryClient, error: unknown): void {
  const reason =
    error instanceof ApiError && error.status === 409
      ? 'it was changed in another window; showing that version'
      : error instanceof Error
        ? error.message
        : String(error);
  useUiStore.getState().showError(`Could not change the template: ${reason}`);
  void refresh(client);
}

/** Put templates back as they were (an Undo), whatever the registry says now. */
function putBack(client: QueryClient, templates: Template[]): void {
  importTemplates(templates).then(
    (list) => client.setQueryData(TEMPLATES_KEY, list),
    (error: unknown) => {
      failed(client, error);
    },
  );
}

/** Save the active chart's indicators as `name`; one of that name is replaced only after asking,
 *  with an Undo that puts it back. */
export async function saveAsTemplate(
  client: QueryClient,
  name: string,
  specs: readonly IndicatorInfo[],
): Promise<void> {
  const items = templateItems(useIndicatorStore.getState().instances, specs, activeStretches());
  if (items.length === 0) {
    useUiStore.getState().showToast('Nothing to save: add indicators to the chart first.');
    return;
  }
  const old = cached(client).find((t) => t.name === name);
  const save = async () => {
    try {
      await saveTemplate(name, old?.revision ?? 0, items);
    } catch (error) {
      failed(client, error);
      return;
    }
    await refresh(client);
    const ui = useUiStore.getState();
    if (old === undefined) {
      ui.showToast(`Saved template ${quoted(name)} (${count(items.length)}).`);
    } else {
      ui.showToast(`Replaced template ${quoted(name)} (${count(items.length)}).`, () => {
        putBack(client, [old]);
      });
    }
  };
  if (old === undefined) {
    await save();
    return;
  }
  useUiStore.getState().setAsk({
    title: `Replace template ${quoted(name)}?`,
    message: `It holds ${count(old.items.length)}; the chart's ${count(items.length)} take their place. Undo in the next message puts it back.`,
    confirmLabel: 'Replace template',
    run: () => void save(),
  });
}

/** Rename `template`, with an Undo that renames it back. */
export async function renameTemplateWithUndo(
  client: QueryClient,
  template: Template,
  to: string,
): Promise<void> {
  const renamed = await renameTemplate(template.name, to, template.revision).catch(
    (error: unknown) => {
      void refresh(client); // NameDialog shows the error; the list shows what is saved
      throw error;
    },
  );
  await refresh(client);
  useUiStore.getState().showToast(`Renamed ${quoted(template.name)} to ${quoted(to)}.`, () => {
    renameTemplate(to, template.name, renamed.revision).then(
      () => refresh(client),
      (error: unknown) => {
        failed(client, error);
      },
    );
  });
}

/** Delete `template` (asks first under Settings › General › Confirm: Always), with an Undo that
 *  puts it back as it was. */
export function deleteTemplateWithUndo(client: QueryClient, template: Template): void {
  askFirst(
    removeAsk(`template ${quoted(template.name)}`, () => {
      deleteTemplate(template.name, template.revision).then(
        async () => {
          await refresh(client);
          useUiStore.getState().showToast(`Deleted template ${quoted(template.name)}.`, () => {
            putBack(client, [template]);
          });
        },
        (error: unknown) => {
          failed(client, error);
        },
      );
    }),
  );
}
