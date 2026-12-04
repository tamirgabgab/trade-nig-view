import axe from 'axe-core';

/**
 * axe-core's WCAG 2.1 A/AA rules on a rendered component, under the given theme (UX3). jsdom has no
 * layout, so colour contrast is left to the E2E run (e2e/a11y.spec.ts): this checks the names,
 * roles and states.
 */
export async function axeViolations(
  container: Element,
  theme: 'dark' | 'light',
): Promise<string[]> {
  document.documentElement.dataset['theme'] = theme;
  const { violations } = await axe.run(container, {
    runOnly: { type: 'tag', values: ['wcag2a', 'wcag2aa', 'wcag21a', 'wcag21aa'] },
    rules: { 'color-contrast': { enabled: false } },
  });
  return violations.flatMap((v) => v.nodes.map((n) => `${v.id}: ${n.target.join(' ')}`));
}
