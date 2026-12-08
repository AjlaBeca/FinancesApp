import { test, expect } from '@playwright/test';

test('meal uses selected purchase items and partial quantities', async ({ page, request }) => {
  const tx = await (await request.post('/api/transactions', { data: {
    date:'2026-10-05', merchant_id:1, payer_id:1,
    items:[{name:'QA eggs',quantity:'10',unit:'pcs',total_cents:300,category_id:2},
      {name:'QA rolls',quantity:'4',unit:'pcs',total_cents:200,category_id:2},
      {name:'QA other',quantity:'1',unit:'pcs',total_cents:2200,category_id:10}]
  }})).json();
  await page.goto('/#food');
  await page.getByRole('button', { name: 'Meals', exact: true }).click();
  await expect(page.getByText('All up to date')).toBeVisible();
  await page.getByRole('button', {name:'Log a meal'}).click();
  const dialog = page.getByRole('dialog');
  await dialog.getByLabel('Meal name', {exact:true}).fill('QA selected breakfast');
  await dialog.getByText('Use a known meal cost or link spending', {exact:true}).click();
  await dialog.getByLabel('Link a purchase').selectOption(String(tx.id));
  await dialog.getByRole('checkbox', {name:/QA eggs/}).check();
  await dialog.getByRole('checkbox', {name:/QA rolls/}).check();
  await expect(dialog.locator('.selected-cost')).toContainText('5.00');
  const quantity = dialog.getByLabel('Ingredient 1 quantity', { exact: true });
  await quantity.fill('0.75');
  await quantity.press('ArrowUp');
  await expect(quantity).toHaveValue('1.75');
  await quantity.press('ArrowDown');
  await expect(quantity).toHaveValue('0.75');
  await expect(quantity).toHaveJSProperty('validationMessage', '');
  await quantity.fill('2');
  await expect(dialog.locator('.selected-cost')).toContainText('2.60');
  await dialog.getByRole('button', {name:'Save meal',exact:true}).click();
  await expect(dialog).not.toBeVisible();
  const meals = await (await request.get('/api/meals')).json();
  const saved = meals.find((m:any) => m.name === 'QA selected breakfast');
  expect(saved.cost_cents).toBe(260);
  expect(saved.ingredients.map((i:any) => i.purchase_item_id)).toEqual([tx.items[0].id,tx.items[1].id]);
  expect((await (await request.get(`/api/transactions/${tx.id}`)).json()).total_cents).toBe(2700);

  const log = page.getByRole('region', { name: 'Meal log' });
  const entry = log.getByRole('article', { name: 'QA selected breakfast' });
  const expand = entry.getByRole('button', { name: 'QA selected breakfast' });
  await expect(entry.getByText('€2.60', { exact: true })).toBeVisible();
  await expect(entry.getByText('QA eggs', { exact: true })).toHaveCount(0);
  await expand.click();
  await expect(expand).toHaveAttribute('aria-expanded', 'true');
  await expect(entry.getByText('QA eggs', { exact: true })).toBeVisible();
  await expect(entry.getByText('Estimated cost by person')).toBeVisible();
  await entry.getByRole('button', { name: 'Edit record' }).click();
  await expect(dialog.getByLabel('Meal name', { exact: true })).toHaveValue('QA selected breakfast');
  await dialog.getByRole('button', { name: 'Cancel', exact: true }).click();
  await entry.getByRole('button', { name: 'Archive record' }).click();
  await expect(entry).toHaveCount(0);
  await log.getByLabel('Archived', { exact: true }).check();
  await entry.getByRole('button', { name: 'Restore record' }).click();
  await expect(entry).toHaveCount(0);
  await log.getByLabel('Archived', { exact: true }).uncheck();
  await expect(entry).toBeVisible();
});
