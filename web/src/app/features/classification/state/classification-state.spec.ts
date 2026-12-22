import { provideHttpClient } from '@angular/common/http';
import { HttpTestingController, provideHttpClientTesting } from '@angular/common/http/testing';
import { TestBed } from '@angular/core/testing';
import { provideRouter } from '@angular/router';
import { ReviewState } from './review.state';
import { UploadState } from './upload.state';
import { ReviewPage } from '../pages/review';
import { FACTORS, META, line, run } from '../testing/classification.fixtures';

describe('classification native state ownership', () => {
  beforeEach(() => {
    localStorage.removeItem('openscope.reviewer');
    TestBed.configureTestingModule({
      providers: [ReviewState, UploadState, provideHttpClient(), provideHttpClientTesting()],
    });
  });
  afterEach(() => {
    vi.restoreAllMocks();
    TestBed.inject(HttpTestingController).verify();
    localStorage.removeItem('openscope.reviewer');
  });
  function review() {
    const state = TestBed.inject(ReviewState);
    const http = TestBed.inject(HttpTestingController);
    http.expectOne('/api/meta').flush(META);
    http.expectOne('/api/factors?spend_only=true&limit=2000').flush({ items: FACTORS, total: 2 });
    return { state, http };
  }
  it('orchestrates data without a Router/UI provider and leaves line-subscription lifetime to the route', () => {
    const { state, http } = review();
    state.loadRuns('9');
    http.expectOne('/api/classification-runs').flush([run(), run(9)]);
    http.expectOne('/api/classification-runs/9').flush(run(9));
    http.expectOne('/api/classification-runs/9/audit').flush([]);
    expect(state.run()?.id).toBe(9);
    expect(state.loaded()).toBe(true);
    http.expectNone((r) => r.url.endsWith('/lines'));
  });
  it('keeps the original run-list failure projection and loaded flag', () => {
    const { state, http } = review();
    state.loadRuns(undefined);
    http
      .expectOne('/api/classification-runs')
      .flush({ detail: 'List unavailable' }, { status: 400, statusText: 'Bad Request' });
    expect(state.loaded()).toBe(false);
    expect(state.error()).toBe('List unavailable');
    expect(state.run()).toBeNull();
  });
  it('updates the raw reviewer draft even when browser persistence fails', () => {
    const { state } = review();
    vi.spyOn(Storage.prototype, 'setItem').mockImplementation(() => {
      throw new Error('Unavailable');
    });
    state.setReviewer(' Alice ');
    expect(state.reviewer()).toBe(' Alice ');
    state.startOverride(line({ factor_id: null, scope3_category: null }));
    expect([state.editing(), state.ovCategory(), state.ovFactor(), state.ovNote()]).toEqual([
      'L/1 ?',
      '',
      '',
      '',
    ]);
  });
  it('keeps an existing error during export and reports success only after busy becomes false', () => {
    const { state, http } = review();
    state.error.set('Earlier error');
    const completed = vi.fn((id: number) => {
      expect(state.busy()).toBe(false);
      expect(id).toBe(21);
    });
    state.exportRun(run(), completed);
    expect(state.busy()).toBe(true);
    expect(state.error()).toBe('Earlier error');
    http
      .expectOne('/api/classification-runs/7/export')
      .flush({ inventory_id: 21, activities: 1, pending_lines: 0 });
    expect(completed).toHaveBeenCalledOnce();
    expect(state.error()).toBe('Earlier error');
  });
  it('keeps failed demo navigation separate from state and does not invent a busy state', () => {
    const { state, http } = review();
    const navigate = vi.fn();
    state.loadDemo(navigate);
    expect(state.busy()).toBe(false);
    http
      .expectOne('/api/demo')
      .flush({ detail: 'Demo unavailable' }, { status: 400, statusText: 'Bad Request' });
    expect(state.error()).toBe('Demo unavailable');
    expect(navigate).not.toHaveBeenCalled();
  });
  it('provides independent review signals for actual route instances', async () => {
    TestBed.configureTestingModule({ providers: [provideRouter([])] });
    const first = TestBed.createComponent(ReviewPage);
    const second = TestBed.createComponent(ReviewPage);
    const http = TestBed.inject(HttpTestingController);
    for (const req of http.match('/api/meta')) req.flush(META);
    for (const req of http.match('/api/factors?spend_only=true&limit=2000'))
      req.flush({ items: FACTORS, total: 2 });
    first.detectChanges();
    second.detectChanges();
    const lists = http.match('/api/classification-runs');
    expect(lists).toHaveLength(2);
    lists.forEach((req) => req.flush([]));
    await Promise.all([first.whenStable(), second.whenStable()]);
    const a = first.debugElement.injector.get(ReviewState);
    const b = second.debugElement.injector.get(ReviewState);
    expect(a).not.toBe(b);
    a.status.set('reviewed');
    a.error.set('First only');
    a.setReviewer('Route A');
    expect(b.status()).toBe('needs_review');
    expect(b.error()).toBe('');
    expect(b.reviewer()).toBe('');
  });
  it('uses one shared upload state for both native transports, clearing errors on retry before the callback', () => {
    const state = TestBed.inject(UploadState);
    const http = TestBed.inject(HttpTestingController);
    http.expectOne('/api/meta').flush(META);
    const file = new File([], 'reference.csv');
    state.uploadActivities({ file, form: { name: 'Reference', gwp_set: 'AR6' } }, vi.fn());
    expect(state.busy()).toBe(true);
    http
      .expectOne('/api/inventories')
      .flush({ detail: 'Inventory failure' }, { status: 400, statusText: 'Bad Request' });
    expect(state.busy()).toBe(false);
    expect(state.error()).toBe('Inventory failure');
    const done = vi.fn((id: number) => {
      expect(state.busy()).toBe(false);
      expect(id).toBe(31);
    });
    state.uploadLedger({ file, form: { name: 'Ledger', threshold: 0.85, use_llm: false } }, done);
    expect(state.busy()).toBe(true);
    expect(state.error()).toBe('');
    http.expectOne('/api/classification-runs').flush({ id: 31 });
    expect(done).toHaveBeenCalledOnce();
  });
});
