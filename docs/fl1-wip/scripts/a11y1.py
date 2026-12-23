p = '/home/user/trade-nig-view/frontend/e2e/a11y.spec.ts'
s = open(p, encoding='utf-8').read()
def sub(a, b):
    global s
    assert s.count(a) == 1, (s.count(a), a[:80])
    s = s.replace(a, b)
sub("""  await markets.getByRole('combobox', { name: 'Period' }).selectOption('1Y');
  await expectAccessible(page, 'markets: a year, by volume');
});
""", """  await markets.getByRole('combobox', { name: 'Period' }).selectOption('1Y');
  await expectAccessible(page, 'markets: a year, by volume');
  // FL1: a symbol's menu.
  await markets
    .getByRole('region', { name: 'Movers' })
    .getByRole('button', { name: 'AAPL', exact: true })
    .click({ button: 'right' });
  await expect(page.getByRole('menu', { name: 'Symbol' })).toBeVisible();
  await expectAccessible(page, 'markets: the symbol menu');
});

// FL1 (ADR 0245): the pages of the rail with the parts this round changed.
test('Today, a rule row, a term’s definition, the changed settings and the holdings', async ({
  page,
}) => {
  test.setTimeout(120_000);
  await seedLedger(page);
  await page.getByRole('button', { name: 'Open today' }).click();
  await expect(page.getByRole('group', { name: /^Movers · / })).toBeVisible();
  await expectAccessible(page, 'today');

  await openTab(page, 'Screener');
  const screener = page.getByRole('region', { name: 'Screener' });
  await screener.getByRole('combobox', { name: 'Row 1.1: operator' }).selectOption('<');
  await screener.getByRole('checkbox', { name: 'Row 1.1: stays true until' }).check();
  await screener.getByRole('button', { name: 'Run screen' }).click();
  await expect(screener.getByRole('table', { name: 'Screen results' })).toBeVisible();
  await expectAccessible(page, 'screener: a rule row and its results');

  await openTab(page, 'Portfolio');
  await expect(page.getByRole('table', { name: /^Holdings/ })).toBeVisible();
  await expectAccessible(page, 'portfolio: the holdings');

  await page.getByRole('button', { name: 'Sectors', exact: true }).click();
  const sectors = page.getByRole('region', { name: 'Sectors', exact: true });
  await sectors.getByRole('tab', { name: 'Residuals' }).click();
  await sectors.getByRole('link', { name: 'Half-life' }).focus();
  await expect(page.getByRole('tooltip').filter({ hasText: /half/i })).toBeVisible();
  await expectAccessible(page, 'a term’s definition');

  await page.getByRole('button', { name: 'Settings', exact: true }).click();
  const settings = page.getByRole('dialog', { name: 'Settings' });
  await settings.getByRole('tab', { name: 'Appearance' }).click();
  await settings.getByRole('combobox', { name: 'Density' }).selectOption('comfortable');
  await settings.getByRole('checkbox', { name: 'Changed only' }).check();
  await expect(settings.getByRole('button', { name: 'Reset Density' })).toBeVisible();
  await expectAccessible(page, 'settings: changed only');
});
""")
sub("""  openTab,
} from './fixtures.ts';
""", """  openTab,
} from './fixtures.ts';
import { seedLedger } from './ledgerSeed.ts';
""")
open(p, 'w', encoding='utf-8').write(s)
