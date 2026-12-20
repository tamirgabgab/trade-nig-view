import { test, type Page, type TestInfo } from '@playwright/test';
/**
 * The demo walkthroughs (OP3, ADR 0210): a phase's demo steps of HANDOFF.md done and checked on the
 * E2E data, in `e2e/demo-<phase>.spec.ts`. CI runs them as E2E tests, so a broken step fails it;
 * `scripts/demo-videos` runs them with DEMO_VIDEO=1, recording one video per test into
 * data/demo-videos with a page that lists them, each step's number and line on the screen.
 */
import { mkdirSync, readdirSync, readFileSync, writeFileSync } from 'node:fs';
import { dirname, join } from 'node:path';
import { fileURLToPath } from 'node:url';

export const RECORDING = !!process.env['DEMO_VIDEO'];
const OUT = join(dirname(fileURLToPath(import.meta.url)), '..', '..', 'data', 'demo-videos');
const steps = new Map<string, { n: string; caption: string }[]>();

/** The step's number and line at the bottom of the page: in a closed shadow root, so no locator
 *  of the test finds it, and under no click. */
async function showCaption(page: Page, text: string): Promise<void> {
  await page.evaluate((line) => {
    let host = document.getElementById('demo-caption');
    if (!host) {
      host = document.createElement('div');
      host.id = 'demo-caption';
      host.setAttribute('aria-hidden', 'true');
      host.style.cssText =
        'position:fixed;left:50%;bottom:12px;transform:translateX(-50%);z-index:2147483647;' +
        'pointer-events:none;max-width:90vw';
      const root = host.attachShadow({ mode: 'closed' });
      const box = document.createElement('div');
      box.style.cssText =
        'background:rgba(0,0,0,.82);color:#fff;font:600 15px/1.35 system-ui,sans-serif;' +
        'padding:8px 14px;border-radius:6px';
      root.append(box);
      (host as HTMLElement & { box?: HTMLElement }).box = box;
      document.body.append(host);
    }
    const box = (host as HTMLElement & { box?: HTMLElement }).box;
    if (box) box.textContent = line;
  }, text);
}

/** One demo step: `n` is its number in HANDOFF.md, `caption` an English line of what it shows;
 *  `body` does the step and checks its result. */
export async function demoStep(
  page: Page,
  n: string,
  caption: string,
  body: () => Promise<void>,
): Promise<void> {
  await test.step(`${n} ${caption}`, async () => {
    const key = test.info().testId;
    steps.set(key, [...(steps.get(key) ?? []), { n, caption }]);
    if (RECORDING) await showCaption(page, `${n} — ${caption}`);
    await body();
    if (RECORDING) {
      await showCaption(page, `${n} — ${caption}`); // again, after a reload inside the step
      await page.waitForTimeout(1500);
    }
  });
}

function escape(text: string): string {
  return text.replace(/[&<>"]/g, (c) => `&#${String(c.charCodeAt(0))};`);
}

/** For `test.afterEach`: the test's video and steps saved under its file and title, and the page
 *  that lists every video rewritten. Nothing without DEMO_VIDEO. */
export async function saveDemo({ page }: { page: Page }, info: TestInfo): Promise<void> {
  const video = page.video();
  if (!RECORDING || !video) return;
  const phase = info.file.replace(/^.*demo-|\.spec\.ts$/g, '');
  const name = `${phase}-${info.title.replace(/[^A-Za-z0-9]+/g, '-').replace(/^-|-$/g, '')}`;
  mkdirSync(OUT, { recursive: true });
  await page.close();
  await video.saveAs(join(OUT, `${name}.webm`));
  const record = { phase, title: info.title, status: info.status, steps: steps.get(info.testId) };
  writeFileSync(join(OUT, `${name}.json`), JSON.stringify(record));
  const records = readdirSync(OUT)
    .filter((file) => file.endsWith('.json'))
    .sort()
    .map((file) => ({
      file,
      ...(JSON.parse(readFileSync(join(OUT, file), 'utf8')) as typeof record),
    }));
  const sections = records.map((r) => {
    const items = (r.steps ?? [])
      .map((s) => `<li><b>${escape(s.n)}</b> ${escape(s.caption)}</li>`)
      .join('');
    const failed = r.status === 'passed' ? '' : ' <span class="failed">(failed)</span>';
    return (
      `<section><h2>${escape(r.phase.toUpperCase())}: ${escape(r.title)}${failed}</h2>` +
      `<video controls preload="metadata" src="${escape(r.file.replace(/\.json$/, '.webm'))}"></video>` +
      `<ol>${items}</ol></section>`
    );
  });
  writeFileSync(
    join(OUT, 'index.html'),
    '<!doctype html><meta charset="utf-8"><title>ChartLab demo videos</title><style>' +
      'body{font:15px/1.5 system-ui,sans-serif;margin:24px auto;max-width:1320px;padding:0 16px;' +
      'background:#111;color:#eee}video{width:100%;max-width:1280px;background:#000}' +
      'ol{list-style:none;padding:0}li b{display:inline-block;min-width:4em}.failed{color:#f66}' +
      '</style><h1>ChartLab demo videos</h1><p>Each video walks the demo steps listed under it, ' +
      'on the E2E data. The numbers are the steps of HANDOFF.md.</p>' +
      sections.join(''),
  );
}
