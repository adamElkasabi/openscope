import { test, expect } from '../e2e-support/fixtures';

// The final assertion deliberately submits an invalid origination valuation.
test.use({ expectedHttpErrors: [{ path: '/api/pcaf/portfolios', status: 422 }] });

test('versioned PCAF methods, rejection, saved evidence and download work in browser', async ({
  page,
}) => {
  await page.goto('/account');
  await page.getByRole('button', { name: 'New workspace' }).click();
  await page.getByLabel('Workspace name').fill('PCAF controlled portfolio');
  await page.getByLabel('Email', { exact: true }).fill('pcaf-browser@example.org');
  await page.getByLabel('Password', { exact: true }).fill('PCAF browser password 123');
  await page.getByRole('button', { name: 'Create workspace', exact: true }).click();
  await expect(page).toHaveURL(/overview/);
  await page.getByRole('link', { name: 'PCAF', exact: true }).click();
  await page
    .getByLabel('Asset class / methodology template')
    .selectOption('mortgages/building_energy_label');
  await page.getByRole('button', { name: 'Use synthetic template' }).click();
  const input = page.getByLabel('Portfolio input JSON');
  await expect(input).toHaveValue(/property_value_at_origination/);
  const data = JSON.parse(await input.inputValue());
  expect(data.exposures[0].valuation.as_of).toBe('2020-01-01');
  data.name = 'Label-based mortgage';
  await input.fill(JSON.stringify(data));
  await page.getByRole('button', { name: 'Calculate & save' }).click();
  const result = page.getByRole('region', { name: 'Financed emissions result' });
  await expect(result).toContainText('0.03 tCO₂e');
  await expect(result).toContainText('3.00');
  await page.reload();
  await page.getByRole('button', { name: 'Label-based mortgage · 2025' }).click();
  await expect(result).toContainText('0.03 tCO₂e');
  const downloadPromise = page.waitForEvent('download');
  await page.getByRole('button', { name: 'Download input and result JSON' }).click();
  const download = await downloadPromise;
  expect(download.suggestedFilename()).toBe('pcaf-input-result.json');
  expect(await download.failure()).toBeNull();
  data.exposures[0].valuation.as_of = '2025-12-31';
  await input.fill(JSON.stringify(data));
  await page.getByRole('button', { name: 'Calculate & save' }).click();
  await expect(page.getByRole('alert')).toContainText('Origination valuation');
  await expect(result).not.toBeVisible();
  await expect(page.getByRole('button', { name: 'Label-based mortgage · 2025' })).toHaveCount(1);
});
