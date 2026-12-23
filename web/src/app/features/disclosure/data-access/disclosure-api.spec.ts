import { provideHttpClient } from '@angular/common/http';
import { HttpTestingController, provideHttpClientTesting } from '@angular/common/http/testing';
import { TestBed } from '@angular/core/testing';
import { DisclosureApi } from './disclosure.api';
import type { DisclosureQuery } from '../data-access/disclosure.models';
import { REPORT } from '../testing/disclosure.fixtures';
describe('disclosure independent original HTTP and export contracts', () => {
  let api: DisclosureApi;
  let http: HttpTestingController;
  beforeEach(() => {
    TestBed.configureTestingModule({
      providers: [provideHttpClient(), provideHttpClientTesting()],
    });
    api = TestBed.inject(DisclosureApi);
    http = TestBed.inject(HttpTestingController);
  });
  afterEach(() => http.verify());
  it('uses GET and omits null/undefined/empty query values, not numeric zero', () => {
    api
      .disclosure(7, {
        framework: 'esrs',
        prior_id: null,
        base_id: undefined,
        net_revenue: 0,
        revenue_currency: '',
        ets_share: 0,
      })
      .subscribe((r) => expect(r).toEqual(REPORT));
    const req = http.expectOne(
      '/api/inventories/7/disclosure?framework=esrs&net_revenue=0&ets_share=0',
    );
    expect(req.request.method).toBe('GET');
    expect(req.request.body).toBeNull();
    req.flush(REPORT);
  });
  const query: DisclosureQuery = {
    framework: 'esrs',
    prior_id: 9,
    base_id: 11,
    net_revenue: 12.5,
    revenue_currency: ' EUR / +? ',
    ets_share: 0,
    grid_fossil: 0,
    grid_nuclear: 20,
    grid_renewable: 80,
  };
  it('preserves all query fields and round-trips URI encoding exactly once', () => {
    api.disclosure(7, query).subscribe();
    const req = http.expectOne((r) => r.url === '/api/inventories/7/disclosure');
    expect(req.request.params.keys()).toEqual(Object.keys(query));
    for (const [k, v] of Object.entries(query)) expect(req.request.params.get(k)).toBe(String(v));
    expect(req.request.urlWithParams).toContain('revenue_currency=%20EUR%20/%20%2B?%20');
    req.flush(REPORT);
  });
  for (const format of ['csv', 'md', 'json'] as const)
    it(`builds ${format} export with the same fields plus format and no HTTP side effect`, () => {
      const raw = api.disclosureExportUrl(7, query, format);
      const url = new URL(raw, 'https://example.test');
      expect(url.pathname).toBe('/api/inventories/7/disclosure/export');
      expect([...url.searchParams.keys()]).toEqual([...Object.keys(query), 'format']);
      for (const [k, v] of Object.entries(query)) expect(url.searchParams.get(k)).toBe(String(v));
      expect(url.searchParams.get('format')).toBe(format);
    });
  it('retains ISSB query and NaN serialization without inventing client validation', () => {
    api.disclosure(0, { framework: 'issb', net_revenue: NaN }).subscribe();
    const req = http.expectOne('/api/inventories/0/disclosure?framework=issb&net_revenue=NaN');
    req.flush(REPORT);
    expect(api.disclosureExportUrl(0, { framework: 'issb' }, 'csv')).toBe(
      '/api/inventories/0/disclosure/export?framework=issb&format=csv',
    );
  });
});
