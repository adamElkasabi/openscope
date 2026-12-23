import { provideHttpClient } from '@angular/common/http';
import { HttpTestingController, provideHttpClientTesting } from '@angular/common/http/testing';
import { TestBed } from '@angular/core/testing';
import { SupplierPortalApi } from './supplier-portal.api';
import { PORTAL, SUBMISSION, CLEAN } from '../testing/suppliers.fixtures';
describe('Native stateless portal HTTP owner', () => {
  beforeEach(() =>
    TestBed.configureTestingModule({
      providers: [provideHttpClient(), provideHttpClientTesting()],
    }),
  );
  afterEach(() => TestBed.inject(HttpTestingController).verify());
  it('uses explicit per-call capability headers, never shared token state or URL credentials', () => {
    const api = TestBed.inject(SupplierPortalApi),
      http = TestBed.inject(HttpTestingController),
      file = new File(['native'], 'native.txt');
    api.request('first').subscribe();
    api.request('second').subscribe();
    api.upload('third', file).subscribe();
    api.withdraw('fourth', CLEAN.id).subscribe();
    api.download('fifth', CLEAN.id).subscribe();
    api.submit('sixth', SUBMISSION).subscribe();
    const requests = http.match(() => true);
    expect(requests.map((r) => r.request.headers.get('Authorization'))).toEqual([
      'Bearer first',
      'Bearer second',
      'Bearer third',
      'Bearer fourth',
      'Bearer fifth',
      'Bearer sixth',
    ]);
    expect(requests.map((r) => [r.request.method, r.request.url])).toEqual([
      ['GET', '/api/supplier-portal/request'],
      ['GET', '/api/supplier-portal/request'],
      ['POST', '/api/supplier-portal/evidence'],
      ['POST', '/api/supplier-portal/evidence/reference-file/withdraw'],
      ['GET', '/api/supplier-portal/evidence/reference-file/download'],
      ['POST', '/api/supplier-portal/request'],
    ]);
    expect(requests.every((r) => r.request.params.keys().length === 0)).toBe(true);
    expect([...requests[2].request.body.keys()]).toEqual(['file']);
    expect(requests[2].request.body.get('file')).toBe(file);
    expect(requests[3].request.body).toEqual({});
    expect(requests[4].request.responseType).toBe('blob');
    expect(requests[5].request.body).toBe(SUBMISSION);
    requests.forEach((r, i) => r.flush(i === 4 ? new Blob(['native']) : i < 2 ? PORTAL : {}));
  });
  it('does not retry or substitute a token on authorization failure', () => {
    const api = TestBed.inject(SupplierPortalApi),
      http = TestBed.inject(HttpTestingController);
    let error: unknown;
    api.request('expired-reference').subscribe({ error: (e) => (error = e) });
    http
      .expectOne('/api/supplier-portal/request')
      .flush({ detail: 'expired' }, { status: 401, statusText: 'Unauthorized' });
    expect(error).toMatchObject({ status: 401 });
  });
});
