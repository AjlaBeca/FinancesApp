import { test, expect } from '@playwright/test';

test('category icon and uploaded logo persist and can be replaced', async ({ page, request }) => {
  await page.goto('/#settings');
  await expect(page.getByText('All up to date')).toBeVisible();
  await page.getByRole('button', { name: 'Categories', exact: true }).click();
  await page.getByRole('button', { name: 'Add category', exact: true }).click();
  const dialog = page.getByRole('dialog');
  await dialog.getByLabel('Name', { exact: true }).fill('QA Phone bill');
  await dialog.getByRole('button', { name: 'Phone bill', exact: true }).click();
  await dialog.getByLabel('Upload category logo').setInputFiles('static/icon-192.png');
  await expect(dialog.locator('.artwork-preview img')).toBeVisible();
  await dialog.getByRole('button', { name: 'Save category', exact: true }).click();
  await expect(dialog).not.toBeVisible();
  const row = page.getByRole('row').filter({ hasText: 'QA Phone bill' });
  await expect(row.locator('.category-mark img')).toBeVisible();
  await page.reload();
  await expect(page.getByText('All up to date')).toBeVisible();
  await page.getByRole('button', { name: 'Categories', exact: true }).click();
  await expect(row.locator('.category-mark img')).toBeVisible();
  await row.getByRole('button', { name: 'Edit QA Phone bill', exact: true }).click();
  await dialog.getByRole('button', { name: 'Remove logo', exact: true }).click();
  await expect(dialog.getByRole('button', { name: 'Phone bill', exact: true })).toHaveAttribute('aria-pressed','true');
  await dialog.getByRole('button', { name: 'Save category', exact: true }).click();
  await expect(dialog).not.toBeVisible();
  await expect(row.locator('.category-mark img')).toHaveCount(0);
  const categories = await (await request.get('/api/categories')).json();
  const category = categories.find((c:any)=>c.name==='QA Phone bill');
  expect(category.icon).toBe('phone');
  expect(category.image_data).toBeNull();
  await request.delete(`/api/categories/${category.id}?confirm=true`);
});

test('dashboard, every section, dark mode, and responsive layout', async ({ page }) => {
  const errors: string[] = [];
  page.on('pageerror', e => errors.push(e.message));
  await page.goto('/');
  await expect(page.getByText('All up to date')).toBeVisible();
  await expect(page.getByRole('heading', { name: 'Household overview', exact: true })).toBeVisible();
  await expect(page.getByRole('heading', { name: 'Spending over time' })).toBeVisible();
  await page.screenshot({ path: test.info().outputPath('desktop-overview.png'), fullPage: true });
  for (const name of ['Spending', 'Food & meals', 'Analytics', 'Settlements']) {
    await page.getByRole('link', { name, exact: true }).click();
    await expect(page.getByText('All up to date')).toBeVisible();
    await expect(page.locator('main h1')).toBeVisible();
  }
  await page.getByRole('link', { name: 'Settings', exact: true }).click();
  await page.getByRole('button', { name: 'Dark mode', exact: true }).click();
  await expect(page.locator('html')).toHaveAttribute('data-theme', 'dark');
  await page.getByRole('link', { name: 'Overview', exact: true }).click();
  await page.screenshot({ path: test.info().outputPath('dark-overview.png'), fullPage: true });
  await page.setViewportSize({ width: 390, height: 844 });
  await page.reload();
  await expect(page.getByText('All up to date')).toBeVisible();
  const widths = await page.evaluate(() => [document.documentElement.scrollWidth, window.innerWidth]);
  expect(widths[0]).toBeLessThanOrEqual(widths[1]);
  await page.screenshot({ path: test.info().outputPath('mobile-overview.png'), fullPage: true });
  await page.getByRole('button', { name: 'Add spending', exact: true }).click();
  await expect(page.getByRole('dialog')).toBeVisible();
  await page.getByRole('button', { name: 'Cancel', exact: true }).click();
  expect(errors).toEqual([]);
});

