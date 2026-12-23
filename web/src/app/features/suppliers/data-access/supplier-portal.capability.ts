import { Injectable } from '@angular/core';
/** Provided per portal route. No storage, root-scoped token cache or new URL policy. */
@Injectable()
export class SupplierPortalCapability {
  readonly token = new URLSearchParams(location.hash.slice(1)).get('token') ?? '';
  clearFragment(): void {
    history.replaceState(history.state, '', location.pathname + location.search);
  }
}
