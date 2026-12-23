import { Injectable } from '@angular/core';
/** One-time original fragment capture into route-owned state; no token cache/storage. */
@Injectable()
export class RecoveryCapability {
  capture(target: { token: string; action: string }) {
    const params = new URLSearchParams(location.hash.slice(1));
    target.token = params.get('token') ?? '';
    target.action = params.get('action') ?? '';
    if (target.token) history.replaceState(null, '', location.pathname);
  }
}