test('section switches reuse loaded data and keep the header and chart steady', async ({ page }) => {
  await page.goto('/');
  await expect(page.getByText('All up to date')).toBeVisible();
  const requests: string[] = [];
  page.on('request', request => {
    const url = new URL(request.url());
    if (url.pathname.startsWith('/api/')) requests.push(url.pathname);
  });
  const navigation = page.getByRole('navigation', { name: 'Main navigation' });
  await navigation.getByRole('link', { name: 'Analytics' }).click();
  await expect(page.getByRole('heading', { name: 'Monthly spending' })).toBeVisible();
  expect(requests).toEqual(['/api/analytics/summary']);

  const header = page.locator('.topbar');
  const scroll = page.locator('.content-scroll');
  const headerTop = () => header.evaluate(element => element.getBoundingClientRect().top);
  const originalTop = await headerTop();
  await scroll.evaluate(element => element.scrollTo(0, 400));
  await expect.poll(() => scroll.evaluate(element => element.scrollTop)).toBeGreaterThan(0);
  expect(await headerTop()).toBe(originalTop);

  let release!: () => void;
  const delay = new Promise<void>(resolve => { release = resolve; });
  await page.route('**/api/analytics/summary?*', async route => {
    await delay;
    await route.continue();
  });
  try {
    await page.getByRole('button', { name: 'Weekly', exact: true }).click();
    await expect(page.getByText('Updating…', { exact: true })).toBeVisible();
    await expect(page.locator('.trend-chart')).toBeVisible();
    await expect(page.getByRole('region', { name: 'Spending by person' })).toBeVisible();
  } finally {
    release();
  }
  await expect(page.getByRole('heading', { name: 'Weekly spending' })).toBeVisible();
  await navigation.getByRole('link', { name: 'Overview' }).click();
  await expect(page.getByRole('heading', { name: 'Spending over time' })).toBeVisible();
  await navigation.getByRole('link', { name: 'Analytics' }).click();
  await expect(page.getByRole('heading', { name: 'Monthly spending' })).toBeVisible();
  expect(requests).toEqual(['/api/analytics/summary', '/api/analytics/summary']);
  expect(await scroll.evaluate(element => element.scrollTop)).toBe(0);
});

test('quick spending, exact custom split, edit, archive, restore, delete', async ({ page, request }) => {
  await page.goto('/');
  await expect(page.getByText('All up to date')).toBeVisible();
  await page.getByRole('button', { name: 'Add spending', exact: true }).click();
  const dialog = page.getByRole('dialog');
  await dialog.getByLabel('Merchant', { exact: true }).fill('QA grocery shop');
  await dialog.getByLabel('Amount', { exact: true }).fill('10.01');
  await dialog.getByRole('button', { name: 'Custom %', exact: true }).click();
  await dialog.getByLabel("Ajla's share (%)").fill('33.33');
  await dialog.getByRole('button', { name: 'Save spending', exact: true }).click();
  await expect(dialog).not.toBeVisible();
  let rows = await (await request.get('/api/transactions')).json();
  const created = rows.find((r: any) => r.merchant === 'QA grocery shop');
  expect(created.total_cents).toBe(1001);
  expect(created.allocations.map((a: any) => a.amount_cents)).toEqual([334, 667]);
  await page.getByRole('link', { name: 'Spending', exact: true }).click();
  const row = page.getByRole('row').filter({ hasText: 'QA grocery shop' });
  await row.getByRole('button', { name: 'Edit QA grocery shop spending' }).click();
  await dialog.getByLabel('Amount', { exact: true }).fill('20.00');
  await dialog.getByRole('button', { name: '50 / 50', exact: true }).click();
  await dialog.getByRole('button', { name: 'Save changes' }).click();
  await expect(dialog).not.toBeVisible();
  await expect(row).toContainText('€20.00');
  await row.getByRole('button', { name: 'Archive spending', exact: true }).click();
  await expect(row).toHaveCount(0);
  await page.getByLabel('Archived', { exact: true }).check();
  await expect(row).toBeVisible();
  await row.getByRole('button', { name: 'Restore spending' }).click();
  await expect(row).toHaveCount(0);
  await page.getByLabel('Archived', { exact: true }).uncheck();
  await expect(row).toBeVisible();
  await row.getByRole('button', { name: 'Delete spending' }).click();
  await expect(page.getByRole('heading', { name: 'Permanently delete this record?' })).toBeVisible();
  await page.getByRole('button', { name: 'Confirm', exact: true }).click();
  await expect(row).toHaveCount(0);
  expect((await request.get(`/api/transactions/${created.id}`)).status()).toBe(404);
});

