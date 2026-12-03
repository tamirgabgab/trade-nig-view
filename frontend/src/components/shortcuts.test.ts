import { describe, expect, it } from 'vitest';

import reference from '../../../docs/guide/reference.md?raw';
import { SHORTCUT_SECTIONS } from './shortcuts.ts';

/** The user guide's shortcuts table (Phase PU, UG7): built from the registry, row for row. */

/** The rows of the table under "## Keyboard shortcuts", without its header. */
function guideRows(): string[] {
  const section = reference.split(/^## Keyboard shortcuts$/m)[1]?.split(/^## /m)[0] ?? '';
  return section
    .split('\n')
    .filter((line) => line.startsWith('|'))
    .slice(2);
}

describe('the keyboard shortcuts in the user guide', () => {
  it('lists every shortcut of the registry, in its order, and no other', () => {
    const rows = SHORTCUT_SECTIONS.flatMap(({ title, shortcuts }) =>
      shortcuts.map(
        ({ keys, action }) =>
          `| ${title} | ${keys.map((key) => `\`${key}\``).join(' ')} | ${action} |`,
      ),
    );
    expect(guideRows()).toEqual(rows);
  });
});
