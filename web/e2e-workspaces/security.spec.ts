import { execFileSync } from 'node:child_process';
import { test, expect } from '../e2e-support/fixtures';

test('authenticator enrollment, recovery-code sign-in and revocation work in browsers', async ({
  page,
  browser,
  baseURL,
}) => {
  const password = 'Browser security test password 123';
  const email = 'security-browser@example.test';
  await page.goto('/account');
  await page.getByRole('button', { name: 'New workspace' }).click();
  await page.getByLabel('Workspace name').fill('Security reference case');
  await page.getByLabel('Email', { exact: true }).fill(email);
  await page.getByLabel('Password', { exact: true }).fill(password);
  await page.getByRole('button', { name: 'Create workspace', exact: true }).click();
  await expect(page).toHaveURL(/overview/);
  await page.goto('/security');
  await page.getByLabel('Current password', { exact: true }).fill(password);
  await page.getByRole('button', { name: 'Start MFA setup' }).click();
  await expect(page.getByLabel('Authenticator setup key')).toBeVisible();
  const secret = await page.getByLabel('Authenticator setup key').inputValue();
  // Test-only independent authenticator. Supply the secret on stdin, not in process arguments.
  const code = execFileSync(
    'python',
    ['-c', 'import sys,pyotp; print(pyotp.TOTP(sys.stdin.read().strip()).now())'],
    { input: secret, encoding: 'utf8' },
  ).trim();
  await page.getByLabel('Six-digit authenticator code').fill(code);
  await page.getByRole('button', { name: 'Confirm MFA enrollment' }).click();
  await expect(page.getByRole('status')).toContainText('MFA enrollment complete');
  const codes = (await page
    .getByRole('region', { name: 'Recovery codes', exact: true })
    .locator('pre')
    .textContent())!
    .trim()
    .split('\n');
  expect(codes).toHaveLength(10);
  const other = await browser.newContext({ baseURL });
  const second = await other.newPage();
  await second.goto('/account');
  await second.getByLabel('Email', { exact: true }).fill(email);
  await second.getByLabel('Password', { exact: true }).fill(password);
  await second.getByRole('button', { name: 'Sign in', exact: true }).click();
  await expect(second.getByRole('alert')).toContainText('Invalid credentials or second factor');
  await second.getByLabel('Password', { exact: true }).fill(password);
  await second.getByLabel('Authenticator or recovery code (if enrolled)').fill(codes[0]);
  await second.getByRole('button', { name: 'Sign in', exact: true }).click();
  await expect(second).toHaveURL(/overview/);
  await second.goto('/security');
  await second.getByRole('button', { name: 'Sign out all sessions' }).click();
  await expect(second).toHaveURL(/account/);
  await page.goto('/pcaf');
  await expect(page).toHaveURL(/account/);
  await other.close();
});
