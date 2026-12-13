import { QueryClient } from '@tanstack/react-query';

import { parseIndicatorList, type IndicatorInfo } from '../api/indicators.ts';
import {
  itemsDoc,
  parseTemplate,
  TEMPLATES_KEY,
  type Template,
  type TemplateItem,
} from '../api/templates.ts';
import { INDICATORS, jsonResponse, stubApi } from '../test/render.tsx';
import { recordHistory, useHistoryStore } from '../store/historyStore.ts';
import {
  MAX_INSTANCES,
  useIndicatorStore,
  type IndicatorInstance,
} from '../store/indicatorStore.ts';
import { useMyDefaults } from '../store/myDefaultsStore.ts';
import { useSettingsStore } from '../store/settingsStore.ts';
import { useUiStore } from '../store/uiStore.ts';
import { useWorkspaceStore } from '../store/workspaceStore.ts';
import {
  applyTemplate,
  deleteTemplateWithUndo,
  planApply,
  renameTemplateWithUndo,
  saveAsTemplate,
  templateItems,
} from './templateActions.ts';

const specs: IndicatorInfo[] = parseIndicatorList(INDICATORS);
const full = (length: number) => ({ length, source: 'close', offset: 0 });
const RED = { color: '#ff0000', lineWidth: 3, lineStyle: 'dashed' as const };

function item(id: string, length: number, more: Partial<TemplateItem> = {}): TemplateItem {
  return {
    id,
    version: 1,
    params: full(length),
    styles: {},
    visible: true,
    paneStretch: null,
    ...more,
  };
}

function template(items: TemplateItem[], more: Partial<Template> = {}): Template {
  return { name: 'Swing setup', revision: 1, items, problems: [], ...more };
}

const instance = (uid: string, id: string, params = {}): IndicatorInstance => ({
  uid,
  id,
  params,
  styles: {},
  visible: true,
});

const toast = () => useUiStore.getState().toast;
const ids = () =>
  useIndicatorStore.getState().instances.map((i) => `${i.id}:${String(i.params['length'])}`);

beforeEach(() => {
  useIndicatorStore.setState({ instances: [], seq: 0 });
  useUiStore.setState(useUiStore.getInitialState());
  useHistoryStore.getState().clear();
});

describe('templateItems', () => {
  it('keeps every param, the version, styles, visibility and pane heights of the chart', () => {
    const chart = [
      {
        ...instance('ema-1', 'ema', { length: 50 }),
        styles: { ma: RED, gone: RED }, // a style of an output the indicator no longer has
        visible: false,
      },
      instance('gone-2', 'gone'),
    ];
    expect(templateItems(chart, specs, { 'ema-1': 2.5 })).toEqual([
      item('ema', 50, { styles: { ma: RED }, visible: false, paneStretch: 2.5 }),
    ]);
  });
  it('leaves out the interval of an indicator that cannot take one (LP11)', () => {
    // A layout saved before the indicator was blocked still carries it; the save would be a 422.
    const blocked = specs.map((s) => (s.id === 'ema' ? { ...s, higherInterval: false } : s));
    const chart = [{ ...instance('ema-1', 'ema', { length: 50 }), interval: '1D' as const }];
    expect(templateItems(chart, blocked, {})).toEqual([item('ema', 50)]);
    expect(templateItems(chart, specs, {})).toEqual([item('ema', 50, { interval: '1D' })]);
  });
});

