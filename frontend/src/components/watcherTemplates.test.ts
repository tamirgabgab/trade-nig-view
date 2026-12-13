import { describe, expect, it } from 'vitest';

import { toFilters } from '../screener/screenDraft.ts';
import saved from './watcherTemplatesSaved.json';
import { WATCHER_TEMPLATES } from './watcherTemplates.ts';

/** The backend validates the same JSON (`tests/api/test_watcher_templates.py`): a template the
 *  backend would refuse fails there; a template changed here without the JSON fails here. */
describe('the watchers’ templates', () => {
  it('send what the backend checks', () => {
    expect(Object.fromEntries(WATCHER_TEMPLATES.map((t) => [t.id, toFilters(t.groups())]))).toEqual(
      saved,
    );
  });
});
