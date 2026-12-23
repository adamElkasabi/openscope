import { TestBed } from '@angular/core/testing';
import { provideHttpClient } from '@angular/common/http';
import { HttpTestingController, provideHttpClientTesting } from '@angular/common/http/testing';
import { SuppliersPage } from './suppliers';
import { SupplierPortalPage } from './supplier-portal';
import { SuppliersState } from '../state/suppliers.state';
import { SupplierPortalState } from '../state/supplier-portal.state';
import { SupplierPortalCapability } from '../data-access/supplier-portal.capability';
import { REQUEST, PORTAL } from '../testing/suppliers.fixtures';
describe('Native supplier route scoping and preserved lifecycle', () => {
  beforeEach(() =>
    TestBed.configureTestingModule({
      providers: [provideHttpClient(), provideHttpClientTesting()],
    }),
  );
  afterEach(() => {
    TestBed.inject(HttpTestingController).verify();
    history.replaceState(null, '', '/');
  });
  it('provides separate workspace state per route instance, not in root', () => {
    expect(() => TestBed.inject(SuppliersState)).toThrow();
    const a = TestBed.createComponent(SuppliersPage),
      b = TestBed.createComponent(SuppliersPage),
      sa = a.debugElement.injector.get(SuppliersState),
      sb = b.debugElement.injector.get(SuppliersState),
      http = TestBed.inject(HttpTestingController);
    http.match('/api/supplier-requests').forEach((r) => r.flush([REQUEST]));
    sa.model.supplier = 'private draft';
    expect(sa).not.toBe(sb);
    expect(sb.model.supplier).toBe('');
    a.destroy();
    b.destroy();
  });
  it('does not retain a portal capability across route recreation after fragment scrubbing', () => {
    history.replaceState(null, '', '/supplier-portal#token=route-reference');
    const a = TestBed.createComponent(SupplierPortalPage),
      sa = a.debugElement.injector.get(SupplierPortalState),
      cap = a.debugElement.injector.get(SupplierPortalCapability),
      http = TestBed.inject(HttpTestingController);
    http.expectOne('/api/supplier-portal/request').flush(PORTAL);
    expect(cap.token).toBe('route-reference');
    a.destroy();
    const b = TestBed.createComponent(SupplierPortalPage),
      sb = b.debugElement.injector.get(SupplierPortalState);
    expect(sa).not.toBe(sb);
    expect(sb.portal()).toBeNull();
    expect(sb.error()).toContain('complete private invitation');
    expect(b.debugElement.injector.get(SupplierPortalCapability).token).toBe('');
    http.expectNone(() => true);
    b.destroy();
  });
  it('does not add destroy cancellation to existing workspace or portal subscriptions', () => {
    history.replaceState(null, '', '/supplier-portal#token=lifetime-reference');
    const a = TestBed.createComponent(SuppliersPage),
      b = TestBed.createComponent(SupplierPortalPage),
      sa = a.debugElement.injector.get(SuppliersState),
      sb = b.debugElement.injector.get(SupplierPortalState),
      http = TestBed.inject(HttpTestingController);
    const request = http.expectOne('/api/supplier-requests'),
      portal = http.expectOne('/api/supplier-portal/request');
    a.destroy();
    b.destroy();
    expect(request.cancelled).toBe(false);
    expect(portal.cancelled).toBe(false);
    request.flush([REQUEST]);
    portal.flush(PORTAL);
    expect(sa.requests()).toEqual([REQUEST]);
    expect(sb.portal()).toEqual(PORTAL);
  });
});