describe('planApply', () => {
  it('Replace puts the template in place of the chart, with new uids', () => {
    const plan = planApply(
      [instance('sma-1', 'sma')],
      [item('ema', 50, { styles: { ma: RED }, paneStretch: 3 }), item('wma', 20)],
      specs,
      'replace',
      7,
    );
    expect(plan.instances).toEqual([
      { uid: 'ema-8', id: 'ema', params: full(50), styles: { ma: RED }, visible: true },
      { uid: 'wma-9', id: 'wma', params: full(20), styles: {}, visible: true },
    ]);
    expect(plan.seq).toBe(9);
    expect(plan.stretches).toEqual({ 'ema-8': 3 });
    expect(plan.added).toEqual(['EMA 50', 'WMA 20']);
  });

  it('Add skips what is on the chart (same id and effective params) and counts it', () => {
    const chart = [instance('ema-1', 'ema', { length: 50 }), instance('sma-2', 'sma')];
    const plan = planApply(
      chart,
      [item('ema', 50), item('sma', 9), item('wma', 9)],
      specs,
      'add',
      2,
    );
    expect(plan.skipped).toBe(2); // sma with no params is SMA 9 close 0
    expect(plan.instances.map((i) => i.uid)).toEqual(['ema-1', 'sma-2', 'wma-3']);
  });

  it('LP8: carries an interval, names it, and an indicator on another interval is not a duplicate', () => {
    const chart = [instance('ema-1', 'ema', { length: 50 })];
    const plan = planApply(
      chart,
      [item('ema', 50, { interval: '1D' }), item('ema', 50)],
      specs,
      'add',
      1,
    );
    expect(plan.skipped).toBe(1); // the one without an interval is on the chart
    expect(plan.instances[1]).toEqual({
      uid: 'ema-2',
      id: 'ema',
      params: full(50),
      styles: {},
      visible: true,
      interval: '1D',
    });
    expect(plan.added).toEqual(['EMA 50 (1D)']);
    const items = templateItems(plan.instances, specs, {});
    expect(items.map((i) => i.interval)).toEqual([undefined, '1D']);
  });

  it('LP8: a template saved before LP8 reads with no interval, and none is sent back', () => {
    const old = parseTemplate({
      name: 'Old',
      revision: 1,
      items: [{ id: 'ema', version: 1, params: full(20), styles: {}, visible: true }],
      problems: [],
    });
    expect(old?.items[0]).not.toHaveProperty('interval');
    expect(itemsDoc(old?.items ?? [])[0]).not.toHaveProperty('interval');
    const plan = planApply([], old?.items ?? [], specs, 'replace', 0);
    expect(plan.instances[0]).not.toHaveProperty('interval');
    const now = parseTemplate({
      name: 'New',
      revision: 1,
      items: [{ id: 'ema', version: 1, params: full(20), interval: '1W' }],
    });
    expect(itemsDoc(now?.items ?? [])[0]).toMatchObject({ interval: '1W' });
  });

  it('Add stops at the limit and names what did not fit', () => {
    const chart = Array.from({ length: MAX_INSTANCES - 1 }, (_, i) =>
      instance(`sma-${String(i + 1)}`, 'sma', { length: i + 100 }),
    );
    const plan = planApply(
      chart,
      [item('ema', 50), item('wma', 20), item('smma', 7)],
      specs,
      'add',
      30,
    );
    expect(plan.instances).toHaveLength(MAX_INSTANCES);
    expect(plan.added).toHaveLength(1);
    expect(plan.left).toEqual(['WMA 20', 'SMMA 7']);
  });
});

