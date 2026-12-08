import { test, expect } from '@playwright/test';

test('groups repeat purchases by receipt and combines compatible units', async ({ page, request }) => {
  const ids: number[] = [];
  const addRice = async (date: string, items: Array<[string, string, string, number]>) => {
    const response = await request.post('/api/transactions', { data: {
      date, merchant_id: 1, payer_id: 1, exclude_from_averages: true,
      items: items.map(([name, quantity, unit, total_cents]) => ({ name, quantity, unit, total_cents, category_id: 2 }))
    } });
    expect(response.ok()).toBeTruthy();
    const { id } = await response.json();
    ids.push(id);
    return id;
  };
  try {
    await addRice('2020-01-05', [['QA pattern rice', '500', 'g', 200], ['QA pattern rice', '1', 'pack', 100]]);
    await addRice('2020-02-06', [['QA  Pattern Rice', '1', 'kg', 400]]);
    const archived = await addRice('2020-03-01', [['QA pattern rice', '5', 'kg', 800]]);
    expect((await request.patch(`/api/transactions/${archived}/archive`)).ok()).toBeTruthy();
    await page.goto('/#food');
    await page.getByRole('searchbox', { name: 'Product' }).fill('QA pattern rice');
    const product = page.getByRole('row').filter({ has: page.getByRole('button', { name: /QA\s+Pattern Rice/ }) });
    await expect(product.getByRole('cell').nth(1)).toHaveText('2');
    await expect(product.getByRole('cell').nth(2)).toHaveText('1.5 kg + 1 pack');
    await expect(product.getByRole('cell').nth(3)).toHaveText('€7.00');
    await product.getByRole('button').click();
    await expect(page.getByText('February 2020', { exact: true })).toBeVisible();
    await expect(page.getByText('January 2020', { exact: true })).toBeVisible();
    await page.getByRole('combobox', { name: 'Period', exact: true }).selectOption({ label: 'Last 12 months' });
    await expect(page.getByRole('heading', { name: 'No matching products' })).toBeVisible();
    await expect(page.getByRole('button', { name: 'Inventory', exact: true })).toHaveCount(0);
  } finally {
    for (const id of ids) await request.delete(`/api/transactions/${id}?confirm=true`);
  }
});

test('paginates products and resets the page when the results change', async ({ page }) => {
  const products = Array.from({ length: 27 }, (_, index) => ({
    key: `product-${index + 1}`,
    name: `Product ${index + 1}`,
    receipt_count: 27 - index,
    quantities: [{ unit: 'pcs', quantity: 1 }],
    total_cents: (index + 1) * 100,
    last_purchased: '2026-10-05',
    months: []
  }));
  await page.route('**/api/purchase-patterns*', route => route.fulfill({ json: products }));
  await page.goto('/#food');

  const next = page.getByRole('button', { name: 'Next purchase patterns page' });
  const previous = page.getByRole('button', { name: 'Previous purchase patterns page' });
  await expect(previous).toBeDisabled();
  await expect(page.getByText('1–10 of 27 products', { exact: true })).toBeVisible();
  await expect(page.getByRole('button', { name: 'Product 1', exact: true })).toBeVisible();
  await next.click();
  await expect(page.getByText('11–20 of 27 products', { exact: true })).toBeVisible();
  await expect(page.getByRole('button', { name: 'Product 1', exact: true })).toHaveCount(0);
  await next.click();
  await expect(next).toBeDisabled();
  await expect(page.getByText('21–27 of 27 products', { exact: true })).toBeVisible();
  await previous.click();
  await expect(page.getByText('Page 2 of 3', { exact: true })).toBeVisible();

  await page.getByLabel('Purchase patterns rows per page').selectOption('25');
  await expect(page.getByText('1–25 of 27 products', { exact: true })).toBeVisible();
  await next.click();
  await expect(page.getByText('26–27 of 27 products', { exact: true })).toBeVisible();
  await page.getByRole('combobox', { name: 'Sort by' }).selectOption('spending');
  await expect(page.getByText('1–25 of 27 products', { exact: true })).toBeVisible();
  await next.click();
  await page.getByRole('searchbox', { name: 'Product' }).fill('Product 27');
  await expect(page.getByText('Page 1 of 1', { exact: true })).toBeVisible();
  await expect(page.getByRole('button', { name: 'Product 27', exact: true })).toBeVisible();
});

