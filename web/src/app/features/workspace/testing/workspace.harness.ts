import { AccountState } from '../state/account.state';
import { SecurityState } from '../state/security.state';
import { RecoverState } from '../state/recover.state';
import { vi } from 'vitest';
import { provideHttpClient } from '@angular/common/http';
import { HttpTestingController, provideHttpClientTesting } from '@angular/common/http/testing';
import { TestBed } from '@angular/core/testing';
import type { WritableSignal } from '@angular/core';
import { Router, provideRouter } from '@angular/router';
import { AccountPage } from '../pages/account';
import { SecurityPage } from '../pages/security';
import { RecoverPage } from '../pages/recover';
import type { WorkspaceUser, SessionInfo } from './workspace.reference-models';
import { ADMIN, SESSIONS, status } from './workspace.fixtures';
interface Common {
  error: WritableSignal<string>;
  message: WritableSignal<string>;
  busy: WritableSignal<boolean>;
}
export interface AccountHarness extends Common {
  auth: {
    user: WritableSignal<WorkspaceUser | null>;
    enabled: WritableSignal<boolean>;
    registrationEnabled: WritableSignal<boolean>;
    databaseIsolation: WritableSignal<string>;
  };
  members: WritableSignal<WorkspaceUser[]>;
  registering: boolean;
  email: string;
  password: string;
  totpCode: string;
  workspace: string;
  member: { email: string; password: string; role: string };
  loadMembers(): void;
  submit(): void;
  logout(): void;
  addMember(): void;
}
export interface SecurityHarness extends Common {
  auth: {
    user: WritableSignal<WorkspaceUser | null>;
    enabled: WritableSignal<boolean>;
    registrationEnabled: WritableSignal<boolean>;
    databaseIsolation: WritableSignal<string>;
  };
  secret: WritableSignal<string>;
  recoveryCodes: WritableSignal<string[]>;
  sessions: WritableSignal<SessionInfo[]>;
  password: string;
  code: string;
  oldPassword: string;
  newPassword: string;
  factorCode: string;
  disablePassword: string;
  disableCode: string;
  refresh(): void;
  setup(): void;
  confirm(): void;
  changePassword(): void;
  disableMfa(): void;
  mutate(path: string, body: object, message: string): void;
  revoke(): void;
  failed(e: unknown): void;
}
export interface RecoverHarness extends Common {
  complete: WritableSignal<boolean>;
  token: string;
  action: string;
  email: string;
  password: string;
  code: string;
  request(kind: string): void;
  finish(): void;
  failed(e: unknown): void;
}
export function configure(kind: 'account' | 'security' | 'recover', render = false) {
  TestBed.configureTestingModule({
    providers: [provideHttpClient(), provideHttpClientTesting(), provideRouter([])],
  });
  if (!render)
    TestBed.overrideComponent(
      kind === 'account' ? AccountPage : kind === 'security' ? SecurityPage : RecoverPage,
      { set: { template: '' } },
    );
}
export async function account(user: WorkspaceUser | null = ADMIN) {
  const fixture = TestBed.createComponent(AccountPage),
    state = fixture.debugElement.injector.get(AccountState) as unknown as AccountHarness,
    http = TestBed.inject(HttpTestingController),
    navigate = vi.spyOn(TestBed.inject(Router), 'navigateByUrl').mockResolvedValue(true);
  http.expectOne('/api/auth/me').flush(status(user));
  if (user?.role === 'admin') http.expectOne('/api/auth/members').flush([ADMIN]);
  await fixture.whenStable();
  return { fixture, state, http, navigate, el: fixture.nativeElement as HTMLElement };
}
export async function security(user: WorkspaceUser | null = ADMIN) {
  const fixture = TestBed.createComponent(SecurityPage),
    state = fixture.debugElement.injector.get(SecurityState) as unknown as SecurityHarness,
    http = TestBed.inject(HttpTestingController),
    navigate = vi.spyOn(TestBed.inject(Router), 'navigateByUrl').mockResolvedValue(true);
  http.expectOne('/api/auth/me').flush(status(user));
  if (user) http.expectOne('/api/auth/sessions').flush(SESSIONS);
  await fixture.whenStable();
  return { fixture, state, http, navigate, el: fixture.nativeElement as HTMLElement };
}
export async function recover(hash = '', pathname = '/recover', search = '?keep=original') {
  const replace = vi.fn();
  vi.stubGlobal('location', { hash, pathname, search });
  vi.stubGlobal('history', { replaceState: replace });
  const fixture = TestBed.createComponent(RecoverPage),
    state = fixture.debugElement.injector.get(RecoverState) as unknown as RecoverHarness,
    http = TestBed.inject(HttpTestingController);
  await fixture.whenStable();
  return { fixture, state, http, replace, el: fixture.nativeElement as HTMLElement };
}
export function failure(
  req: ReturnType<HttpTestingController['expectOne']>,
  detail = 'Reference rejected',
) {
  req.flush({ detail }, { status: 400, statusText: 'Rejected' });
}
export function refreshSecurity(http: HttpTestingController, user: WorkspaceUser | null = ADMIN) {
  http.expectOne('/api/auth/me').flush(status(user));
  if (user) http.expectOne('/api/auth/sessions').flush(SESSIONS);
}
export function verify() {
  TestBed.inject(HttpTestingController).verify();
  vi.restoreAllMocks();
  vi.unstubAllGlobals();
}
