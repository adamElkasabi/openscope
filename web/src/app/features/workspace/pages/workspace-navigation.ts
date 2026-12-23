import { inject } from '@angular/core';
import type { Provider } from '@angular/core';
import { Router } from '@angular/router';
import { WORKSPACE_NAVIGATION } from '../data-access/workspace.navigation';
/** Original fire-and-forget navigation, provided separately per consuming route. */
export const WORKSPACE_NAVIGATION_PROVIDER: Provider = {
  provide: WORKSPACE_NAVIGATION,
  useFactory: () => {
    const router = inject(Router);
    return (url: string) => {
      void router.navigateByUrl(url);
    };
  },
};
