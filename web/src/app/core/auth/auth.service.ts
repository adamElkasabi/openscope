import { HttpClient } from '@angular/common/http';
import { Injectable, inject, signal } from '@angular/core';
import { tap } from 'rxjs';
import type { WorkspaceUser, AuthState } from './auth.models';

@Injectable({ providedIn: 'root' })
export class AuthService {
  private readonly http = inject(HttpClient);
  readonly user = signal<WorkspaceUser | null>(null);
  readonly enabled = signal(false);
  readonly registrationEnabled = signal(false);
  readonly requireMfa = signal(false);
  readonly mfaAuthenticated = signal(false);
  readonly databaseIsolation = signal('');
  refresh() {
    return this.http.get<AuthState>('/api/auth/me').pipe(
      tap((s) => {
        this.user.set(s.user);
        this.enabled.set(s.auth_enabled);
        this.registrationEnabled.set(s.registration_enabled);
        this.requireMfa.set(s.require_mfa);
        this.mfaAuthenticated.set(s.mfa_authenticated);
        this.databaseIsolation.set(s.database_isolation);
      }),
    );
  }
  login(
    body: { email: string; password: string; workspace?: string; totp_code?: string },
    register: boolean,
  ) {
    return this.http
      .post<WorkspaceUser | { verification_required: true }>(
        `/api/auth/${register ? 'register' : 'login'}`,
        body,
      )
      .pipe(tap((result) => this.user.set('id' in result ? result : null)));
  }
  logout() {
    return this.http.post<void>('/api/auth/logout', {}).pipe(tap(() => this.user.set(null)));
  }
}
