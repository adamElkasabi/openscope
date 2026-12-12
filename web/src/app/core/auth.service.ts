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
}
export interface AuthState {
  auth_enabled: boolean;
  user: WorkspaceUser | null;
}
@Injectable({ providedIn: 'root' })
export class AuthService {
  private readonly http = inject(HttpClient);
  readonly user = signal<WorkspaceUser | null>(null);
  readonly enabled = signal(false);
  refresh() {
    return this.http.get<AuthState>('/api/auth/me').pipe(
      tap((s) => {
        this.user.set(s.user);
        this.enabled.set(s.auth_enabled);
      }),
    );
  }
  login(body: { email: string; password: string; workspace?: string }, register: boolean) {
    return this.http
      .post<WorkspaceUser>(`/api/auth/${register ? 'register' : 'login'}`, body)
      .pipe(tap((user) => this.user.set(user)));
  }
  logout() {
    return this.http.post<void>('/api/auth/logout', {}).pipe(tap(() => this.user.set(null)));
  }
}
export const workspaceGuard: CanActivateFn = () => {
  const auth = inject(AuthService);
  const router = inject(Router);
  return auth.refresh().pipe(
    map((s) => !s.auth_enabled || !!s.user || router.createUrlTree(['/account'])),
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
