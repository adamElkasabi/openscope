import { inject } from '@angular/core';
import type { CanActivateFn } from '@angular/router';
import { Router } from '@angular/router';
import { catchError, map, of } from 'rxjs';
import { AuthService } from './auth.service';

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
