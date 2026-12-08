import { test, expect } from '@playwright/test';

test('compares each month’s shares in the stacked chart and table', async ({ page, request }) => {
  const ids: number[] = [];
  try {
    const purchases = [
      { date: '2021-01-10', total_cents: 20000, payer_id: 2, split: { mode: 'equal' } },
      { date: '2021-03-20', total_cents: 1000, payer_id: 1, split: { mode: 'percent', ajla: 25 }, exclude_from_averages: true }
    ];
    for (const purchase of purchases) {
      const response = await request.post('/api/transactions', { data: {
        ...purchase, merchant_id: 1, category_id: 2
      } });
      expect(response.ok()).toBeTruthy();
      ids.push((await response.json()).id);
    }
    await page.goto('/#analytics');
    const period = page.getByLabel('Analytics period');
    const shares = page.getByRole('region', { name: 'Spending by person' });
    await expect(period).toHaveValue('recent');
    await expect(page.getByRole('heading', { name: 'Monthly spending' })).toBeVisible();
    await expect(shares.getByRole('row')).toHaveCount(13);

    await period.selectOption('2021');
    await expect(page.getByText(/per month on average across 12 months/)).toHaveText('€16.67 per month on average across 12 months');
    await expect(page.getByText('€10.00 excluded from averages', { exact: true })).toBeVisible();
    const january = shares.getByRole('row').filter({ hasText: 'January 2021' });
    const february = shares.getByRole('row').filter({ hasText: 'February 2021' });
    const march = shares.getByRole('row').filter({ hasText: 'March 2021' });
    await expect(january.getByRole('cell')).toHaveText(['€100.00', '€100.00', '€200.00']);
    await expect(february.getByRole('cell')).toHaveText(['€0.00', '€0.00', '€0.00']);
    await expect(march.getByRole('cell')).toHaveText(['€2.50', '€7.50', '€10.00']);
    const display = page.getByRole('group', { name: 'Bar display' });
    const chart = page.locator('.trend-chart');
    await expect(display.getByRole('button', { name: 'By person' })).toHaveAttribute('aria-pressed', 'true');
    const fills = await chart.locator('rect.allocation-bar').evaluateAll(bars => bars.map(bar => getComputedStyle(bar).fill));
    expect(new Set(fills).size).toBe(2);
    const marchBar = chart.getByRole('button', { name: /Mar 2021.*Ajla €2\.50.*Faris €7\.50/ });
    await marchBar.focus();
    const tooltip = page.getByRole('tooltip');
    await expect(tooltip).toContainText('Ajla€2.50');
    await expect(tooltip).toContainText('Faris€7.50');
    await expect(tooltip).toContainText('Used for averages€0.00');
    await display.getByRole('button', { name: 'Total' }).click();
    await expect(chart.locator('rect.allocation-bar')).toHaveCount(0);
    await marchBar.hover();
    await expect(tooltip).toContainText('Total€10.00');
    await january.getByRole('button').click();
    await expect(period).toHaveValue('custom');
    await expect(page.getByRole('heading', { name: 'Daily spending' })).toBeVisible();
    await expect(page.getByText('per month on average')).toHaveCount(0);
    await expect(shares.getByRole('rowheader')).toHaveText('January 2021');
    await expect(shares.getByRole('cell')).toHaveText(['€100.00', '€100.00', '€200.00']);
  } finally {
    for (const id of ids) await request.delete(`/api/transactions/${id}?confirm=true`);
  }
});

test('starts at purchase history and switches to a selectable number of calendar weeks', async ({ page, request }) => {
  const data = await (await request.get('/api/bootstrap')).json();
  const firstMonth = data.first_purchase_date.slice(0, 7);
  const firstLabel = new Date(firstMonth + '-01T12:00:00').toLocaleDateString('en-GB', { month: 'long', year: 'numeric' });
  await page.goto('/#analytics');
  const shares = page.getByRole('region', { name: 'Spending by person' });
  await expect(shares.getByRole('rowheader').last()).toHaveText(firstLabel);

  const intervals = page.getByRole('group', { name: 'Chart interval' });
  const period = page.getByRole('combobox', { name: 'Analytics period' });
  await intervals.getByRole('button', { name: 'Weekly' }).click();
  const controls = page.locator('.analytics-chart-controls > *');
  await expect(controls).toHaveCount(3);
  const heights = await controls.evaluateAll(elements => elements.map(element => element.getBoundingClientRect().height));
  expect(Math.max(...heights) - Math.min(...heights)).toBeLessThan(1);
  await expect(period.getByRole('option', { name: 'Last 12 weeks' })).toHaveJSProperty('selected', true);
  await period.selectOption({ label: 'Last 4 weeks' });
  await expect(shares.getByRole('rowheader')).toHaveCount(4);
  await expect(shares.getByRole('columnheader', { name: 'Week', exact: true })).toBeVisible();
  await expect(page.locator('.trend-chart').getByRole('button', { name: /Week \d+.*€/ })).toHaveCount(4);
  const latestWeek = shares.getByRole('rowheader').first().getByRole('button', { name: /Week \d+/ });
  await expect(latestWeek).toContainText(/\d{4}/);
  await latestWeek.click();
  await expect(period).toHaveValue('custom');
  await expect(page.getByRole('heading', { name: 'Daily spending' })).toBeVisible();
  await expect(shares).toBeVisible();
});