test('logging a meal does not create spending and calendar filters transactions', async ({ page, request }) => {
  await page.goto('/#food');
  await page.getByRole('button', { name: 'Meals', exact: true }).click();
  await expect(page.getByText('All up to date')).toBeVisible();
  const before = await (await request.get('/api/transactions')).json();
  await expect(page.getByRole('button', { name: 'Recipes', exact: true })).toHaveCount(0);
  await page.getByRole('button', { name: 'Log a meal', exact: true }).click();
  const dialog = page.getByRole('dialog');
  await dialog.getByLabel('Meal name', { exact: true }).fill('QA logged meal');
  await dialog.getByRole('button', { name: 'Save meal', exact: true }).click();
  await expect(page.getByRole('dialog')).not.toBeVisible();
  const after = await (await request.get('/api/transactions')).json();
  expect(after.length).toBe(before.length);
  await expect(page.getByRole('heading', { name: 'QA logged meal', exact: true })).toBeVisible();
  await page.getByRole('link', { name: 'Spending', exact: true }).click();
  await page.getByRole('button', { name: 'Calendar', exact: true }).click();
  await page.locator('.calendar-days button').first().click();
  await expect(page.getByRole('button', { name: 'Show all days' })).toBeVisible();
  await page.getByRole('button', { name: 'Show all days' }).click();
});

test('spending opens directly to purchases and settlement updates balance', async ({ page }) => {
  await page.goto('/#spending');
  await expect(page.getByText('All up to date')).toBeVisible();
  await expect(page.getByLabel('Search spending')).toBeVisible();
  await expect(page.getByRole('button', { name: /recurring expense/i })).toHaveCount(0);
  await page.getByRole('button', { name: 'Filters', exact: true }).click();
  await expect(page.getByLabel('Transaction type')).toHaveCount(0);
  const dialog = page.getByRole('dialog');
  await page.getByRole('link', { name: 'Settlements', exact: true }).click();
  await expect(page.getByText('All up to date')).toBeVisible();
  await page.getByRole('button', { name: 'Record a settlement' }).click();
  await dialog.getByRole('button', { name: 'Save settlement' }).click();
  await expect(dialog).not.toBeVisible();
  await expect(page.getByRole('heading', { name: 'You’re all square.' })).toBeVisible();
});

test('merchant suggestions and item totals update while entering spending', async ({ page, request }) => {
  await page.goto('/');
  await expect(page.getByText('All up to date')).toBeVisible();
  await page.getByRole('button', { name: 'Add spending', exact: true }).click();
  const dialog = page.getByRole('dialog');
  await dialog.getByLabel('Merchant', { exact: true }).fill('BIPA');
  await expect(dialog.getByLabel('Category', { exact: true }).locator('option:checked')).toContainText('Personal care');
  await dialog.getByLabel('Merchant', { exact: true }).fill('Hofer');
  await expect(dialog.getByLabel('Category', { exact: true }).locator('option:checked')).toContainText('Groceries');
  await dialog.getByRole('button', { name: 'Add individual items' }).click();
  await dialog.getByLabel('Item 1 name', { exact: true }).fill('QA eggs');
  const quantity = dialog.getByLabel('Item 1 quantity', { exact: true });
  await quantity.fill('750');
  await quantity.press('ArrowUp');
  await expect(quantity).toHaveValue('751');
  await quantity.press('ArrowDown');
  await expect(quantity).toHaveValue('750');
  await quantity.fill('10');
  await dialog.getByLabel('Item 1 total price', { exact: true }).fill('2.49');
  await expect(dialog.locator('.breakdown-total')).toContainText('2.49');
  await dialog.getByRole('button', { name: 'Another item' }).click();
  await dialog.getByLabel('Item 2 name', { exact: true }).fill('QA milk');
  await dialog.getByLabel('Item 2 unit', { exact: true }).selectOption('L');
  await dialog.getByLabel('Item 2 total price', { exact: true }).fill('1.39');
  await expect(dialog.locator('.breakdown-total')).toContainText('3.88');
  await dialog.getByRole('button', { name: 'Save spending', exact: true }).click();
  await expect(dialog).not.toBeVisible();
  const tx = await (await request.get('/api/transactions?search=QA eggs')).json();
  expect(tx[0].total_cents).toBe(388);
  expect(tx[0].items.length).toBe(2);
});

