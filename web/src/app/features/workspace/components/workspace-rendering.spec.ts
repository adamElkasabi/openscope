import { ENROLLED, MEMBER } from '../testing/workspace.fixtures';
import { configure, account, security, recover, verify } from '../testing/workspace.harness';
describe('Original account presentation contracts', () => {
  beforeEach(() => configure('account', true));
  afterEach(verify);
  it('retains auth-disabled warning, private-data caveat and status/alert accessibility', async () => {
    const { state, fixture, el } = await account(null);
    state.auth.enabled.set(false);
    state.message.set('Reference status');
    state.error.set('Reference alert');
    await fixture.whenStable();
    expect(el.textContent).toContain(
      'Authentication is disabled on this server. All data is shared.',
    );
    expect(el.textContent).toContain('OPENSCOPE_AUTH_ENABLED=1');
    expect(el.textContent).toContain(
      'Private workspaces keep inventories, portfolios and supplier data separate.',
    );
    expect(el.querySelector('[role=status]')?.textContent).toContain('Reference status');
    expect(el.querySelector('[role=alert]')?.textContent).toContain('Reference alert');
    expect(el.querySelector('form')).toBeNull();
  });
  it('retains admin invitation roles, activation/SMTP caveats, member list and non-admin restriction', async () => {
    const { state, fixture, el } = await account();
    for (const t of [
      'Reference private workspace',
      'admin@example.invalid',
      'Security & MFA',
      'Send a single-use activation link.',
      'chooses their own',
      'SMTP delivery must be configured.',
      'Viewer (read only)',
      'Administrator',
    ])
      expect(el.textContent).toContain(t);
    expect(el.querySelector('[name=memberEmail]')?.getAttribute('type')).toBe('email');
    state.auth.user.set(MEMBER);
    await fixture.whenStable();
    expect(el.textContent).not.toContain('Add workspace member');
  });
  it('retains login/registration form attributes, MFA field and raw values through form intents', async () => {
    const { state, fixture, el } = await account(null);
    const p = el.querySelector<HTMLInputElement>('[name=password]')!;
    expect([p.type, p.minLength, p.maxLength, p.autocomplete]).toEqual([
      'password',
      12,
      256,
      'current-password',
    ]);
    expect(el.textContent).toContain('Sessions expire after 12 hours.');
    expect(el.querySelector('[name=totp]')?.getAttribute('maxlength')).toBe('32');
    state.auth.registrationEnabled.set(false);
    await fixture.whenStable();
    expect(el.textContent).not.toContain('New workspace');
    state.auth.registrationEnabled.set(true);
    await fixture.whenStable();
    [...el.querySelectorAll('button')]
      .find((b) => b.textContent?.includes('New workspace'))!
      .click();
    await fixture.whenStable();
    expect(state.registering).toBe(true);
    expect(el.querySelector('[name=workspace]')?.getAttribute('maxlength')).toBe('200');
    expect(el.querySelector('[name=totp]')).toBeNull();
    const email = el.querySelector<HTMLInputElement>('[name=email]')!;
    email.value = 'raw+reference@example.invalid';
    email.dispatchEvent(new Event('input'));
    await fixture.whenStable();
    expect(state.email).toBe('raw+reference@example.invalid');
  });
});
describe('Original security presentation contracts', () => {
  beforeEach(() => configure('security', true));
  afterEach(verify);
  it('retains setup key protection, MFA/SQLite warnings, numeric code constraints and one-time recovery-code dismissal', async () => {
    const { state, fixture, el } = await security();
    state.secret.set('reference setup key');
    state.recoveryCodes.set(['reference-one', 'reference-two']);
    state.busy.set(true);
    await fixture.whenStable();
    for (const t of [
      'Recovery never silently bypasses MFA.',
      'SQLite has no row-level security.',
      'Setup expires after five minutes.',
      'Do not share this',
      'Each code can be used once. They are not retrievable later.',
      'reference-one',
      'reference-two',
      'This browser',
      'Other session',
    ])
      expect(el.textContent).toContain(t);
    const key = el.querySelector<HTMLInputElement>('[aria-label="Authenticator setup key"]')!;
    expect(key.readOnly).toBe(true);
    expect(key.value).toBe('reference setup key');
    expect(el.querySelector('[name=confirmCode]')?.getAttribute('pattern')).toBe('[0-9]{6}');
    const dismiss = [...el.querySelectorAll('button')].find((b) =>
      b.textContent?.includes('I have saved'),
    )!;
    expect(dismiss.disabled).toBe(false);
    dismiss.click();
    await fixture.whenStable();
    expect(state.recoveryCodes()).toEqual([]);
    expect(el.querySelector('[aria-label="Recovery codes"]')).toBeNull();
  });
  it('retains enrolled/disable controls and confidential-data/session revocation wording', async () => {
    const { el } = await security(ENROLLED);
    for (const t of [
      'Authenticator protection is active.',
      'Continue to workspace',
      'Disabling MFA revokes all sessions.',
      'private data stays locked until',
      'Change password and revoke other sessions',
      'Disable MFA and revoke sessions',
      'Sign out all sessions',
    ])
      expect(el.textContent).toContain(t);
    expect(el.querySelector('[name=setupPassword]')).toBeNull();
    expect(el.querySelector('[name=disableCode]')?.getAttribute('maxlength')).toBe('32');
  });
  it('signed out shows only sign-in link, not security forms', async () => {
    const { el } = await security(null);
    expect(el.querySelector('a')?.getAttribute('href')).toBe('/account');
    expect(el.querySelector('form')).toBeNull();
  });
});
describe('Original recovery presentation contracts', () => {
  beforeEach(() => configure('recover', true));
  afterEach(verify);
  it('retains generic eligibility/no-secret language, resend-empty guard and account link', async () => {
    const { fixture, el } = await recover();
    expect(el.textContent).toContain('single-use link if your account is eligible. No password or');
    expect(el.querySelector('a')?.getAttribute('href')).toBe('/account');
    const resend = [...el.querySelectorAll('button')].find((b) =>
      b.textContent?.includes('Resend verification'),
    )!;
    expect(resend.disabled).toBe(true);
    const email = el.querySelector<HTMLInputElement>('[name=email]')!;
    email.value = 'reference@example.invalid';
    email.dispatchEvent(new Event('input'));
    await fixture.whenStable();
    expect(resend.disabled).toBe(false);
  });
  it('verify requires explicit click, never automatic completion', async () => {
    const { http, el } = await recover('#token=reference&action=verify');
    expect(el.textContent).toContain('This link is single use.');
    expect(el.textContent).toContain('Verify my email');
    http.expectNone(() => true);
  });
  it('activate retains MFA/password caveats and limits, completion hides forms', async () => {
    const { state, fixture, el } = await recover('#token=reference&action=activate');
    expect(el.textContent).toContain('Activate workspace account');
    expect(el.textContent).toContain('Resetting a password does not disable MFA.');
    expect(el.textContent).toContain('saved recovery codes.');
    const p = el.querySelector<HTMLInputElement>('[name=newPassword]')!;
    expect([p.type, p.minLength, p.maxLength, p.autocomplete]).toEqual([
      'password',
      12,
      256,
      'new-password',
    ]);
    state.complete.set(true);
    await fixture.whenStable();
    expect(el.querySelector('form')).toBeNull();
    expect(el.querySelector('a')?.getAttribute('href')).toBe('/account');
  });
});