describe('applyTemplate', () => {
  it('Replace is one step: Undo in the message and Ctrl+Z put back what was there', () => {
    useIndicatorStore.setState({ instances: [instance('sma-1', 'sma')], seq: 1 });
    applyTemplate(template([item('ema', 50), item('wma', 20)]), 'replace', specs);
    expect(ids()).toEqual(['ema:50', 'wma:20']);
    expect(toast()?.message).toBe('Applied “Swing setup” (Replace): 2 indicators.');
    toast()?.action?.run();
    expect(ids()).toEqual(['sma:undefined']);

    const stop = recordHistory();
    applyTemplate(template([item('ema', 50)]), 'replace', specs);
    useHistoryStore.getState().undo();
    stop();
    expect(ids()).toEqual(['sma:undefined']);
  });

  it('Add says how many were skipped and what did not fit', () => {
    useIndicatorStore.setState({
      instances: [
        instance('ema-1', 'ema', { length: 50 }),
        ...Array.from({ length: MAX_INSTANCES - 2 }, (_, i) =>
          instance(`sma-${String(i + 2)}`, 'sma', { length: i + 100 }),
        ),
      ],
      seq: 30,
    });
    applyTemplate(template([item('ema', 50), item('wma', 20), item('smma', 7)]), 'add', specs);
    expect(useIndicatorStore.getState().instances).toHaveLength(MAX_INSTANCES);
    expect(toast()?.message).toBe(
      'Applied “Swing setup” (Add): 1 indicator. 1 already on the chart, skipped. ' +
        'No room for SMMA 7 (20 at most).',
    );
  });

  it('a template with problems changes nothing and names every problem', () => {
    useIndicatorStore.setState({ instances: [instance('sma-1', 'sma')], seq: 1 });
    const problems = [
      'gone: not in the indicator list any more',
      'EMA: saved with version 0, now version 1',
    ];
    applyTemplate(template([item('ema', 50)], { problems }), 'replace', specs);
    expect(ids()).toEqual(['sma:undefined']);
    expect(toast()?.message).toBe(`Can't apply “Swing setup”: ${problems.join('; ')}.`);
    expect(toast()?.action).toBeNull();
  });

  it('an item the loaded registry does not know blocks it too (the list was older)', () => {
    applyTemplate(template([item('nope', 5)]), 'add', specs);
    expect(ids()).toEqual([]);
    expect(toast()?.message).toMatch(/Can't apply “Swing setup”: nope/);
  });

  it('my defaults do not touch an applied template', () => {
    useMyDefaults.setState({
      indicators: { ema: { params: { length: 77 }, styles: { ma: RED } } },
    });
    applyTemplate(template([item('ema', 50)]), 'add', specs);
    expect(useIndicatorStore.getState().instances[0]).toMatchObject({
      params: full(50),
      styles: {},
    });
    useMyDefaults.setState({ indicators: {} });
  });

  it('Undo on another chart of the grid changes nothing there and says so', () => {
    useIndicatorStore.setState({ instances: [instance('sma-1', 'sma')], seq: 1 });
    useWorkspaceStore.setState({ active: 0 });
    applyTemplate(template([item('ema', 50)]), 'replace', specs);
    const undo = toast()?.action;
    useWorkspaceStore.setState({ active: 1 });
    undo?.run();
    expect(ids()).toEqual(['ema:50']);
    expect(toast()?.message).toMatch(/Select the chart the template went on/);
    useWorkspaceStore.setState({ active: 0 });
  });

  it('Add with nothing new says so, with no Undo', () => {
    useIndicatorStore.setState({ instances: [instance('ema-1', 'ema', { length: 50 })], seq: 1 });
    applyTemplate(template([item('ema', 50)]), 'add', specs);
    expect(toast()?.message).toBe(
      'Nothing to add from “Swing setup”: 1 already on the chart, skipped.',
    );
    expect(toast()?.action).toBeNull();
  });
});

describe('save, rename and delete', () => {
  const saved: Template = template([item('ema', 50)]);
  let client: QueryClient;
  let sent: { method: string; path: string; body: unknown }[];

  beforeEach(() => {
    client = new QueryClient();
    client.setQueryData(TEMPLATES_KEY, [saved]);
    sent = [];
    useSettingsStore.setState({
      general: { ...useSettingsStore.getState().general, confirm: 'never' },
    });
    const record = (url: URL, init: RequestInit | undefined, answer: unknown) => {
      sent.push({
        method: init?.method ?? 'GET',
        path: url.pathname + url.search,
        body: typeof init?.body === 'string' ? JSON.parse(init.body) : undefined,
      });
      return jsonResponse(answer);
    };
    stubApi({
      '/api/templates/Swing%20setup': (url, init) =>
        init?.method === 'DELETE'
          ? Promise.resolve(new Response(null, { status: 204 }))
          : record(url, init, { ...saved, revision: 2, name: 'Swing setup' }),
      '/api/templates/New%20one': (url, init) => record(url, init, { ...saved, name: 'New one' }),
      '/api/templates/Swing%20setup/rename': (url, init) =>
        record(url, init, { ...saved, name: 'Trend', revision: 2 }),
      '/api/templates/Trend/rename': (url, init) => record(url, init, { ...saved, revision: 3 }),
      '/api/templates/import': (url, init) => record(url, init, { templates: [saved] }),
      '/api/templates': { body: { templates: [saved] } },
    });
  });

  it('Save as template sends the chart with every param and its version', async () => {
    useIndicatorStore.setState({ instances: [instance('ema-1', 'ema', { length: 50 })], seq: 1 });
    await saveAsTemplate(client, 'New one', specs);
    expect(sent[0]).toMatchObject({
      method: 'PUT',
      body: {
        revision: 0,
        items: [{ id: 'ema', version: 1, params: full(50), pane_stretch: null }],
      },
    });
    expect(toast()?.message).toBe('Saved template “New one” (1 indicator).');
  });

  it('Save as template with no indicators says so and sends nothing', async () => {
    await saveAsTemplate(client, 'New one', specs);
    expect(sent).toEqual([]);
    expect(toast()?.message).toBe('Nothing to save: add indicators to the chart first.');
  });

  it('a 409 says another window changed it, and reads the templates again', async () => {
    stubApi({
      '/api/templates/New%20one': () => jsonResponse({ detail: 'changed elsewhere' }, 409),
    });
    const reread = vi.spyOn(client, 'invalidateQueries');
    useIndicatorStore.setState({ instances: [instance('ema-1', 'ema')], seq: 1 });
    await saveAsTemplate(client, 'New one', specs);
    expect(toast()?.message).toBe(
      'Could not change the template: it was changed in another window; showing that version',
    );
    expect(reread).toHaveBeenCalledWith({ queryKey: TEMPLATES_KEY });
  });

  it('saving over a template asks first, and Undo puts the old one back', async () => {
    useIndicatorStore.setState({ instances: [instance('wma-1', 'wma')], seq: 1 });
    await saveAsTemplate(client, 'Swing setup', specs);
    expect(sent).toEqual([]);
    const ask = useUiStore.getState().ask;
    expect(ask?.title).toBe('Replace template “Swing setup”?');
    ask?.run();
    await vi.waitFor(() => {
      expect(sent[0]).toMatchObject({ method: 'PUT', body: { revision: 1 } });
    });
    await vi.waitFor(() => {
      expect(toast()?.message).toBe('Replaced template “Swing setup” (1 indicator).');
    });
    toast()?.action?.run();
    await vi.waitFor(() => {
      expect(sent[1]).toMatchObject({
        path: '/api/templates/import',
        body: { templates: [{ name: 'Swing setup', items: [{ id: 'ema' }] }] },
      });
    });
  });

  it('rename with an Undo that renames it back', async () => {
    await renameTemplateWithUndo(client, saved, 'Trend');
    expect(sent[0]).toMatchObject({ method: 'POST', body: { name: 'Trend', revision: 1 } });
    expect(toast()?.message).toBe('Renamed “Swing setup” to “Trend”.');
    toast()?.action?.run();
    await vi.waitFor(() => {
      expect(sent[1]).toMatchObject({
        path: '/api/templates/Trend/rename',
        body: { name: 'Swing setup', revision: 2 },
      });
    });
  });

  it('delete with an Undo that imports it back as it was', async () => {
    deleteTemplateWithUndo(client, saved);
    await vi.waitFor(() => {
      expect(toast()?.message).toBe('Deleted template “Swing setup”.');
    });
    toast()?.action?.run();
    await vi.waitFor(() => {
      expect(sent.at(-1)).toMatchObject({
        path: '/api/templates/import',
        body: { templates: [{ name: 'Swing setup', items: [{ id: 'ema', version: 1 }] }] },
      });
    });
  });
});
