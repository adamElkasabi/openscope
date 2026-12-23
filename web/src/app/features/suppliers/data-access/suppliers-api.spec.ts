import { provideHttpClient } from '@angular/common/http';
import { HttpTestingController, provideHttpClientTesting } from '@angular/common/http/testing';
import { TestBed } from '@angular/core/testing';
import { SuppliersApi } from './suppliers.api';
import { REQUEST, CLEAN, EVENTS, PREVIEW } from '../testing/suppliers.fixtures';
describe('Native workspace supplier HTTP owner', () => {
  beforeEach(() =>
    TestBed.configureTestingModule({
      providers: [provideHttpClient(), provideHttpClientTesting()],
    }),
  );
  afterEach(() => TestBed.inject(HttpTestingController).verify());
  it('owns every supplier endpoint without a state/route/view dependency', () => {
    const api = TestBed.inject(SuppliersApi),
      http = TestBed.inject(HttpTestingController);
    api.requests().subscribe((v) => expect(v).toEqual([REQUEST]));
    api
      .invite({
        supplier: 'Raw',
        email: ' raw ',
        reporting_year: 2025,
        expires_in_days: 30,
        delivery: 'manual',
      })
      .subscribe();
    api
      .review(17, {
        decision: 'accepted',
        note: ' raw note ',
        submission_id: 23,
        expected_version: 4,
      })
      .subscribe();
    api.revoke(17).subscribe();
    api.redeliver(17).subscribe();
    api.evidence(17).subscribe();
    api.history(17).subscribe();
    api.download(17, CLEAN.id).subscribe();
    api.preview(17, { opaque: 1 }).subscribe();
    api.apply(17, { preview_token: 'raw', opaque: 1 }).subscribe();
    api.reverse(17, { reason: 'raw' }).subscribe();
    const requests = http.match(() => true);
    expect(requests.map((r) => [r.request.method, r.request.url])).toEqual([
      ['GET', '/api/supplier-requests'],
      ['POST', '/api/supplier-requests'],
      ['POST', '/api/supplier-requests/17/review'],
      ['POST', '/api/supplier-requests/17/revoke'],
      ['POST', '/api/supplier-requests/17/delivery'],
      ['GET', '/api/supplier-requests/17/evidence'],
      ['GET', '/api/supplier-requests/17/history'],
      ['GET', '/api/supplier-requests/17/evidence/reference-file/download'],
      ['POST', '/api/supplier-requests/17/incorporation/preview'],
      ['POST', '/api/supplier-requests/17/incorporation'],
      ['POST', '/api/supplier-requests/17/incorporation/reverse'],
    ]);
    expect(requests.every((r) => !r.request.headers.has('Authorization'))).toBe(true);
    expect(requests[2].request.body).toEqual({
      decision: 'accepted',
      note: ' raw note ',
      submission_id: 23,
      expected_version: 4,
    });
    expect(requests[3].request.body).toEqual({});
    expect(requests[4].request.body).toEqual({ delivery: 'email', expires_in_days: 30 });
    expect(requests[7].request.responseType).toBe('blob');
    const responses = [
      [REQUEST],
      { portal_path: '/synthetic' },
      {},
      {},
      { portal_path: '/synthetic' },
      [CLEAN],
      EVENTS,
      new Blob(['raw']),
      PREVIEW,
      { inventory_id: 41, incorporation_event_id: 31 },
      { inventory_id: 42 },
    ];
    requests.forEach((r, i) => r.flush(responses[i]));
  });
  it('propagates failures without hidden retry', () => {
    const api = TestBed.inject(SuppliersApi),
      http = TestBed.inject(HttpTestingController);
    let error: unknown;
    api
      .review(17, { decision: 'accepted', note: 'n', submission_id: 23, expected_version: 4 })
      .subscribe({ error: (e) => (error = e) });
    http
      .expectOne('/api/supplier-requests/17/review')
      .flush({ detail: 'stale' }, { status: 409, statusText: 'Conflict' });
    expect(error).toMatchObject({ status: 409, error: { detail: 'stale' } });
  });
});
