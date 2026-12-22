import { provideHttpClient } from '@angular/common/http';
import { HttpTestingController, provideHttpClientTesting } from '@angular/common/http/testing';
import { TestBed } from '@angular/core/testing';
import { ClassificationApi } from './classification.api';
import { AUDIT, line, run } from '../testing/classification.fixtures';

describe('classification HTTP preflight preservation contracts', () => {
  let api: ClassificationApi;
  let http: HttpTestingController;
  beforeEach(() => {
    TestBed.configureTestingModule({
      providers: [provideHttpClient(), provideHttpClientTesting()],
    });
    api = TestBed.inject(ClassificationApi);
    http = TestBed.inject(HttpTestingController);
  });
  afterEach(() => http.verify());
  it('keeps run list/detail/audit URLs, verbs and wire responses', () => {
    api.runs().subscribe((value) => expect(value).toEqual([run()]));
    http.expectOne('/api/classification-runs').flush([run()]);
    api.run(7).subscribe((value) => expect(value).toEqual(run()));
    http.expectOne('/api/classification-runs/7').flush(run());
    api.audit(7).subscribe((value) => expect(value).toEqual([AUDIT]));
    http.expectOne('/api/classification-runs/7/audit').flush([AUDIT]);
  });
  for (const status of [undefined, null, '', 'needs_review', 'reviewed']) {
    it(`preserves line status omissions: ${String(status)}`, () => {
      api.runLines(7, status).subscribe((value) => expect(value).toEqual([line()]));
      const req = http.expectOne((r) => r.url === '/api/classification-runs/7/lines');
      expect(req.request.method).toBe('GET');
      expect(req.request.params.toString()).toBe(status ? `status=${status}` : '');
      req.flush([line()]);
    });
  }
  for (const currency of [undefined, '', 'USD'])
    for (const useLlm of [false, true]) {
      it(`preserves complete ledger multipart values: ${String(currency)} / ${useLlm}`, () => {
        const file = new File(['supplier,amount\nReference,12.5'], 'reference.csv');
        api
          .uploadLedger(file, { name: 'Reference upload', threshold: 0, use_llm: useLlm, currency })
          .subscribe();
        const req = http.expectOne('/api/classification-runs');
        expect(req.request.method).toBe('POST');
        const body = req.request.body as FormData;
        expect(body.get('file')).toBe(file);
        expect(body.get('name')).toBe('Reference upload');
        expect(body.get('threshold')).toBe('0');
        expect(body.get('use_llm')).toBe(String(useLlm));
        expect(body.get('currency')).toBe(currency || null);
        expect([...body.keys()].sort()).toEqual(
          ['file', 'name', 'threshold', 'use_llm', ...(currency ? ['currency'] : [])].sort(),
        );
        req.flush(run());
      });
    }
  it('keeps NaN threshold serialization rather than hiding invalid input', () => {
    api
      .uploadLedger(new File([], 'empty.csv'), { name: '', threshold: NaN, use_llm: false })
      .subscribe();
    const req = http.expectOne('/api/classification-runs');
    expect((req.request.body as FormData).get('threshold')).toBe('NaN');
    req.flush(run());
  });
  for (const id of ['plain', 'line/with ?#% ü']) {
    it(`encodes review line identifiers once: ${id}`, () => {
      const body = {
        action: 'override' as const,
        reviewer: 'Alice',
        note: ' note ',
        scope3_category: 4,
        factor_id: 'F-4',
      };
      api.review(7, id, body).subscribe((value) => expect(value).toEqual(line()));
      const req = http.expectOne(
        `/api/classification-runs/7/lines/${encodeURIComponent(id)}/review`,
      );
      expect(req.request.method).toBe('POST');
      expect(req.request.body).toEqual(body);
      req.flush(line());
    });
  }
  it('keeps export naming/body/response and HTTP error identity', () => {
    api
      .exportRun(7, ' Reference (spend-based)')
      .subscribe((value) =>
        expect(value).toEqual({ inventory_id: 9, activities: 1, pending_lines: 0 }),
      );
    const req = http.expectOne('/api/classification-runs/7/export');
    expect(req.request.method).toBe('POST');
    expect(req.request.body).toEqual({ name: ' Reference (spend-based)' });
    req.flush({ inventory_id: 9, activities: 1, pending_lines: 0 });
    api.run(404).subscribe({
      error: (error: unknown) =>
        expect(error).toMatchObject({ status: 404, error: { detail: 'Missing run' } }),
    });
    http
      .expectOne('/api/classification-runs/404')
      .flush({ detail: 'Missing run' }, { status: 404, statusText: 'Not Found' });
  });
});
