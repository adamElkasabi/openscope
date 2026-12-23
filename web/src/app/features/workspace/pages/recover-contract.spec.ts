import { configure, recover, failure, verify } from '../testing/workspace.harness';
describe('Original account recovery preservation', () => {
  beforeEach(() => configure('recover'));
  afterEach(verify);
  for (const hash of ['', '#action=reset', '#token=&action=verify'])
    it(`no token means no scrub and no HTTP: ${hash}`, async () => {
      const { state, http, replace } = await recover(hash);
      expect(state.token).toBe('');
      expect(state.busy()).toBe(false);
      expect(state.complete()).toBe(false);
      expect(replace).not.toHaveBeenCalled();
      http.expectNone(() => true);
    });
  it('decodes first fragment values once, then scrubs to pathname only with null history state, dropping original query', async () => {
    const { state, http, replace } = await recover(
      '#token=reference%2Bcap%20value&token=ignored&action=reset&action=verify',
      '/recover',
      '?old=1',
    );
    expect([state.token, state.action]).toEqual(['reference+cap value', 'reset']);
    expect(replace).toHaveBeenCalledExactlyOnceWith(null, '', '/recover');
    expect(location.hash).toContain('reference');
    http.expectNone(() => true);
  });
  it('retains unknown action and malformed percent handling as native URLSearchParams, without auto completion', async () => {
    const { state, http, replace } = await recover('#token=reference%ZZ&action=unknown');
    expect([state.token, state.action, state.complete()]).toEqual([
      'reference%ZZ',
      'unknown',
      false,
    ]);
    expect(replace).toHaveBeenCalledOnce();
    http.expectNone(() => true);
  });
  for (const kind of ['recovery', 'verification'])
    it(`request ${kind} posts raw email and displays exact returned status without clearing old notice while pending`, async () => {
      const { state, http } = await recover();
      state.email = ' Raw+email@example.invalid ';
      state.message.set('old');
      state.error.set('old error');
      state.request(kind);
      expect([state.message(), state.error(), state.busy()]).toEqual(['old', '', true]);
      const req = http.expectOne('/api/auth/' + kind + '/request');
      expect(req.request.method).toBe('POST');
      expect(req.request.body).toEqual({ email: ' Raw+email@example.invalid ' });
      req.flush({ status: 'Reference generic eligibility notice' });
      expect([state.message(), state.busy(), state.email, state.complete()]).toEqual([
        'Reference generic eligibility notice',
        false,
        ' Raw+email@example.invalid ',
        false,
      ]);
    });
  it('request failure retains email/token/action/notice, only clearing busy and showing detail', async () => {
    const { state, http } = await recover('#token=reference&action=reset');
    state.email = 'keep';
    state.message.set('old');
    state.request('recovery');
    failure(http.expectOne('/api/auth/recovery/request'));
    expect([
      state.email,
      state.token,
      state.action,
      state.message(),
      state.error(),
      state.busy(),
    ]).toEqual(['keep', 'reference', 'reset', 'old', 'Reference rejected', false]);
  });
  for (const action of ['verify', 'activate', 'reset', 'unknown', ''])
    for (const code of ['', ' Raw code '])
      it(`finish retains original action dispatch/body/clear order: ${action || 'empty'}, factor length ${code.length}`, async () => {
        const { state, http } = await recover('#token=reference%2Bcap&action=' + action);
        state.password = ' Raw new password ';
        state.code = code;
        state.email = 'keep';
        state.message.set('old');
        state.finish();
        expect([state.busy(), state.error(), state.message()]).toEqual([true, '', 'old']);
        const path =
          action === 'verify'
            ? 'verification/complete'
            : action === 'activate'
              ? 'activate'
              : 'recovery/complete';
        const req = http.expectOne('/api/auth/' + path);
        expect(req.request.urlWithParams).not.toContain('reference');
        expect(req.request.body).toEqual(
          action === 'verify'
            ? { token: 'reference+cap' }
            : {
                token: 'reference+cap',
                new_password: ' Raw new password ',
                totp_code: code || null,
              },
        );
        req.flush({ status: 'Reference finished status' });
        expect([
          state.token,
          state.password,
          state.code,
          state.email,
          state.action,
          state.message(),
          state.complete(),
          state.busy(),
        ]).toEqual(['', '', '', 'keep', action, 'Reference finished status', true, false]);
      });
  it('failed completion retains token/password/factor for retry and original message, no auth refresh/navigation', async () => {
    const { state, http } = await recover('#token=reference&action=reset');
    state.password = 'retained';
    state.code = 'retained code';
    state.message.set('old');
    state.finish();
    failure(http.expectOne('/api/auth/recovery/complete'));
    expect([
      state.token,
      state.password,
      state.code,
      state.complete(),
      state.busy(),
      state.message(),
      state.error(),
    ]).toEqual([
      'reference',
      'retained',
      'retained code',
      false,
      false,
      'old',
      'Reference rejected',
    ]);
    http.expectNone(() => true);
  });
  it('overlapping completion requests capture original token and retain late failure after success', async () => {
    const { state, http } = await recover('#token=reference&action=verify');
    state.finish();
    state.finish();
    const requests = http.match('/api/auth/verification/complete');
    requests[1].flush({ status: 'success' });
    failure(requests[0], 'older error');
    expect(state.complete()).toBe(true);
    expect(state.token).toBe('');
    expect(state.error()).toBe('older error');
    expect(state.message()).toBe('success');
  });
});
