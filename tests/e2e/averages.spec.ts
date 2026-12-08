import { test, expect } from '@playwright/test';

test('spending forms omit optional details and preserve existing ones on edit', async ({ page, request }) => {
  await page.goto('/#spending');
  await expect(page.getByText('All up to date')).toBeVisible();
  await page.getByRole('button', { name: 'Add spending', exact: true }).click();
  const dialog = page.getByRole('dialog');
  await expect(dialog.getByText('Optional details', { exact: true })).toHaveCount(0);
  await expect(dialog.getByLabel('Exclude from averages')).toHaveCount(0);
  const date = await dialog.getByLabel('Date', { exact: true }).inputValue();
  await dialog.getByRole('button', { name: 'Cancel' }).click();

  const merchant = await (await request.post('/api/merchants', { data: { name: 'QA university tuition' } })).json();
  const details = { time: '14:30', location: 'Vienna', notes: 'Tuition receipt', exclude_from_averages: true };
  const created = await request.post('/api/transactions', {
    data: { date, merchant_id: merchant.id, category_id: 2, payer_id: 1, total_cents: 60000, ...details }
  });
  expect(created.ok()).toBeTruthy();
  const transaction = `/api/transactions/${(await created.json()).id}`;
  try {
    await page.reload();
    const row = page.getByRole('row').filter({ hasText: 'QA university tuition' });
    await expect(row).toContainText('Excluded from averages');
    await row.getByRole('button', { name: 'Edit QA university tuition spending' }).click();
    await expect(dialog.getByText('Optional details', { exact: true })).toHaveCount(0);
    await dialog.getByLabel('Amount', { exact: true }).fill('610.00');
    await dialog.getByRole('button', { name: 'Save changes', exact: true }).click();
    await expect(dialog).not.toBeVisible();
    await expect(row).toContainText('Excluded from averages');
    expect(await (await request.get(transaction)).json()).toMatchObject({ total_cents: 61000, ...details });
  } finally {
    await request.delete(transaction + '?confirm=true');
  }
});
