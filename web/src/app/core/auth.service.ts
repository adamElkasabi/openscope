import { HttpClient, HttpErrorResponse, HttpInterceptorFn } from '@angular/common/http';
import { Injectable, inject, signal } from '@angular/core';
import { CanActivateFn, Router } from '@angular/router';
import { catchError, map, of, tap, throwError } from 'rxjs';

export interface WorkspaceUser {
  id: string;
  email: string;
  role: 'admin' | 'member' | 'viewer';
  workspace_id: string;
  workspace: string;
  mfa_enrolled: boolean;
  email_verified: boolean;
  mfa_required?: boolean;
}
export interface AuthState {
  auth_enabled: boolean;
  user: WorkspaceUser | null;
  registration_enabled: boolean;
  require_mfa: boolean;
  mfa_authenticated: boolean;
  database_isolation: string;
}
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
export const workspaceGuard: CanActivateFn = (route) => {
  const auth = inject(AuthService);
  const router = inject(Router);
  return auth.refresh().pipe(
    map((s) => {
      if (!s.auth_enabled) return true;
      if (!s.user) return router.createUrlTree(['/account']);
      if (
        (s.require_mfa || s.user.mfa_enrolled) &&
        !s.mfa_authenticated &&
        route.routeConfig?.path !== 'security'
      )
        return router.createUrlTree(['/security']);
      return true;
    }),
    catchError(() => of(router.createUrlTree(['/account']))),
  );
};
export const sessionInterceptor: HttpInterceptorFn = (req, next) => {
  const router = inject(Router);
  return next(req).pipe(
    catchError((error: HttpErrorResponse) => {
      if (
        error.status === 401 &&
        !req.url.includes('/auth/') &&
        !req.url.includes('/supplier-portal/')
      ) {
        void router.navigateByUrl('/account');
      }
      return throwError(() => error);
    }),
  );
};
