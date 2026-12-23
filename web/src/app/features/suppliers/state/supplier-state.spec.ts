import { TestBed } from '@angular/core/testing';
import { provideHttpClient } from '@angular/common/http';
import { HttpTestingController, provideHttpClientTesting } from '@angular/common/http/testing';
import { SuppliersState } from './suppliers.state';
import { SupplierPortalState } from './supplier-portal.state';
import { SupplierPortalCapability } from '../data-access/supplier-portal.capability';
import { REQUEST, PORTAL } from '../testing/suppliers.fixtures';
describe('Native supplier state without routes or presentation', () => {
  afterEach(() => {
    TestBed.inject(HttpTestingController).verify();
    history.replaceState(null, '', '/');
  });
  it('owns original startup, preserves mutable draft identity and uses inventory null years without coercion', () => {
    history.replaceState(null, '', '/supplier-portal#token=state-reference');
    TestBed.configureTestingModule({
      providers: [
        SuppliersState,
        SupplierPortalState,
        SupplierPortalCapability,
        provideHttpClient(),
        provideHttpClientTesting(),
      ],
    });
    const workspace = TestBed.inject(SuppliersState),
      portal = TestBed.inject(SupplierPortalState),
      http = TestBed.inject(HttpTestingController);
    http.expectOne('/api/supplier-requests').flush([REQUEST]);
    http.expectOne('/api/supplier-portal/request').flush(PORTAL);
    const model = workspace.model,
      pmodel = portal.model;
    workspace.patchModel({ supplier: 'new' });
    workspace.setNote(17, 'note');
    portal.patchModel({ scope1_tco2e: 0, contact_name: 'raw' });
    expect(workspace.model).toBe(model);
    expect(portal.model).toBe(pmodel);
    expect(workspace.notes[17]).toBe('note');
    workspace.allocate(REQUEST);
    const list = [
      { id: 7, name: 'Unknown year', reporting_year: null },
      { id: 8, name: 'Match', reporting_year: 2025 },
    ];
    http.expectOne('/api/inventories').flush(list);
    expect(workspace.inventories()).toEqual(list);
    expect(JSON.parse(workspace.allocationText).inventory_id).toBe(8);
  });
});
