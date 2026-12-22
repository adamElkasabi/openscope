import { provideHttpClient } from '@angular/common/http';
import { HttpTestingController, provideHttpClientTesting } from '@angular/common/http/testing';
import { TestBed } from '@angular/core/testing';
import { FactorsState } from './factors.state';
import { FactorsPage } from '../pages/factors';
import { REFERENCE_PAGE } from '../testing/factor.fixtures';

describe('factor state ownership', () => {
  beforeEach(() =>
    TestBed.configureTestingModule({
      providers: [FactorsState, provideHttpClient(), provideHttpClientTesting()],
    }),
  );
  afterEach(() => TestBed.inject(HttpTestingController).verify());
  it('does not fetch merely by constructing state', () => {
    const state = TestBed.inject(FactorsState);
    expect([
      state.q(),
      state.scope(),
      state.items(),
      state.total(),
      state.offset(),
      state.error(),
    ]).toEqual(['', '', [], 0, 0, '']);
    TestBed.inject(HttpTestingController).expectNone(() => true);
  });
  it('uses current draft filters with the exact requested page, including explicit zero scope', () => {
    const state = TestBed.inject(FactorsState);
    state.q.set(' original text ');
    state.scope.set('0');
    state.search(100);
    const req = TestBed.inject(HttpTestingController).expectOne((r) => r.url === '/api/factors');
    expect(req.request.params.get('search')).toBe(' original text ');
    expect(req.request.params.get('scope')).toBe('0');
    expect(req.request.params.get('limit')).toBe('50');
    expect(req.request.params.get('offset')).toBe('100');
    req.flush(REFERENCE_PAGE);
    expect(state.offset()).toBe(100);
    expect(state.items()).toEqual(REFERENCE_PAGE.items);
  });
  it('retains error while retry is pending and clears it only on success', () => {
    const state = TestBed.inject(FactorsState);
    const http = TestBed.inject(HttpTestingController);
    state.search(0);
    http
      .expectOne('/api/factors?limit=50&offset=0')
      .flush({ detail: 'Try again' }, { status: 400, statusText: 'Bad Request' });
    state.search(0);
    expect(state.error()).toBe('Try again');
    http.expectOne('/api/factors?limit=50&offset=0').flush(REFERENCE_PAGE);
    expect(state.error()).toBe('');
  });
  it('provides independent filter/result state for actual route instances', async () => {
    const first = TestBed.createComponent(FactorsPage);
    const second = TestBed.createComponent(FactorsPage);
    const a = first.debugElement.injector.get(FactorsState);
    const b = second.debugElement.injector.get(FactorsState);
    expect(a).not.toBe(b);
    a.q.set('route A');
    a.error.set('route A only');
    expect(b.q()).toBe('');
    expect(b.error()).toBe('');
    const requests = TestBed.inject(HttpTestingController).match('/api/factors?limit=50&offset=0');
    expect(requests).toHaveLength(2);
    requests[0].flush(REFERENCE_PAGE);
    requests[1].flush({ items: [], total: 0 });
    await Promise.all([first.whenStable(), second.whenStable()]);
    expect(a.items()).toHaveLength(2);
    expect(b.items()).toEqual([]);
  });
});
