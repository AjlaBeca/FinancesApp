import { test, expect } from '@playwright/test';

test('find a previously bought ingredient and estimate a meal without linking a receipt', async ({ page, request }) => {
  const tx = await (await request.post('/api/transactions', {data:{
    date:'2026-10-05',merchant_id:1,payer_id:1,
    items:[{name:'QA history eggs',quantity:'10',unit:'pcs',total_cents:300,category_id:2}]
  }})).json();
  await page.goto('/#food');
  await page.getByRole('button', { name: 'Meals', exact: true }).click();
  await expect(page.getByText('All up to date')).toBeVisible();
  await page.getByRole('button', {name:'Log a meal'}).click();
  const dialog = page.getByRole('dialog');
  await dialog.getByLabel('Meal name', {exact:true}).fill('QA history breakfast');
  await dialog.getByLabel('Date', {exact:true}).fill('2026-10-06');
  await dialog.getByLabel('Search purchased products', {exact:true}).fill('QA history eggs');
  await dialog.getByRole('button', {name:'Add QA history eggs (pcs)',exact:true}).click();
  await expect(dialog.getByLabel('Ingredient 1 name', {exact:true})).toHaveValue('QA history eggs');
  await dialog.getByLabel('Search purchased products', {exact:true}).fill('QA history eggs');
  await expect(dialog.getByRole('button', {name:'Add QA history eggs (pcs)',exact:true})).toBeDisabled();
  await dialog.getByLabel('Ingredient 1 quantity', {exact:true}).fill('2');
  await dialog.getByRole('button', {name:'Save meal',exact:true}).click();
  await expect(dialog).not.toBeVisible();
  const saved = (await (await request.get('/api/meals')).json()).find((m:any) => m.name === 'QA history breakfast');
  expect(saved.transaction_id).toBeNull();
  expect(saved.cost_cents).toBe(60);
  expect((await (await request.get(`/api/transactions/${tx.id}`)).json()).total_cents).toBe(300);
  await request.delete(`/api/meals/${saved.id}?confirm=true`);
  await request.delete(`/api/transactions/${tx.id}?confirm=true`);
});
