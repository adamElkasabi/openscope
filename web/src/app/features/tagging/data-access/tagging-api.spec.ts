import { provideHttpClient } from '@angular/common/http';
import { HttpTestingController, provideHttpClientTesting } from '@angular/common/http/testing';
import { TestBed } from '@angular/core/testing';
import { TaggingApi } from './tagging.api';
import { CATALOG, REPORT, VALIDATION, BASE_PARAMS } from '../testing/tagging.fixtures';
describe('Native tagging HTTP owner without routes/state/views', () => {
  beforeEach(() =>
    TestBed.configureTestingModule({
      providers: [provideHttpClient(), provideHttpClientTesting()],
    }),
  );
  afterEach(() => TestBed.inject(HttpTestingController).verify());
  it('owns all exact GET paths and both blob variants without dropping blank, zero or raw query values', () => {
    const api = TestBed.inject(TaggingApi),
      http = TestBed.inject(HttpTestingController),
      params = {
        ...BASE_PARAMS,
        entity_identifier: ' raw + & / é ',
        prior_id: '0',
        net_revenue: '0',
        ets_share: '0',
      };
    api.catalog().subscribe((v) => expect(v).toEqual(CATALOG));
    api.coverage(7, params).subscribe((v) => expect(v).toEqual(REPORT));
    api.validate(7, params).subscribe((v) => expect(v).toEqual(VALIDATION));
    api.download(7, false, params).subscribe();
    api.download(7, true, params).subscribe();
    const requests = http.match(() => true);
    expect(
      requests.map((r) => [
        r.request.method,
        r.request.url,
        r.request.responseType,
        r.request.body,
      ]),
    ).toEqual([
      ['GET', '/api/xbrl/taxonomies', 'json', null],
      ['GET', '/api/inventories/7/disclosure/tagging', 'json', null],
      ['GET', '/api/inventories/7/disclosure/xbrl/validation', 'json', null],
      ['GET', '/api/inventories/7/disclosure/xbrl', 'blob', null],
      ['GET', '/api/inventories/7/disclosure/xbrl/bundle', 'blob', null],
    ]);
    for (const req of requests.slice(1)) {
      expect(req.request.params.keys()).toEqual(Object.keys(params));
      for (const [k, v] of Object.entries(params)) expect(req.request.params.get(k)).toBe(v);
    }
    const responses = [CATALOG, REPORT, VALIDATION, new Blob(['instance']), new Blob(['bundle'])];
    requests.forEach((req, i) => req.flush(responses[i]));
  });
  it('propagates failures without hidden validation, retries or replacement parameters', () => {
    const api = TestBed.inject(TaggingApi),
      http = TestBed.inject(HttpTestingController);
    let error: unknown;
    api.validate(7, BASE_PARAMS).subscribe({ error: (e) => (error = e) });
    http
      .expectOne((r) => r.url === '/api/inventories/7/disclosure/xbrl/validation')
      .flush({ detail: 'native rejection' }, { status: 422, statusText: 'Invalid' });
    expect(error).toMatchObject({ status: 422, error: { detail: 'native rejection' } });
  });
});
