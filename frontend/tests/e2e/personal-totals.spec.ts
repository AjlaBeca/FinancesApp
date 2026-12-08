import { expect, test } from '@playwright/test';

test('personal totals follow the chosen person and month', async ({ page, request }) => {
  for (const date of ['2089-04-01', '2089-10-01', '2090-01-01']) {
    const response = await request.post('/api/personal-expenses', {
      data: { user_id: 2, name: 'QA history', date, amount_cents: 2000 }
    });
    expect(response.ok()).toBeTruthy();
  }
  await page.goto('/');
  await page.getByRole('link', { name: 'Personal totals' }).click();
  await expect(page.getByRole('heading', { name: 'Personal totals', exact: true })).toBeVisible();
  const month = page.getByLabel('Select month');
  await month.fill('2090-02');
  const february = page.getByRole('region', { name: "Faris's spending in February 2090" });
  const comparison = page.getByRole('region', { name: "Faris's monthly spending comparison" });
  await page.getByRole('button', { name: 'Faris', exact: true }).click();
  await expect(february).toBeVisible();

  await page.getByRole('button', { name: 'Add expense', exact: true }).click();
  const dialog = page.getByRole('dialog');
  const date = dialog.getByLabel('Date', { exact: true });
  await expect(date).toHaveValue('01/02/2090');
  await expect(dialog.getByRole('button', { name: 'Open calendar' })).toBeVisible();
  await dialog.getByLabel('Expense name').fill('QA trip');
  await dialog.getByLabel('Amount (€)').fill('125,50');
  await date.fill('31/02/2090');
  await dialog.getByRole('button', { name: 'Save expense' }).click();
  await expect(dialog.getByRole('alert')).toContainText('Enter a valid date in DD/MM/YYYY format.');
  await date.fill('13/02/2090');
  await dialog.getByRole('button', { name: 'Save expense' }).click();
  await expect(february).toContainText('€125.50');
  await expect(comparison).toContainText('€105.50 more than January 2090');
  const range = comparison.getByLabel('Spending chart period');
  await expect(range).toHaveValue('3');
  await expect(comparison.getByRole('button')).toHaveCount(2);
  await range.selectOption({ label: 'Last 6 months' });
  await expect(comparison.getByRole('button', { name: /Oct 2089/ })).toBeVisible();
  await expect(comparison.getByRole('button')).toHaveCount(3);
  await range.selectOption({ label: 'Last year' });
  await expect(comparison.getByRole('button', { name: /Apr 2089/ })).toBeVisible();
  await expect(comparison.getByRole('button')).toHaveCount(4);
  await expect(comparison.getByRole('button', { name: 'Feb 2090: €125.50' })).toHaveAttribute('aria-current', 'true');
  await expect(page.getByText('QA trip', { exact: true })).toBeVisible();
  await page.getByRole('button', { name: 'Ajla', exact: true }).click();
  await expect(page.getByRole('region', { name: "Ajla's monthly spending comparison" })).toContainText('No recorded spending in this range.');
  await expect(page.getByText('QA trip', { exact: true })).toHaveCount(0);

  await page.getByRole('button', { name: 'Faris', exact: true }).click();
  await page.getByRole('button', { name: 'Next month' }).click();
  await expect(month).toHaveValue('2090-03');
  await expect(page.getByRole('region', { name: "Faris's spending in March 2090" })).toContainText('€0.00');
  await expect(comparison).not.toContainText('less than February 2090');
  await comparison.getByRole('button', { name: 'Feb 2090: €125.50' }).click();
  await expect(month).toHaveValue('2090-02');
  await page.getByRole('button', { name: 'Edit QA trip' }).click();
  await expect(date).toHaveValue('13/02/2090');
  await dialog.getByLabel('Amount (€)').fill('130.00');
  await dialog.getByRole('button', { name: 'Save expense' }).click();
  await expect(february).toContainText('€130.00');
  await expect(comparison.getByRole('button', { name: 'Feb 2090: €130.00' })).toBeVisible();
  await page.getByRole('button', { name: 'Delete QA trip' }).click();
  await dialog.getByRole('button', { name: 'Delete expense', exact: true }).click();
  await expect(page.getByText('No additional expenses this month.')).toBeVisible();
  await expect(february).toContainText('€0.00');
  await expect(comparison.getByRole('button', { name: /Feb 2090/ })).toHaveCount(0);
});
