import { provideHttpClient, withInterceptors } from '@angular/common/http';
import { HttpTestingController, provideHttpClientTesting } from '@angular/common/http/testing';
import { TestBed } from '@angular/core/testing';
import type { ActivatedRouteSnapshot, RouterStateSnapshot } from '@angular/router';
import { Router, UrlTree, provideRouter } from '@angular/router';
import { firstValueFrom, isObservable } from 'rxjs';

import { AuthService } from './auth.service';
import type { AuthState } from './auth.models';
import { sessionInterceptor } from './session.interceptor';
import { workspaceGuard } from './workspace.guard';

const anonymous: AuthState = {
  auth_enabled: true,
  user: null,
  registration_enabled: false,
  require_mfa: false,
  mfa_authenticated: false,
  database_isolation: 'rls',
};
const member = {
  id: 'u1',
  email: 'reference@example.test',
  role: 'member' as const,
  workspace_id: 'w1',
  workspace: 'Reference',
  mfa_enrolled: false,
  email_verified: true,
};

describe('auth preservation contracts', () => {
  let http: HttpTestingController;
  beforeEach(() => {
    TestBed.configureTestingModule({
      providers: [
        provideRouter([]),
        provideHttpClient(withInterceptors([sessionInterceptor])),
        provideHttpClientTesting(),
      ],
    });
    http = TestBed.inject(HttpTestingController);
  });
  afterEach(() => http.verify());

  it('projects the full refresh state and clears the user on verification-required registration', () => {
    const auth = TestBed.inject(AuthService);
    auth.refresh().subscribe();
    http.expectOne('/api/auth/me').flush({
      ...anonymous,
      user: member,
      require_mfa: true,
      mfa_authenticated: true,
      registration_enabled: true,
    });
    expect(auth.user()).toEqual(member);
    expect([
      auth.enabled(),
      auth.requireMfa(),
      auth.mfaAuthenticated(),
      auth.registrationEnabled(),
    ]).toEqual([true, true, true, true]);
    expect(auth.databaseIsolation()).toBe('rls');
    const body = { email: member.email, password: 'synthetic-only' };
    auth.login(body, true).subscribe();
    const request = http.expectOne('/api/auth/register');
    expect(request.request.body).toEqual(body);
    request.flush({ verification_required: true });
    expect(auth.user()).toBeNull();
  });

  it('keeps login and logout bodies and user transitions', () => {
    const auth = TestBed.inject(AuthService);
    const body = { email: member.email, password: 'synthetic-only', totp_code: '000000' };
    auth.login(body, false).subscribe();
    const login = http.expectOne('/api/auth/login');
    expect(login.request.body).toEqual(body);
    login.flush(member);
    expect(auth.user()).toEqual(member);
    auth.logout().subscribe();
    const logout = http.expectOne('/api/auth/logout');
    expect(logout.request.body).toEqual({});
    logout.flush(null);
    expect(auth.user()).toBeNull();
  });

  for (const [path, state, expected] of [
    ['overview', { ...anonymous, auth_enabled: false }, true],
    ['overview', anonymous, '/account'],
    ['overview', { ...anonymous, user: member }, true],
    ['overview', { ...anonymous, user: member, require_mfa: true }, '/security'],
    ['overview', { ...anonymous, user: { ...member, mfa_enrolled: true } }, '/security'],
    ['security', { ...anonymous, user: member, require_mfa: true }, true],
    ['overview', { ...anonymous, user: member, require_mfa: true, mfa_authenticated: true }, true],
  ] as const) {
    it(`retains guard decision ${path}/${String(expected)}/${JSON.stringify(state)}`, async () => {
      const result = TestBed.runInInjectionContext(() =>
        workspaceGuard(
          { routeConfig: { path } } as ActivatedRouteSnapshot,
          {} as RouterStateSnapshot,
        ),
      );
      if (!isObservable(result)) throw new Error('expected observable guard');
      const value = firstValueFrom(result);
      http.expectOne('/api/auth/me').flush(state);
      const resolved = await value;
      expect(
        resolved instanceof UrlTree ? TestBed.inject(Router).serializeUrl(resolved) : resolved,
      ).toBe(expected);
    });
  }

  for (const [url, redirected] of [
    ['/api/inventories', true],
    ['/api/auth/login', false],
    ['/api/supplier-portal/request', false],
  ] as const) {
    it(`retains 401 redirect exemption for ${url}`, () => {
      const navigate = vi.spyOn(TestBed.inject(Router), 'navigateByUrl').mockResolvedValue(true);
      TestBed.inject(AuthService); // Construct the same shared session boundary.
      // Exercise the registered interceptor through the real HttpClient testing backend.
      TestBed.inject(importHttpClient)
        .get(url)
        .subscribe({ error: () => undefined });
      http.expectOne(url).flush({}, { status: 401, statusText: 'Unauthorized' });
      if (redirected) expect(navigate).toHaveBeenCalledWith('/account');
      else expect(navigate).not.toHaveBeenCalled();
    });
  }
});

import { HttpClient as importHttpClient } from '@angular/common/http';
