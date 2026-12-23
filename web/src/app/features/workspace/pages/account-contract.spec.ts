import { HttpTestingController } from '@angular/common/http/testing';
import { TestBed } from '@angular/core/testing';
import { AccountPage } from '../pages/account';
import { ADMIN, MEMBER } from '../testing/workspace.fixtures';
import { configure, account, failure, verify } from '../testing/workspace.harness';
describe('Original workspace account preservation', () => {
  beforeEach(() => configure('account'));
  afterEach(verify);
  it('refreshes shared auth first, then lists members only for admin and retains exact defaults', async () => {
    const { state, http } = await account();
    expect(state.auth.user()).toEqual(ADMIN);
    expect(state.members()).toEqual([ADMIN]);
    expect([
      state.email,
      state.password,
      state.totpCode,
      state.workspace,
      state.registering,
      state.busy(),
      state.message(),
      state.error(),
    ]).toEqual(['', '', '', '', false, false, '', '']);
    expect(state.member).toEqual({ email: '', password: '', role: 'member' });
    http.expectNone(() => true);
  });
  for (const user of [MEMBER, null])
    it(`does not request members for ${user?.role ?? 'signed out'}`, async () => {
      const { state, http } = await account(user);
      expect(state.members()).toEqual([]);
      state.loadMembers();
      http.expectNone(() => true);
    });
  it('surfaces startup refresh error and does not load members', async () => {
    const f = TestBed.createComponent(AccountPage),
      http = TestBed.inject(HttpTestingController);
    failure(http.expectOne('/api/auth/me'));
    await f.whenStable();
    expect(f.nativeElement).toBeDefined();
    http.expectNone('/api/auth/members');
  });
  it('retains previous members on a subsequent list failure and only sets the error', async () => {
    const { state, http } = await account();
    state.message.set('old notice');
    state.busy.set(true);
    state.loadMembers();
    failure(http.expectOne('/api/auth/members'));
    expect(state.members()).toEqual([ADMIN]);
    expect(state.error()).toBe('Reference rejected');
    expect(state.message()).toBe('old notice');
    expect(state.busy()).toBe(true);
  });
  for (const registering of [false, true])
    it(`posts all raw login fields to the existing ${registering ? 'register' : 'login'} endpoint and clears only password/code on user success`, async () => {
      const { state, http, navigate } = await account(null);
      state.registering = registering;
      state.email = ' Raw+email@example.invalid ';
      state.password = ' Raw password ';
      state.totpCode = ' raw code ';
      state.workspace = ' Raw workspace ';
      state.message.set('old notice');
      state.error.set('old error');
      state.submit();
      expect(state.busy()).toBe(true);
      expect(state.error()).toBe('');
      const req = http.expectOne('/api/auth/' + (registering ? 'register' : 'login'));
      expect(req.request.method).toBe('POST');
      expect(req.request.body).toEqual({
        email: ' Raw+email@example.invalid ',
        password: ' Raw password ',
        workspace: ' Raw workspace ',
        totp_code: ' raw code ',
      });
      req.flush(ADMIN);
      expect(state.auth.user()).toEqual(ADMIN);
      expect([
        state.password,
        state.totpCode,
        state.email,
        state.workspace,
        state.message(),
        state.busy(),
      ]).toEqual(['', '', ' Raw+email@example.invalid ', ' Raw workspace ', 'old notice', false]);
      expect(navigate).toHaveBeenCalledExactlyOnceWith('/overview');
    });
  it('verification-required uses property presence, clears password/code and shared user but never navigates', async () => {
    const { state, http, navigate } = await account();
    state.password = 'sensitive password';
    state.totpCode = 'sensitive code';
    state.submit();
    http.expectOne('/api/auth/login').flush({ verification_required: false });
    expect(state.auth.user()).toBeNull();
    expect([state.password, state.totpCode, state.busy()]).toEqual(['', '', false]);
    expect(state.message()).toBe('Check your email to verify the account before signing in.');
    expect(navigate).not.toHaveBeenCalled();
  });
  it('failed login retains credentials and old notice/shared user, clears busy and surfaces detail', async () => {
    const { state, http, navigate } = await account();
    state.password = 'retained password';
    state.totpCode = 'retained code';
    state.message.set('old notice');
    state.submit();
    failure(http.expectOne('/api/auth/login'));
    expect([state.password, state.totpCode, state.message(), state.error(), state.busy()]).toEqual([
      'retained password',
      'retained code',
      'old notice',
      'Reference rejected',
      false,
    ]);
    expect(state.auth.user()).toEqual(ADMIN);
    expect(navigate).not.toHaveBeenCalled();
  });
  it('invitations send only raw email/role, replace the whole draft before refresh, and retain old notices while pending', async () => {
    const { state, http } = await account();
    const draft = state.member;
    Object.assign(draft, { email: ' Raw invite ', password: 'must not be posted', role: 'viewer' });
    state.message.set('old notice');
    state.addMember();
    expect(state.message()).toBe('old notice');
    const req = http.expectOne('/api/auth/invitations');
    expect(req.request.body).toEqual({ email: ' Raw invite ', role: 'viewer' });
    req.flush({ status: 'ignored' });
    expect(state.member).not.toBe(draft);
    expect(state.member).toEqual({ email: '', password: '', role: 'member' });
    expect([state.message(), state.busy()]).toEqual(['Member added.', false]);
    http.expectOne('/api/auth/members').flush([MEMBER]);
    expect(state.members()).toEqual([MEMBER]);
  });
  it('failed invitation preserves draft identity/values and notice without refreshing', async () => {
    const { state, http } = await account();
    const draft = state.member;
    draft.email = 'keep';
    state.message.set('old');
    state.addMember();
    failure(http.expectOne('/api/auth/invitations'));
    expect(state.member).toBe(draft);
    expect(state.member.email).toBe('keep');
    expect([state.error(), state.message(), state.busy()]).toEqual([
      'Reference rejected',
      'old',
      false,
    ]);
    http.expectNone('/api/auth/members');
  });
  it('logout posts an empty body with no busy transition, clears shared user and members only on success, no navigation', async () => {
    const { state, http, navigate } = await account();
    state.message.set('old');
    state.logout();
    expect(state.busy()).toBe(false);
    const req = http.expectOne('/api/auth/logout');
    expect(req.request.body).toEqual({});
    req.flush(null);
    expect(state.auth.user()).toBeNull();
    expect(state.members()).toEqual([]);
    expect(state.message()).toBe('old');
    expect(navigate).not.toHaveBeenCalled();
  });
  it('logout failure preserves shared user/members and any existing busy state', async () => {
    const { state, http } = await account();
    state.busy.set(true);
    state.logout();
    failure(http.expectOne('/api/auth/logout'));
    expect(state.auth.user()).toEqual(ADMIN);
    expect(state.members()).toEqual([ADMIN]);
    expect(state.busy()).toBe(true);
    expect(state.error()).toBe('Reference rejected');
  });
  it('overlapping account mutations retain original completion-order busy/messages', async () => {
    const { state, http } = await account(null);
    state.submit();
    state.submit();
    const requests = http.match('/api/auth/login');
    expect(requests).toHaveLength(2);
    requests[1].flush({ verification_required: true });
    expect(state.busy()).toBe(false);
    failure(requests[0], 'older failure');
    expect(state.error()).toBe('older failure');
    expect(state.message()).toContain('Check your email');
  });
});
