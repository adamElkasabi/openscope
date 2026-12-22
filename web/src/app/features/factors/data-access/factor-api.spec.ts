import { provideHttpClient } from '@angular/common/http';
import { HttpTestingController, provideHttpClientTesting } from '@angular/common/http/testing';
import { TestBed } from '@angular/core/testing';
import { FactorsApi } from './factor.api';
import { REFERENCE_PAGE } from '../testing/factor.fixtures';

/** These assertions first pass against the unchanged Step 14a aggregate client. */
describe('factor HTTP preservation contracts', () => {
  let api: FactorsApi;
  let http: HttpTestingController;
  beforeEach(() => {
    TestBed.configureTestingModule({
      providers: [provideHttpClient(), provideHttpClientTesting()],
    });
    api = TestBed.inject(FactorsApi);
    http = TestBed.inject(HttpTestingController);
  });
  afterEach(() => http.verify());

  for (const scope of [undefined, null, 0, 1, 2, 3]) {
    it(`preserves optional scope exactly: ${String(scope)}`, () => {
      api.factors({ scope }).subscribe((value) => expect(value).toEqual(REFERENCE_PAGE));
      const req = http.expectOne((r) => r.url === '/api/factors');
      expect(req.request.method).toBe('GET');
      expect(req.request.params.toString()).toBe(scope == null ? '' : `scope=${scope}`);
      req.flush(REFERENCE_PAGE);
    });
  }
  for (const spend of [undefined, false, true]) {
    it(`preserves spend-only query and verbatim search: ${String(spend)}`, () => {
      api.factors({ search: ' uk & diesel ', spend_only: spend, limit: 0, offset: 0 }).subscribe();
      const req = http.expectOne((r) => r.url === '/api/factors');
      expect(req.request.params.get('search')).toBe(' uk & diesel ');
      expect(req.request.params.get('spend_only')).toBe(spend === undefined ? null : String(spend));
      expect(req.request.params.get('limit')).toBe('0');
      expect(req.request.params.get('offset')).toBe('0');
      req.flush({ items: [], total: 0 });
    });
  }
  it('omits empty search and undefined limits without inventing defaults', () => {
    api.factors({ search: '' }).subscribe();
    const req = http.expectOne('/api/factors');
    expect(req.request.params.keys()).toEqual([]);
    req.flush({ items: [], total: 0 });
  });
  it('keeps review spend-factor lookup with its existing limit', () => {
    api.factors({ spend_only: true, limit: 2000 }).subscribe();
    const req = http.expectOne('/api/factors?spend_only=true&limit=2000');
    expect(req.request.method).toBe('GET');
    req.flush(REFERENCE_PAGE);
  });
  it('does not rewrite HTTP error details', () => {
    api.factors({}).subscribe({
      error: (error: unknown) =>
        expect(error).toMatchObject({
          status: 503,
          error: { detail: 'Factor source unavailable' },
        }),
    });
    http
      .expectOne('/api/factors')
      .flush({ detail: 'Factor source unavailable' }, { status: 503, statusText: 'Unavailable' });
  });
});
