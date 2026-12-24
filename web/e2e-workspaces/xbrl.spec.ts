import { createHash } from 'node:crypto';
import { readFileSync } from 'node:fs';
import { test, expect } from '../e2e-support/fixtures';
import { axeViolations } from '../e2e-support/fixtures';

test('versioned XBRL coverage, validation, stale-input gates and evidence download work', async ({
  page,
}) => {
  const errors: string[] = [];
  page.on('pageerror', (e) => errors.push(e.message));
  await page.goto('/account');
  await page.getByRole('button', { name: 'New workspace' }).click();
  await page.getByLabel('Workspace name').fill('XBRL controlled disclosure');
  await page.getByLabel('Email', { exact: true }).fill('xbrl-browser@example.org');
  await page.getByLabel('Password', { exact: true }).fill('XBRL browser test password 123');
  await page.getByRole('button', { name: 'Create workspace', exact: true }).click();
  await expect(page).toHaveURL(/overview/);
  expect((await page.request.post('/api/demo')).ok()).toBeTruthy();
  await page.goto('/tagging');
  const inventory = page.getByRole('combobox', { name: 'Inventory', exact: true });
  await inventory.selectOption({ label: 'Demo: UK company 2025 (DESNZ factors)' });
  await page
    .getByLabel('Prior inventory (optional)')
    .selectOption({ label: 'Demo: UK company 2024 (DESNZ factors)' });
  await page
    .getByLabel('Base inventory (optional)')
    .selectOption({ label: 'Demo: UK company 2024 (DESNZ factors)' });
  await page.getByLabel('Entity identifier', { exact: true }).fill('SYNTHETIC-ENTITY');
  await page.getByLabel('Revenue currency').selectOption('EUR');
  await page.getByLabel('Current net revenue (optional)').fill('1000000');
  await page.getByLabel('Scope 1 ETS share (%) (optional)').fill('25');
  const download = page.getByRole('button', { name: 'Download XBRL instance', exact: true });
  await expect(download).toBeDisabled();
  await page.getByRole('button', { name: 'Validate supported subset' }).click();
  const validation = page.getByRole('region', { name: 'XBRL validation result' });
  await expect(validation).toContainText('Supported-subset checks passed');
  await expect(validation).toContainText(
    'Independent Arelle/DTS/UTR checks are not run in this request',
  );
  const coverage = page.getByRole('region', { name: 'XBRL tagging coverage' });
  await expect(coverage).toContainText('EnergyConsumptionRelatedToOwnOperations');
  await expect(coverage).toContainText('not an ESRS compliance percentage');
  expect(await axeViolations(page)).toEqual([]);
  const wait = page.waitForEvent('download');
  await download.click();
  const file = await wait;
  expect(file.suggestedFilename()).toBe('openscope-esrs.xbrl');
  const xml = readFileSync((await file.path())!);
  expect(xml.toString()).toContain('Scope3GHGEmissionsCategoryGHGProtocolAxis');
  expect(xml.toString()).toContain('BaselineYearMember');
  expect(xml.toString()).toContain('iso4217:EUR');
  await expect(validation).toContainText(createHash('sha256').update(xml).digest('hex'));
  const zipWait = page.waitForEvent('download');
  await page.getByRole('button', { name: 'Download XBRL evidence bundle' }).click();
  expect((await zipWait).suggestedFilename()).toBe('openscope-esrs.zip');
  await page.getByLabel('Entity identifier', { exact: true }).fill('SYNTHETIC-ENTITY-CHANGED');
  await expect(download).toBeDisabled();
  await expect(validation).toContainText('Inputs changed');
  await page
    .getByLabel('Prior inventory (optional)')
    .selectOption({ label: 'Demo: UK company 2025 (DESNZ factors)' });
  await page.getByRole('button', { name: 'Validate supported subset' }).click();
  await expect(validation).toContainText('Export blocked');
  await expect(validation).toContainText('Prior reporting year must precede');
  await expect(download).toBeDisabled();
  await page.setViewportSize({ width: 390, height: 844 });
  expect(
    await page.evaluate(() => document.documentElement.scrollWidth <= window.innerWidth + 1),
  ).toBeTruthy();
  expect(errors).toEqual([]);
});
