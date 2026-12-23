import { HttpTestingController } from '@angular/common/http/testing';
import { TestBed } from '@angular/core/testing';
import { SecurityPage } from '../pages/security';
import { ADMIN, ENROLLED, SESSIONS, status } from '../testing/workspace.fixtures';
import {
  configure,
  security,
  failure,
  refreshSecurity,
  verify,
} from '../testing/workspace.harness';
describe('Original workspace security preservation', () => {
  beforeEach(() => configure('security'));
  afterEach(verify);
  it('refreshes shared auth before sessions and retains initial field/signal defaults', async () => {
    const { state } = await security();
    expect(state.sessions()).toEqual(SESSIONS);
    expect([
      state.password,
      state.code,
      state.oldPassword,
      state.newPassword,
      state.factorCode,
      state.disablePassword,
      state.disableCode,
      state.secret(),
      state.message(),
      state.error(),
      state.busy(),
    ]).toEqual(['', '', '', '', '', '', '', '', '', '', false]);
    expect(state.recoveryCodes()).toEqual([]);
  });
  it('signed-out refresh does not fetch sessions or clear already displayed sessions', async () => {
    const { state, http } = await security();
    state.refresh();
    http.expectOne('/api/auth/me').flush(status(null));
    expect(state.sessions()).toEqual(SESSIONS);
    http.expectNone('/api/auth/sessions');
  });
  it('startup auth error skips sessions', async () => {
    const f = TestBed.createComponent(SecurityPage),
      http = TestBed.inject(HttpTestingController);
    failure(http.expectOne('/api/auth/me'));
    await f.whenStable();
    http.expectNone('/api/auth/sessions');
  });
  it('session failure retains prior rows and existing busy/notice', async () => {
    const { state, http } = await security();
    state.busy.set(true);
    state.message.set('old');
    state.refresh();
    http.expectOne('/api/auth/me').flush(status(ADMIN));
    failure(http.expectOne('/api/auth/sessions'));
    expect(state.sessions()).toEqual(SESSIONS);
    expect([state.busy(), state.message(), state.error()]).toEqual([
      true,
      'old',
      'Reference rejected',
    ]);
  });
  it('setup posts only raw current password, replaces secret, clears only setup password and busy without refreshing', async () => {
    const { state, http } = await security();
    state.password = ' Raw password ';
    state.code = 'retained';
    state.secret.set('old key');
    state.recoveryCodes.set(['retained recovery']);
    state.message.set('old notice');
    state.setup();
    expect(state.secret()).toBe('old key');
    const req = http.expectOne('/api/auth/mfa/setup');
    expect(req.request.body).toEqual({ current_password: ' Raw password ' });
    req.flush({ secret: 'reference setup key' });
    expect([state.secret(), state.password, state.code, state.busy(), state.message()]).toEqual([
      'reference setup key',
      '',
      'retained',
      false,
      'old notice',
    ]);
    expect(state.recoveryCodes()).toEqual(['retained recovery']);
    http.expectNone('/api/auth/me');
  });
  it('setup failure retains key/password/codes with the original failed order', async () => {
    const { state, http } = await security();
    state.secret.set('old key');
    state.password = 'retained';
    state.setup();
    failure(http.expectOne('/api/auth/mfa/setup'));
    expect([state.secret(), state.password, state.busy(), state.error()]).toEqual([
      'old key',
      'retained',
      false,
      'Reference rejected',
    ]);
  });
  it('confirmation posts raw code only, clears key/code and exposes returned codes before auth/session refresh', async () => {
    const { state, http } = await security();
    state.secret.set('reference key');
    state.code = ' Raw code ';
    state.confirm();
    const req = http.expectOne('/api/auth/mfa/confirm');
    expect(req.request.body).toEqual({ code: ' Raw code ' });
    req.flush({ user: ENROLLED, recovery_codes: ['reference-first', 'reference-second'] });
    expect([state.secret(), state.code, state.busy(), state.message()]).toEqual([
      '',
      '',
      false,
      'MFA enrollment complete.',
    ]);
    expect(state.recoveryCodes()).toEqual(['reference-first', 'reference-second']);
    expect(state.auth.user()).toEqual(ADMIN);
    refreshSecurity(http, ENROLLED);
    expect(state.auth.user()).toEqual(ENROLLED);
  });
  it('failed confirmation retains secret/code/recovery list and notice without refreshing', async () => {
    const { state, http } = await security();
    state.secret.set('retained key');
    state.code = 'retained code';
    state.recoveryCodes.set(['retained']);
    state.message.set('old');
    state.confirm();
    failure(http.expectOne('/api/auth/mfa/confirm'));
    expect([state.secret(), state.code, state.busy(), state.message(), state.error()]).toEqual([
      'retained key',
      'retained code',
      false,
      'old',
      'Reference rejected',
    ]);
    expect(state.recoveryCodes()).toEqual(['retained']);
    http.expectNone('/api/auth/me');
  });
  for (const code of ['', ' Raw factor '])
    it(`password change preserves raw fields and original empty-only factor normalization: ${code.length}`, async () => {
      const { state, http } = await security();
      Object.assign(state, {
        oldPassword: ' Raw old ',
        newPassword: ' Raw new ',
        factorCode: code,
        disablePassword: 'wipe disable password',
        disableCode: 'wipe disable code',
        password: 'keep setup password',
        code: 'keep confirmation code',
      });
      state.secret.set('keep key');
      state.recoveryCodes.set(['wipe recovery']);
      state.changePassword();
      const req = http.expectOne('/api/auth/password');
      expect(req.request.body).toEqual({
        current_password: ' Raw old ',
        new_password: ' Raw new ',
        totp_code: code || null,
      });
      req.flush({});
      expect([
        state.oldPassword,
        state.newPassword,
        state.factorCode,
        state.disablePassword,
        state.disableCode,
        state.busy(),
        state.message(),
      ]).toEqual(['', '', '', '', '', false, 'Password changed; other sessions revoked.']);
      expect([state.password, state.code, state.secret()]).toEqual([
        'keep setup password',
        'keep confirmation code',
        'keep key',
      ]);
      expect(state.recoveryCodes()).toEqual([]);
      refreshSecurity(http);
    });
  it('disable posts exact raw password/code, clears mutation drafts/codes and refreshes without new logout/navigation', async () => {
    const { state, http, navigate } = await security(ENROLLED);
    state.disablePassword = ' Raw disable ';
    state.disableCode = '';
    state.disableMfa();
    const req = http.expectOne('/api/auth/mfa/disable');
    expect(req.request.body).toEqual({ current_password: ' Raw disable ', totp_code: '' });
    req.flush({});
    expect(state.message()).toBe('MFA disabled. Enroll again before using confidential data.');
    expect(state.auth.user()).toEqual(ENROLLED);
    refreshSecurity(http, null);
    expect(navigate).not.toHaveBeenCalled();
  });
  it('mutation failure retains all credentials/recovery codes and stale notice without refresh', async () => {
    const { state, http } = await security();
    state.oldPassword = 'keep old';
    state.newPassword = 'keep new';
    state.factorCode = 'keep factor';
    state.recoveryCodes.set(['keep code']);
    state.message.set('old');
    state.changePassword();
    failure(http.expectOne('/api/auth/password'));
    expect([
      state.oldPassword,
      state.newPassword,
      state.factorCode,
      state.busy(),
      state.message(),
      state.error(),
    ]).toEqual(['keep old', 'keep new', 'keep factor', false, 'old', 'Reference rejected']);
    expect(state.recoveryCodes()).toEqual(['keep code']);
    http.expectNone('/api/auth/me');
  });
  it('revoke posts an empty body without setting busy or clearing old error; only success clears shared user and navigates', async () => {
    const { state, http, navigate } = await security();
    state.error.set('old error');
    state.recoveryCodes.set(['retained recovery']);
    state.revoke();
    expect([state.busy(), state.error()]).toEqual([false, 'old error']);
    const req = http.expectOne('/api/auth/sessions/revoke');
    expect(req.request.body).toEqual({});
    req.flush({});
    expect(state.auth.user()).toBeNull();
    expect(state.sessions()).toEqual(SESSIONS);
    expect(state.recoveryCodes()).toEqual(['retained recovery']);
    expect(navigate).toHaveBeenCalledExactlyOnceWith('/account');
  });
  it('failed revoke clears existing busy through failed but keeps shared user/codes/sessions', async () => {
    const { state, http, navigate } = await security();
    state.busy.set(true);
    state.recoveryCodes.set(['retained']);
    state.revoke();
    failure(http.expectOne('/api/auth/sessions/revoke'));
    expect(state.busy()).toBe(false);
    expect(state.auth.user()).toEqual(ADMIN);
    expect(state.sessions()).toEqual(SESSIONS);
    expect(state.recoveryCodes()).toEqual(['retained']);
    expect(navigate).not.toHaveBeenCalled();
  });
  it('overlapping setup responses retain original completion order, including older secret overwrites', async () => {
    const { state, http } = await security();
    state.setup();
    state.setup();
    const requests = http.match('/api/auth/mfa/setup');
    requests[1].flush({ secret: 'newer key' });
    expect(state.busy()).toBe(false);
    requests[0].flush({ secret: 'older key' });
    expect(state.secret()).toBe('older key');
  });
});
