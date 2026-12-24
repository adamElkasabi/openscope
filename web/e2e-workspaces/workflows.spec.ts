import { test, expect } from '../e2e-support/fixtures';

test('workspace login, PCAF, XBRL, supplier portal and tenant isolation work in a real browser', async ({
  page,
  browser,
  baseURL,
}) => {
  const errors: string[] = [];
  page.on('pageerror', (e) => errors.push(e.message));
  await page.goto('/pcaf');
  await expect(page.getByRole('heading', { name: 'Sign in', exact: true })).toBeVisible();
  await page.getByRole('button', { name: 'New workspace' }).click();
  await page.getByLabel('Workspace name').fill('Climate finance team');
  await page.getByLabel('Email', { exact: true }).fill('browser@example.com');
  await page.getByLabel('Password', { exact: true }).fill('browser password 123');
  await page.getByRole('button', { name: 'Create workspace', exact: true }).click();
  await expect(page).toHaveURL(/overview/);

  await page.getByRole('link', { name: 'PCAF', exact: true }).click();
  await page.getByRole('button', { name: 'Calculate & save' }).click();
  await expect(page.getByRole('region', { name: 'Financed emissions result' })).toContainText(
    '420 tCO₂e',
  );
  await expect(page.getByRole('button', { name: 'Example portfolio · 2025' })).toBeVisible();
  await page.reload();
  await page.getByRole('button', { name: 'Example portfolio · 2025' }).click();
  await expect(page.getByRole('region', { name: 'Financed emissions result' })).toContainText(
    '420 tCO₂e',
  );

  const demo = await page.request.post('/api/demo');
  expect(demo.ok()).toBeTruthy();
  await page.getByRole('link', { name: 'XBRL tagging', exact: true }).click();
  await page
    .getByRole('combobox', { name: 'Inventory', exact: true })
    .selectOption({ label: 'Demo: UK company 2025 (DESNZ factors)' });
  await expect(
    page.getByText('esrs:GrossScope1GreenhouseGasEmissions', { exact: false }),
  ).toBeVisible();
  await page.getByLabel('Entity identifier', { exact: true }).fill('EXAMPLE-ENTITY');
  await page.getByRole('button', { name: 'Validate supported subset' }).click();
  await expect(page.getByRole('region', { name: 'XBRL validation result' })).toContainText(
    'Supported-subset checks passed',
  );
  const downloadPromise = page.waitForEvent('download');
  await page.getByRole('button', { name: 'Download XBRL instance' }).click();
  const download = await downloadPromise;
  expect(download.suggestedFilename()).toBe('openscope-esrs.xbrl');
  expect(await download.failure()).toBeNull();

  await page.getByRole('link', { name: 'Suppliers', exact: true }).click();
  await page.getByLabel('Supplier name').fill('Browser supplier');
  await page.getByLabel('Contact email').fill('supplier@example.com');
  await page.getByRole('button', { name: 'Create invitation' }).click();
  await expect(page.getByLabel('Private invitation link', { exact: true })).toBeVisible();
  const link = await page.getByLabel('Private invitation link', { exact: true }).inputValue();
  expect(link).toContain('/supplier-portal#token=');
  const external = await browser.newContext({ baseURL });
  const supplier = await external.newPage();
  await supplier.goto(link);
  await expect(supplier.getByRole('heading', { name: 'Browser supplier · 2025' })).toBeVisible();
  await supplier.getByLabel('Scope 1 · tCO₂e', { exact: true }).fill('100');
  await supplier.getByLabel('Scope 2 location-based · tCO₂e', { exact: true }).fill('20');
  await supplier
    .getByLabel('Methodology and reporting boundary')
    .fill('GHG Protocol corporate standard, all operating sites');
  await supplier
    .getByLabel('Organizational / operational boundary')
    .fill('All company operating sites and production facilities');
  await supplier.getByLabel('Your name').fill('Supplier representative');
  await supplier.getByRole('button', { name: 'Submit emissions data' }).click();
  await expect(supplier.getByRole('status')).toContainText('submitted for review');
  await page.reload();
  await page.getByLabel('Review note').fill('Verified report, accepted.');
  await page.getByRole('button', { name: 'Accept data' }).click();
  await expect(page.locator('article').getByText('accepted', { exact: true })).toBeVisible();
  await supplier.getByRole('button', { name: 'Refresh scan status' }).click();
  await expect(supplier.getByRole('status')).toContainText('accepted');

  // A separately authenticated workspace must never see the first workspace's records.
  const other = await external.newPage();
  await other.goto('/account');
  await other.getByRole('button', { name: 'New workspace' }).click();
  await other.getByLabel('Workspace name').fill('Other company');
  await other.getByLabel('Email', { exact: true }).fill('other@example.com');
  await other.getByLabel('Password', { exact: true }).fill('other password 123');
  await other.getByRole('button', { name: 'Create workspace', exact: true }).click();
  await expect(other).toHaveURL(/overview/);
  await other.goto('/suppliers');
  await expect(other.getByText('No supplier requests yet.', { exact: false })).toBeVisible();
  expect((await other.request.get('/api/pcaf/portfolios')).ok()).toBeTruthy();
  expect(await (await other.request.get('/api/pcaf/portfolios')).json()).toEqual([]);
  await external.close();

  await page.getByRole('link', { name: 'Workspace', exact: true }).click();
  await page.getByRole('button', { name: 'Sign out' }).click();
  await page.goto('/pcaf');
  await expect(page.getByRole('heading', { name: 'Sign in', exact: true })).toBeVisible();
  expect(errors).toEqual([]);
});
