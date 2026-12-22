import { expect, test } from '@playwright/test';

import { demoStep, saveDemo } from './demo.ts';
import { freshStart } from './fixtures.ts';

/**
 * Phase ER's demo (OP3): each round's steps on the E2E data, as the screen shows them.
 * `scripts/demo-videos ER` records it.
 */

test.afterEach(saveDemo);

test('one selected state: filled, no frame (ER0)', async ({ page }) => {
  await freshStart(page);
  await page.goto('/#/markets');
  const current = page.getByRole('navigation', { name: 'Views' }).getByRole('button', {
    name: 'Markets',
  });
  await expect(current).toHaveAttribute('aria-current', 'page');

  await demoStep(
    page,
    '1760',
    'Markets › Movers: the chosen segment is filled like the current view, with no frame',
    async () => {
      const chosen = page
        .getByRole('region', { name: 'Movers' })
        .getByRole('radio', { name: 'US', exact: true });
      await expect(chosen).toBeChecked();
      // Once the fades are over: the view switch's button eases its fill in (--duration-fast).
      const look = async (el: Element) => {
        await Promise.all(el.getAnimations().map((a) => a.finished));
        const style = getComputedStyle(el);
        return { fill: style.backgroundColor, frame: style.borderTopColor };
      };
      const segment = await chosen.evaluate(look);
      expect(segment.frame).toBe('rgba(0, 0, 0, 0)');
      expect(segment.fill).toBe((await current.evaluate(look)).fill);
    },
  );
});
