import { provideHttpClient } from '@angular/common/http';
import { HttpTestingController, provideHttpClientTesting } from '@angular/common/http/testing';
import { TestBed } from '@angular/core/testing';
import { PcafApi } from './pcaf.api';
import { COVERAGE, TEMPLATES, PORTFOLIO, RESULT, SAVED } from '../testing/pcaf.fixtures';
describe('Native PCAF HTTP owner', () => {
  beforeEach(() =>
    TestBed.configureTestingModule({
      providers: [provideHttpClient(), provideHttpClientTesting()],
    }),
  );
  afterEach(() => TestBed.inject(HttpTestingController).verify());
  it('owns all five exact wire contracts without requiring a route/state', () => {
    const api = TestBed.inject(PcafApi),
      http = TestBed.inject(HttpTestingController);
    api.methodology().subscribe((v) => expect(v).toEqual(COVERAGE));
    api.templates().subscribe((v) => expect(v).toEqual(TEMPLATES));
    api.portfolios().subscribe((v) => expect(v).toEqual([SAVED]));
    for (const [url, response] of [
      ['methodology', COVERAGE],
      ['templates', TEMPLATES],
      ['portfolios', [SAVED]],
    ] as const) {
      const req = http.expectOne('/api/pcaf/' + url);
      expect(req.request.method).toBe('GET');
      expect(req.request.body).toBeNull();
      req.flush(response);
    }
    api.calculate(PORTFOLIO).subscribe((v) => expect(v).toEqual(RESULT));
    let req = http.expectOne('/api/pcaf/calculate');
    expect(req.request.method).toBe('POST');
    expect(req.request.body).toBe(PORTFOLIO);
    req.flush(RESULT);
    api.save(PORTFOLIO).subscribe((v) => expect(v).toEqual(SAVED));
    req = http.expectOne('/api/pcaf/portfolios');
    expect(req.request.method).toBe('POST');
    expect(req.request.body).toBe(PORTFOLIO);
    req.flush(SAVED);
  });
  it('propagates server errors unchanged rather than masking transport failure', () => {
    const api = TestBed.inject(PcafApi),
      http = TestBed.inject(HttpTestingController);
    let error: unknown;
    api.calculate(PORTFOLIO).subscribe({ error: (e) => (error = e) });
    http
      .expectOne('/api/pcaf/calculate')
      .flush({ detail: 'Native error' }, { status: 422, statusText: 'Invalid' });
    expect(error).toMatchObject({ status: 422, error: { detail: 'Native error' } });
  });
});
