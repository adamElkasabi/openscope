import { provideHttpClient } from '@angular/common/http';
import { HttpTestingController, provideHttpClientTesting } from '@angular/common/http/testing';
import { TestBed } from '@angular/core/testing';

import { InventoryApi } from './inventory.api';

/** Captured against the pristine Step 13 client before extracting inventory transport. */
describe('inventory HTTP preservation contracts', () => {
  let api: InventoryApi;
  let http: HttpTestingController;
  beforeEach(() => {
    TestBed.configureTestingModule({
      providers: [provideHttpClient(), provideHttpClientTesting()],
    });
    api = TestBed.inject(InventoryApi);
    http = TestBed.inject(HttpTestingController);
  });
  afterEach(() => http.verify());

  it('keeps inventory listing, detail and deletion URLs and verbs', () => {
    api.inventories().subscribe((value) => expect(value).toEqual([]));
    http.expectOne('/api/inventories').flush([]);
    api.inventory(7).subscribe((value) => expect(value.id).toBe(7));
    http.expectOne('/api/inventories/7').flush({ id: 7 });
    api.deleteInventory(7).subscribe();
    const deletion = http.expectOne('/api/inventories/7');
    expect(deletion.request.method).toBe('DELETE');
    deletion.flush(null);
  });

  for (const scope of [undefined, null, 0, 1, 2, 3]) {
    it(`preserves the exact scope query for ${String(scope)}`, () => {
      api.lines(9, scope).subscribe((value) => expect(value).toEqual([]));
      const request = http.expectOne((r) => r.url === '/api/inventories/9/lines');
      expect(request.request.method).toBe('GET');
      expect(request.request.params.toString()).toBe(scope == null ? '' : `scope=${scope}`);
      request.flush([]);
    });
  }

  for (const year of [undefined, null, 0, 2025]) {
    for (const derive of [undefined, false, true]) {
      it(`preserves multipart omission rules: year=${String(year)}, derive=${String(derive)}`, () => {
        const file = new File(['activity_id,quantity\nA1,2\n'], 'activities.csv');
        api
          .uploadInventory(file, {
            name: 'Synthetic inventory',
            gwp_set: 'AR5',
            reporting_year: year,
            derive_cat3: derive,
          })
          .subscribe((value) => expect(value.id).toBe(11));
        const request = http.expectOne('/api/inventories');
        expect(request.request.method).toBe('POST');
        const body = request.request.body as FormData;
        expect(body.get('file')).toBe(file);
        expect(body.get('name')).toBe('Synthetic inventory');
        expect(body.get('gwp_set')).toBe('AR5');
        expect(body.get('reporting_year')).toBe(year ? String(year) : null);
        expect(body.get('derive_cat3')).toBe(derive ? 'true' : null);
        expect([...body.keys()].sort()).toEqual(
          [
            'file',
            'gwp_set',
            'name',
            ...(year ? ['reporting_year'] : []),
            ...(derive ? ['derive_cat3'] : []),
          ].sort(),
        );
        request.flush({ id: 11 });
      });
    }
  }

  it('keeps HTTP error identity at the transport boundary', () => {
    const detail = { detail: 'No such inventory' };
    api.inventory(404).subscribe({
      next: () => {
        throw new Error('unexpected success');
      },
      error: (error: unknown) => expect(error).toMatchObject({ status: 404, error: detail }),
    });
    http.expectOne('/api/inventories/404').flush(detail, { status: 404, statusText: 'Not Found' });
  });
});