test('purchase patterns loads independently of meals and other household data', async ({ page }) => {
  let releaseMeals!: () => void;
  const delayedMeals = new Promise<void>(resolve => { releaseMeals = resolve; });
  await page.route('**/api/meals', async route => {
    await delayedMeals;
    await route.fulfill({ json: [] });
  });
  await page.goto('/');
  await expect(page.getByText('All up to date')).toBeVisible();
  const requests: string[] = [];
  page.on('request', request => {
    const url = new URL(request.url());
    if (url.pathname.startsWith('/api/')) requests.push(url.pathname);
  });

  try {
    await page.getByRole('link', { name: 'Food & meals', exact: true }).click();
    await expect(page.getByRole('columnheader', { name: 'Last bought' })).toBeVisible();
    expect(requests).toEqual(['/api/purchase-patterns']);
    await page.getByRole('button', { name: 'Meals', exact: true }).click();
    await expect(page.getByText('Loading meals…')).toBeVisible();
    await page.getByRole('button', { name: 'Purchase patterns', exact: true }).click();
    await expect(page.getByRole('columnheader', { name: 'Last bought' })).toBeVisible();
    await page.getByRole('combobox', { name: 'Period' }).selectOption({ label: 'Last 12 months' });
    await expect(page.getByText('All up to date')).toBeVisible();
    expect(requests.toSorted()).toEqual(['/api/meals', '/api/purchase-patterns', '/api/purchase-patterns']);
  } finally {
    releaseMeals();
  }
  await expect(page.getByRole('heading', { name: 'Purchase patterns' })).toBeVisible();
  await page.getByRole('button', { name: 'Price history', exact: true }).click();
  await expect(page.getByRole('heading', { name: 'The price of everyday things' })).toBeVisible();
  expect(requests.at(-1)).toBe('/api/prices');
  const requestCount = requests.length;
  await page.getByRole('button', { name: 'Purchase patterns', exact: true }).click();
  await expect(page.getByRole('columnheader', { name: 'Last bought' })).toBeVisible();
  expect(requests).toHaveLength(requestCount);
});

test('refreshes preloaded purchase patterns after saving a receipt', async ({ page, request }) => {
  const preload = page.waitForResponse('**/api/purchase-patterns');
  await page.goto('/#food');
  await preload;
  await page.getByRole('button', { name: 'Meals', exact: true }).click();
  await page.getByRole('button', { name: 'Add spending', exact: true }).click();
  const dialog = page.getByRole('dialog');
  await dialog.getByLabel('Merchant', { exact: true }).fill('QA patterns shop');
  await dialog.getByRole('button', { name: /Add individual items/ }).click();
  await dialog.getByLabel('Item 1 name').fill('QA cached patterns item');
  await dialog.getByLabel('Item 1 total price').fill('2.34');
  const updated = page.waitForResponse('**/api/purchase-patterns');
  const receipt = page.waitForResponse(response => response.url().endsWith('/api/transactions') && response.request().method() === 'POST');
  await dialog.getByRole('button', { name: 'Save spending', exact: true }).click();
  const { id } = await (await receipt).json();
  expect(id).toBeTruthy();
  try {
    expect((await updated).ok()).toBeTruthy();
    await expect(dialog).not.toBeVisible();
    await page.getByRole('button', { name: 'Purchase patterns', exact: true }).click();
    await page.getByRole('searchbox', { name: 'Product' }).fill('QA cached patterns item');
    await expect(page.getByRole('row').filter({ hasText: 'QA cached patterns item' })).toContainText('€2.34');
  } finally {
    await request.delete(`/api/transactions/${id}?confirm=true`);
  }
});
