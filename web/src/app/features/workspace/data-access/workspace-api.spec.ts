import { provideHttpClient } from '@angular/common/http';
import { HttpTestingController, provideHttpClientTesting } from '@angular/common/http/testing';
import { TestBed } from '@angular/core/testing';
import { AccountApi } from './account.api';
import { SecurityApi } from './security.api';
import { RecoveryApi } from './recovery.api';
import { ADMIN, SESSIONS } from '../testing/workspace.fixtures';
describe('Native workspace transport without routes, session services or views', () => {
  beforeEach(() =>
    TestBed.configureTestingModule({
      providers: [provideHttpClient(), provideHttpClientTesting()],
    }),
  );
  afterEach(() => TestBed.inject(HttpTestingController).verify());
  it('owns member GET and invitation POST, preserving exact raw body identity and no password field', () => {
    const api = TestBed.inject(AccountApi),
      http = TestBed.inject(HttpTestingController),
      body = { email: ' Raw member ', role: 'viewer' };
    api.members().subscribe((v) => expect(v).toEqual([ADMIN]));
    api.invite(body).subscribe();
    const requests = http.match(() => true);
    expect(
      requests.map((r) => [
        r.request.method,
        r.request.url,
        r.request.params.keys(),
        r.request.headers.keys(),
      ]),
    ).toEqual([
      ['GET', '/api/auth/members', [], []],
      ['POST', '/api/auth/invitations', [], []],
    ]);
    expect(requests[1].request.body).toBe(body);
    requests[0].flush([ADMIN]);
    requests[1].flush({});
  });
  it('owns all five original security HTTP operations with exact paths, raw body references and response shapes', () => {
    const api = TestBed.inject(SecurityApi),
      http = TestBed.inject(HttpTestingController),
      setup = { current_password: ' Raw password ' },
      confirm = { code: ' Raw code ' },
      mutation = { current_password: ' Raw old ', new_password: ' Raw new ', totp_code: null };
    api.sessions().subscribe((v) => expect(v).toEqual(SESSIONS));
    api.setup(setup).subscribe((v) => expect(v.secret).toBe('reference key'));
    api.confirm(confirm).subscribe((v) => expect(v.recovery_codes).toEqual(['reference recovery']));
    api.mutate('/api/auth/password', mutation).subscribe();
    api.revoke().subscribe();
    const requests = http.match(() => true);
    expect(requests.map((r) => [r.request.method, r.request.url])).toEqual([
      ['GET', '/api/auth/sessions'],
      ['POST', '/api/auth/mfa/setup'],
      ['POST', '/api/auth/mfa/confirm'],
      ['POST', '/api/auth/password'],
      ['POST', '/api/auth/sessions/revoke'],
    ]);
    expect(requests[1].request.body).toBe(setup);
    expect(requests[2].request.body).toBe(confirm);
    expect(requests[3].request.body).toBe(mutation);
    expect(requests[4].request.body).toEqual({});
    [
      SESSIONS,
      { secret: 'reference key' },
      { user: ADMIN, recovery_codes: ['reference recovery'] },
      {},
      {},
    ].forEach((v, i) => requests[i].flush(v));
  });
  it('keeps recovery/verification request dispatch and all completion bodies explicit per call; no capability in URL/header/cache', () => {
    const api = TestBed.inject(RecoveryApi),
      http = TestBed.inject(HttpTestingController),
      email = { email: ' Raw email ' },
      first = { token: 'reference-first', new_password: ' Raw new ', totp_code: ' Raw factor ' },
      second = { token: 'reference-second' };
    api.request('verification', email).subscribe();
    api.complete('recovery/complete', first).subscribe();
    api.complete('verification/complete', second).subscribe();
    const requests = http.match(() => true);
    expect(
      requests.map((r) => [
        r.request.method,
        r.request.url,
        r.request.params.keys(),
        r.request.headers.keys(),
      ]),
    ).toEqual([
      ['POST', '/api/auth/verification/request', [], []],
      ['POST', '/api/auth/recovery/complete', [], []],
      ['POST', '/api/auth/verification/complete', [], []],
    ]);
    expect(requests[0].request.body).toBe(email);
    expect(requests[1].request.body).toBe(first);
    expect(requests[2].request.body).toBe(second);
    requests.forEach((r) => r.flush({ status: 'generic' }));
  });
  it('propagates original errors without retry, auth refresh or implicit body normalization', () => {
    const api = TestBed.inject(RecoveryApi),
      http = TestBed.inject(HttpTestingController);
    let error: unknown;
    api.complete('activate', { token: 'reference' }).subscribe({ error: (e) => (error = e) });
    http
      .expectOne('/api/auth/activate')
      .flush({ detail: 'Reference rejection' }, { status: 409, statusText: 'Conflict' });
    expect(error).toMatchObject({ status: 409, error: { detail: 'Reference rejection' } });
  });
});
