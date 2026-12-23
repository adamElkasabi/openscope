import { InjectionToken } from '@angular/core';
/** Supplied by the route composition owner; state does not import Router. */
export const WORKSPACE_NAVIGATION = new InjectionToken<(url: string) => void>(
  'workspace navigation',
);
