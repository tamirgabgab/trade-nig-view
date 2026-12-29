import { expect, test } from '@playwright/test';

/** What the browser is told about the page (DH1, ADR 0291). Every other spec holds the other side:
 *  `freshStart` fails a test on anything the policy blocks. */

test('the page runs only its own code and speaks only to its own server', async ({ page }) => {
  await page.goto('/');
  await expect(page.getByTestId('chart-canvas')).toBeVisible();
  const blocked = await page.evaluate(async () => {
    const found: string[] = [];
    document.addEventListener('securitypolicyviolation', (event) => {
      found.push(event.effectiveDirective);
    });
    const script = document.createElement('script');
    script.textContent = 'window.ran = true';
    document.body.append(script);
    await fetch('https://example.com/?holdings=1').catch(() => undefined);
    const picture = new Image();
    picture.src = 'https://example.com/holdings.png';
    document.body.append(picture);
    await new Promise((done) => setTimeout(done, 200));
    return { found, ran: 'ran' in window };
  });
  expect(blocked.ran).toBe(false);
  expect(new Set(blocked.found)).toEqual(new Set(['script-src-elem', 'connect-src', 'img-src']));
});

test('another site cannot show the page in a frame', async ({ page, baseURL }) => {
  await page.route('https://site.test/', (route) =>
    route.fulfill({
      contentType: 'text/html',
      body: `<iframe src="${baseURL ?? ''}/" title="ChartLab"></iframe>`,
    }),
  );
  await page.goto('https://site.test/');
  const frame = page.frames().at(-1);
  await expect
    .poll(() => frame?.locator('#root').count(), { message: 'the framed page is empty' })
    .toBe(0);
  expect(frame?.url()).toMatch(/^chrome-error:/);
});
