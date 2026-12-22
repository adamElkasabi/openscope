import { provideHttpClient } from '@angular/common/http';
import { HttpTestingController, provideHttpClientTesting } from '@angular/common/http/testing';
import { TestBed } from '@angular/core/testing';
import { PlanningApi } from './planning.api';
import { SCENARIO, RESULT } from '../testing/planning.fixtures';

describe('planning independent HTTP preflight contracts', () => {
  let api: PlanningApi;
  let http: HttpTestingController;
  beforeEach(() => {
    TestBed.configureTestingModule({
      providers: [provideHttpClient(), provideHttpClientTesting()],
    });
    api = TestBed.inject(PlanningApi);
    http = TestBed.inject(HttpTestingController);
  });
  afterEach(() => http.verify());
  it('posts the exact scenario and returns the untouched simulation response', () => {
    api.pathway(7, SCENARIO).subscribe((r) => expect(r).toEqual(RESULT));
    const req = http.expectOne('/api/inventories/7/pathway');
    expect(req.request.method).toBe('POST');
    expect(req.request.body).toBe(SCENARIO);
    req.flush(RESULT);
  });
  for (const format of ['md', 'csv', 'json'] as const)
    it(`posts the same scenario and requests the ${format} blob`, () => {
      const blob = new Blob(['reference'], { type: 'text/plain' });
      api.targetsFile(7, SCENARIO, format).subscribe((r) => expect(r).toBe(blob));
      const req = http.expectOne(`/api/inventories/7/pathway/e1-4?format=${format}`);
      expect(req.request.method).toBe('POST');
      expect(req.request.responseType).toBe('blob');
      expect(req.request.body).toBe(SCENARIO);
      req.flush(blob);
    });
  it('loads the demo scenario using GET without a request body', () => {
    api.demoScenario().subscribe((r) => expect(r).toEqual(SCENARIO));
    const req = http.expectOne('/api/pathway/demo-scenario');
    expect(req.request.method).toBe('GET');
    expect(req.request.body).toBeNull();
    req.flush(SCENARIO);
  });
});