test('backup restore requires confirmation and restores the entire dataset', async ({ page, request }) => {
  const backup = await (await request.get('/api/export/json')).json();
  const marker = await (await request.post('/api/merchants', { data: { name: 'QA after backup' } })).json();
  await page.goto('/#settings');
  await expect(page.getByText('All up to date')).toBeVisible();
  await page.getByRole('button', { name: 'Export & backup', exact: true }).click();
  await page.getByLabel('Choose backup file').setInputFiles({name:'household.json',mimeType:'application/json',buffer:Buffer.from(JSON.stringify(backup))});
  await page.getByRole('button', { name: 'Restore backup', exact: true }).click();
  await expect(page.getByRole('heading', { name: 'Replace all household data?' })).toBeVisible();
  expect((await (await request.get('/api/merchants')).json()).some((m:any)=>m.id===marker.id)).toBeTruthy();
  await page.getByRole('button', { name: 'Confirm', exact: true }).click();
  await expect(page.getByRole('dialog')).not.toBeVisible();
  await expect(page.getByRole('status')).toContainText('Backup restored successfully.');
  expect((await (await request.get('/api/merchants')).json()).some((m:any)=>m.id===marker.id)).toBeFalsy();
});


test('Food opens to Purchase patterns and loads Meals on demand', async ({ page }) => {
  const kitchenRequests: string[] = [];
  page.on('request', request => {
    const path = new URL(request.url()).pathname;
    if (['/api/meals','/api/recipes','/api/inventory','/api/prices','/api/purchase-patterns'].includes(path)) kitchenRequests.push(path);
  });
  await page.goto('/');
  await expect(page.getByText('All up to date')).toBeVisible();
  await expect(page.getByRole('heading', { name: 'Spending over time' })).toBeVisible();
  expect(kitchenRequests).toEqual([]);
  await page.getByRole('link', { name: 'Food & meals', exact: true }).click();
  await expect(page.getByText('All up to date')).toBeVisible();
  await expect(page.getByRole('heading', { name: 'Purchase patterns' })).toBeVisible();
  await expect(page.locator('.section-toolbar .tabs button')).toHaveText(['Purchase patterns', 'Meals', 'Price history']);
  expect(kitchenRequests).toEqual(['/api/purchase-patterns']);
  await page.getByRole('button', { name: 'Meals', exact: true }).click();
  await page.getByRole('button', { name: 'Log a meal', exact: true }).click();
  await expect(page.getByRole('dialog').getByLabel('Meal name')).toBeVisible();
  expect(kitchenRequests.toSorted()).toEqual(['/api/meals','/api/prices','/api/purchase-patterns']);
  await page.getByRole('dialog').getByRole('button', { name: 'Cancel', exact: true }).click();
  await page.getByRole('link', { name: 'Overview', exact: true }).click();
  await expect(page.getByText('All up to date')).toBeVisible();
  kitchenRequests.length=0;
  await page.goBack();
  await expect(page.getByText('All up to date')).toBeVisible();
  await expect(page.getByRole('heading', { name: 'Purchase patterns' })).toBeVisible();
  expect(kitchenRequests).toEqual([]);
});
