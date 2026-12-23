"""FL1: the walk's symbol menu, the window's title, a chart of the grid from the menu, the editor's width."""
E = '/home/user/trade-nig-view/frontend/e2e/'
def sub(name, pairs):
    p = E + name; s = open(p, encoding='utf-8').read()
    for a, b in pairs:
        assert s.count(a) == 1, (name, s.count(a), a[:100])
        s = s.replace(a, b)
    open(p, 'w', encoding='utf-8').write(s)

sub('guideWalk.ts', [("""    await collect(view);
    for (const tab of await region.getByRole('tab').all()) {
""", """    await collect(view);
    // A symbol's menu (FL1), on one of the movers.
    if (view === 'Markets')
      await visit('the symbol menu', () =>
        region
          .getByRole('region', { name: 'Movers' })
          .getByRole('button', { name: 'AAPL', exact: true })
          .click({ button: 'right' }),
      );
    for (const tab of await region.getByRole('tab').all()) {
""")])
sub('smoke.spec.ts', [("""  await expect(field(page, 'O')).toHaveText(price(last.open));

""", """  await expect(field(page, 'O')).toHaveText(price(last.open));
  // The window's title says the same price (FL1).
  await expect
    .poll(() => page.title())
    .toMatch(new RegExp(`^AAPL ${price(last.close)} [+−][\\\\d.]+% · ChartLab$`));

""")])
sub('strategy.spec.ts', [("""  await page.screenshot({ path: 'test-results/strategy-editor.png' });
""", """  await page.screenshot({ path: 'test-results/strategy-editor.png' });
  // Every field stays inside the panel (FL1).
  expect(
    await tab.evaluate((panel) =>
      [panel, ...panel.querySelectorAll('*')].filter(
        (e) => e.scrollWidth > e.clientWidth + 1 && getComputedStyle(e).overflowX === 'auto',
      ).length,
    ),
  ).toBe(0);
""")])
