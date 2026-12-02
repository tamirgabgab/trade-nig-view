import { screen, waitFor } from '@testing-library/react';

import { jsonResponse, renderWithQuery, stubApi } from '../test/render.tsx';
import { LearnPage } from './LearnPage.tsx';

afterEach(() => {
  vi.unstubAllGlobals();
  vi.restoreAllMocks();
});

it('lets the keyboard reach a formula wider than the page, and only that one (V6-13)', async () => {
  stubApi({
    '/api/learn/wide': () =>
      jsonResponse({ slug: 'wide', markdown: '# Wide\n\n$$\na = b\n$$\n\n$$\nc = d\n$$\n' }),
  });
  // jsdom lays nothing out: the first formula is made wider than its box.
  vi.spyOn(HTMLElement.prototype, 'scrollWidth', 'get').mockImplementation(function (
    this: HTMLElement,
  ) {
    return this.textContent.includes('a') ? 900 : 0;
  });
  vi.spyOn(HTMLElement.prototype, 'clientWidth', 'get').mockReturnValue(300);
  renderWithQuery(<LearnPage slug="wide" />);
  await screen.findByRole('article');
  const [wide, fits] = document.querySelectorAll<HTMLElement>('.katex-display');
  expect(wide).toHaveAttribute('tabindex', '0');
  expect(wide).toHaveAttribute('aria-label', 'Formula, scrolls sideways');
  expect(wide).toHaveAttribute('role', 'group');
  expect(fits).not.toHaveAttribute('tabindex');
});

it('marks a formula again once the fonts load and widen it (V7-7)', async () => {
  stubApi({
    '/api/learn/wide': () => jsonResponse({ slug: 'wide', markdown: '# Wide\n\n$$\na = b\n$$\n' }),
  });
  const fonts = new EventTarget(); // jsdom has no FontFaceSet
  Object.defineProperty(document, 'fonts', { value: fonts, configurable: true });
  // The formula fits until KaTeX's fonts load; the article keeps its size (no resize).
  let wide = false;
  vi.spyOn(HTMLElement.prototype, 'scrollWidth', 'get').mockImplementation(() => (wide ? 900 : 0));
  vi.spyOn(HTMLElement.prototype, 'clientWidth', 'get').mockReturnValue(300);
  try {
    renderWithQuery(<LearnPage slug="wide" />);
    await screen.findByRole('article');
    const formula = document.querySelector<HTMLElement>('.katex-display');
    expect(formula).not.toHaveAttribute('tabindex');
    wide = true;
    fonts.dispatchEvent(new Event('loadingdone'));
    await waitFor(() => {
      expect(formula).toHaveAttribute('tabindex', '0');
    });
  } finally {
    Reflect.deleteProperty(document, 'fonts');
  }
});

it("shows a guide chapter's pictures from the backend, beside the page as on GitHub (UG0)", async () => {
  stubApi({
    '/api/learn/guide-chart': () =>
      jsonResponse({
        slug: 'guide-chart',
        markdown: '# The chart\n\n![The toolbar](img/top-toolbar.png)\n',
      }),
  });
  renderWithQuery(<LearnPage slug="guide-chart" />);
  expect(await screen.findByRole('img', { name: 'The toolbar' })).toHaveAttribute(
    'src',
    '/api/learn/guide/img/top-toolbar.png',
  );
});
