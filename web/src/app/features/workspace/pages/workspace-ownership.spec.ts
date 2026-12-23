import { provideHttpClient } from '@angular/common/http';
import { HttpTestingController, provideHttpClientTesting } from '@angular/common/http/testing';
import { TestBed } from '@angular/core/testing';
import { Router, provideRouter } from '@angular/router';
import { AccountPage } from './account';
import { SecurityPage } from './security';
import { RecoverPage } from './recover';
import { AccountState } from '../state/account.state';
import { SecurityState } from '../state/security.state';
import { RecoverState } from '../state/recover.state';
import { RecoveryCapability } from '../data-access/recovery.capability';
import { AuthService } from '../../../core/auth/auth.service';
import { ADMIN, status } from '../testing/workspace.fixtures';
describe('Native workspace route scope, navigation and original subscription lifetime', () => {
  beforeEach(() =>
    TestBed.configureTestingModule({
      providers: [provideHttpClient(), provideHttpClientTesting(), provideRouter([])],
    }),
  );
  afterEach(() => {
    TestBed.inject(HttpTestingController).verify();
    vi.restoreAllMocks();
    vi.unstubAllGlobals();
  });
  it('account drafts/errors are separate per route while both compose the existing shared AuthService', () => {
    expect(() => TestBed.inject(AccountState)).toThrow();
    const a = TestBed.createComponent(AccountPage),
      b = TestBed.createComponent(AccountPage),
      sa = a.debugElement.injector.get(AccountState),
      sb = b.debugElement.injector.get(AccountState),
      http = TestBed.inject(HttpTestingController);
    http.match('/api/auth/me').forEach((r) => r.flush(status(null)));
    sa.email = 'private draft';
    sa.member.email = 'private invitation';
    expect(sa).not.toBe(sb);
    expect(sb.email).toBe('');
    expect(sb.member.email).toBe('');
    expect(sa.auth).toBe(sb.auth);
    expect(sa.auth).toBe(TestBed.inject(AuthService));
    a.destroy();
    b.destroy();
  });
  it('security state is route-local, not a second shared session store', () => {
    expect(() => TestBed.inject(SecurityState)).toThrow();
    const a = TestBed.createComponent(SecurityPage),
      b = TestBed.createComponent(SecurityPage),
      sa = a.debugElement.injector.get(SecurityState),
      sb = b.debugElement.injector.get(SecurityState),
      http = TestBed.inject(HttpTestingController);
    http.match('/api/auth/me').forEach((r) => r.flush(status(null)));
    sa.secret.set('private setup');
    sa.recoveryCodes.set(['private recovery']);
    expect(sb.secret()).toBe('');
    expect(sb.recoveryCodes()).toEqual([]);
    expect(sa.auth).toBe(sb.auth);
    a.destroy();
    b.destroy();
  });
  it('recovery state/capture are route-local and recreation cannot recover a scrubbed capability', () => {
    expect(() => TestBed.inject(RecoverState)).toThrow();
    expect(() => TestBed.inject(RecoveryCapability)).toThrow();
    const location = { hash: '#token=reference-private&action=reset', pathname: '/recover' },
      replace = vi.fn(() => (location.hash = ''));
    vi.stubGlobal('location', location);
    vi.stubGlobal('history', { replaceState: replace });
    const a = TestBed.createComponent(RecoverPage),
      sa = a.debugElement.injector.get(RecoverState);
    expect(sa.token).toBe('reference-private');
    a.destroy();
    const b = TestBed.createComponent(RecoverPage),
      sb = b.debugElement.injector.get(RecoverState);
    expect(sb).not.toBe(sa);
    expect(sb.token).toBe('');
    expect(sb.action).toBe('');
    expect(replace).toHaveBeenCalledOnce();
    b.destroy();
  });
  it('account navigation still completes after route destruction without adding cancellation', () => {
    const f = TestBed.createComponent(AccountPage),
      state = f.debugElement.injector.get(AccountState),
      http = TestBed.inject(HttpTestingController),
      navigate = vi.spyOn(TestBed.inject(Router), 'navigateByUrl').mockResolvedValue(true);
    http.expectOne('/api/auth/me').flush(status(null));
    state.submit();
    const req = http.expectOne('/api/auth/login');
    f.destroy();
    expect(req.cancelled).toBe(false);
    req.flush(ADMIN);
    expect(navigate).toHaveBeenCalledExactlyOnceWith('/overview');
    expect(state.auth.user()).toEqual(ADMIN);
  });
  it('security revoke still clears the shared user and navigates after destruction without a new busy transition', () => {
    const f = TestBed.createComponent(SecurityPage),
      state = f.debugElement.injector.get(SecurityState),
      http = TestBed.inject(HttpTestingController),
      navigate = vi.spyOn(TestBed.inject(Router), 'navigateByUrl').mockResolvedValue(true);
    http.expectOne('/api/auth/me').flush(status(null));
    state.auth.user.set(ADMIN);
    state.revoke();
    const req = http.expectOne('/api/auth/sessions/revoke');
    f.destroy();
    expect(req.cancelled).toBe(false);
    req.flush({});
    expect(state.auth.user()).toBeNull();
    expect(navigate).toHaveBeenCalledExactlyOnceWith('/account');
  });
  it('recovery completion still updates/clears original fields after destruction, without a cached second token', () => {
    vi.stubGlobal('location', { hash: '#token=reference&action=reset', pathname: '/recover' });
    vi.stubGlobal('history', { replaceState: vi.fn() });
    const f = TestBed.createComponent(RecoverPage),
      state = f.debugElement.injector.get(RecoverState),
      http = TestBed.inject(HttpTestingController);
    state.password = 'new password';
    state.finish();
    const req = http.expectOne('/api/auth/recovery/complete');
    f.destroy();
    expect(req.cancelled).toBe(false);
    req.flush({ status: 'completed' });
    expect(state.token).toBe('');
    expect(state.password).toBe('');
    expect(state.complete()).toBe(true);
  });
});
