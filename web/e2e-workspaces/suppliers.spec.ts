import { execFileSync } from 'node:child_process';
import { test, expect } from '../e2e-support/fixtures';
import { axeViolations } from '../e2e-support/fixtures';

test('private evidence upload, scan, review, preview, apply and reversal work in browser', async ({
  page,
  browser,
  baseURL,
}) => {
  const errors: string[] = [];
  page.on('pageerror', (e) => errors.push(e.message));
  await page.goto('/account');
  await page.getByRole('button', { name: 'New workspace' }).click();
  await page.getByLabel('Workspace name').fill('Supplier evidence reference case');
  await page.getByLabel('Email', { exact: true }).fill('supplier-flow@example.org');
  await page.getByLabel('Password', { exact: true }).fill('Supplier browser password 123');
  await page.getByRole('button', { name: 'Create workspace', exact: true }).click();
  await expect(page).toHaveURL(/overview/);
  const user = await (await page.request.get('/api/auth/me')).json();
  const factors = (await (await page.request.get('/api/factors?scope=3&limit=2000')).json()).items;
  const factor = factors.find((f: { scope3_category: number }) => f.scope3_category === 1);
  expect(factor).toBeTruthy();
  const csv = `activity_id,description,quantity,unit,scope,scope3_category,factor_id,supplier\nold,Prior estimate,10,${factor.activity_unit},3,1,${factor.factor_id},Browser Steel\n`;
  const saved = await page.request.post('/api/inventories', {
    multipart: {
      name: 'Buyer supplier baseline',
      reporting_year: '2025',
      gwp_set: 'AR6',
      file: { name: 'baseline.csv', mimeType: 'text/csv', buffer: Buffer.from(csv) },
    },
  });
  expect(saved.status()).toBe(201);
  const inv = await saved.json();
  await page.goto('/suppliers');
  await page.getByLabel('Supplier name').fill('Browser Steel');
  await page.getByLabel('Contact email').fill('steel@example.org');
  await page.getByRole('button', { name: 'Create invitation', exact: true }).click();
  const link = await page.getByLabel('Private invitation link', { exact: true }).inputValue();
  const external = await browser.newContext({ baseURL });
  const supplier = await external.newPage();
  supplier.on('pageerror', (e) => errors.push(e.message));
  await supplier.goto(link);
  await expect(supplier).toHaveURL(/supplier-portal$/); // token removed from address bar
  await supplier.getByLabel('Upload evidence document').setInputFiles({
    name: 'report.txt',
    mimeType: 'text/plain',
    buffer: Buffer.from('Supplier annual emissions statement, synthetic browser reference case.'),
  });
  await expect(supplier.getByRole('region', { name: 'Supplier evidence files' })).toContainText(
    'quarantined',
  );
  // Runs the actual operator worker against the same DB with an explicitly test-only scanner.
  const result = execFileSync(
    'python',
    [
      '-c',
      `import os,json
from openscope.infrastructure.persistence.sqlalchemy.database import Database
from openscope.infrastructure.system.settings import Settings
from openscope.infrastructure.workers.scanning import scan_evidence
s=Settings(db_url=os.environ['E2E_SUPPLIER_DB_URL'],security_key=os.environ['TEST_KEY'],evidence_scanner=os.environ['E2E_SUPPLIER_SCANNER'])
with Database(s.db_url) as database:
    print(json.dumps(scan_evidence(database,s,os.environ['TEST_TENANT'])))`,
    ],
    {
      cwd: '..',
      encoding: 'utf8',
      env: {
        ...process.env,
        TEST_KEY: Buffer.alloc(32, 7).toString('base64'),
        TEST_TENANT: user.user.workspace_id,
      },
    },
  );
  expect(JSON.parse(result).clean).toBe(1);
  await supplier.getByRole('button', { name: 'Refresh scan status' }).click();
  await supplier.getByLabel('Attach report.txt').check();
  await supplier.getByLabel('Scope 1 · tCO₂e', { exact: true }).fill('100');
  await supplier.getByLabel('Scope 2 location-based · tCO₂e', { exact: true }).fill('20');
  await supplier
    .getByLabel('Methodology and reporting boundary')
    .fill('GHG Protocol; synthetic annual company emissions statement');
  await supplier
    .getByLabel('Organizational / operational boundary')
    .fill('All production facilities and offices');
  await supplier.getByLabel('Your name').fill('Supplier representative');
  expect(await axeViolations(supplier)).toEqual([]);
  const docDownload = supplier.waitForEvent('download');
  await supplier.getByRole('button', { name: 'Download report.txt' }).click();
  expect((await docDownload).suggestedFilename()).toBe('report.txt');
  await supplier.getByRole('button', { name: 'Submit emissions data' }).click();
  await expect(supplier.getByRole('status')).toContainText('submitted for review');
  await page.reload();
  await page
    .getByLabel('Review note')
    .fill('Reviewed clean statement, operational boundary and annual period');
  await page.getByRole('button', { name: 'Accept data', exact: true }).click();
  await page.getByRole('button', { name: 'Evidence & history' }).click();
  await expect(page.getByRole('region', { name: 'Supplier evidence and history' })).toContainText(
    'evidence.scanned',
  );
  await page.getByRole('button', { name: 'Prepare inventory allocation' }).click();
  const input = page.getByLabel('Allocation input JSON');
  await expect(input).toHaveValue(/allocation_share/);
  const allocation = JSON.parse(await input.inputValue());
  Object.assign(allocation, {
    inventory_id: inv.id,
    allocation_share: 0.1,
    allocation_basis: 'Buyer purchased 10 percent of supplier output, invoice reconciliation',
    goods_boundary: 'Purchased steel, reviewed cradle-to-gate boundary',
    upstream_boundary_note: 'Supplier upstream excluded; covered separately and reconciled',
    replace_activity_ids: ['old'],
    approval_note: 'Reviewed replacement of prior estimate',
  });
  await input.fill(JSON.stringify(allocation));
  await page.getByRole('button', { name: 'Preview inventory change' }).click();
  await expect(page.getByRole('region', { name: 'Incorporation preview' })).toContainText(
    'Allocated: 12 tCO₂e',
  );
  expect((await (await page.request.get(`/api/inventories/${inv.id}`)).json()).total_tco2e).toBe(
    inv.total_tco2e,
  );
  expect(await axeViolations(page)).toEqual([]);
  await page.getByRole('button', { name: 'Apply reviewed preview' }).click();
  await expect(page.getByRole('status')).toContainText('Created inventory snapshot');
  const reverse = page.getByLabel('Reversal input JSON');
  const reversal = JSON.parse(await reverse.inputValue());
  const applied = await (
    await page.request.get(`/api/inventories/${reversal.inventory_id}`)
  ).json();
  expect(applied.total_tco2e).toBe(12);
  reversal.reason = 'Reversed synthetic allocation after a further boundary review';
  await reverse.fill(JSON.stringify(reversal));
  await page.getByRole('button', { name: 'Create reversal snapshot' }).click();
  await expect(page.getByRole('status')).toContainText('Created reversal inventory snapshot');
  await expect(page.getByRole('region', { name: 'Supplier evidence and history' })).toContainText(
    'inventory.reversed',
  );
  await external.close();
  expect(errors).toEqual([]);
});
