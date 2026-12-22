import { provideHttpClient } from '@angular/common/http';
import { HttpTestingController, provideHttpClientTesting } from '@angular/common/http/testing';
import { TestBed } from '@angular/core/testing';
import { OverviewState } from './overview.state';
import { LinesState } from './lines.state';
import { inventory } from '../testing/inventory.fixtures';

/** Actual route-scoped state, exercised through real transport with a testing backend. */
describe('inventory feature state', () => {
  let http: HttpTestingController;
  beforeEach(() => {
    TestBed.configureTestingModule({
      providers: [OverviewState, LinesState, provideHttpClient(), provideHttpClientTesting()],
    });
    http = TestBed.inject(HttpTestingController);
  });
  afterEach(() => http.verify());

  it('selects the first inventory on the default route without changing null quality or location/market totals', () => {
    const state = TestBed.inject(OverviewState);
    expect([state.loaded(), state.busy(), state.error(), state.inv()]).toEqual([
      false,
      false,
      '',
      null,
    ]);
    state.load(undefined);
    http.expectOne('/api/inventories').flush([inventory()]);
    expect(state.loaded()).toBe(true);
    expect(state.inventories()).toEqual([inventory()]);
    http.expectOne('/api/inventories/7').flush(inventory());
    expect(state.inv()?.analytics.totals).toEqual(inventory().analytics.totals);
    expect(state.inv()?.analytics.totals.data_quality_score).toBeNull();
  });

  it('honors the explicit route inventory even if it is not the first listed item', () => {
    const state = TestBed.inject(OverviewState);
    state.load('9');
    http.expectOne('/api/inventories').flush([inventory(7), inventory(9)]);
    http.expectOne('/api/inventories/9').flush(inventory(9));
    expect(state.inv()?.id).toBe(9);
  });

  it('shows loaded empty state without inventing a detail request', () => {
    const state = TestBed.inject(OverviewState);
    state.load(undefined);
    http.expectOne('/api/inventories').flush([]);
    expect(state.loaded()).toBe(true);
    expect(state.inv()).toBeNull();
    http.expectNone((r) => r.url.startsWith('/api/inventories/'));
  });

  for (const failDetail of [false, true]) {
    it(`preserves load failure projection at ${failDetail ? 'detail' : 'list'} boundary`, () => {
      const state = TestBed.inject(OverviewState);
      state.load('7');
      if (failDetail) http.expectOne('/api/inventories').flush([inventory()]);
      http
        .expectOne(failDetail ? '/api/inventories/7' : '/api/inventories')
        .flush({ detail: 'Synthetic boundary error' }, { status: 403, statusText: 'Forbidden' });
      expect(state.error()).toBe('Synthetic boundary error');
      expect(state.loaded()).toBe(failDetail);
    });
  }

  it('keeps demo busy and navigation intent separate from HTTP/state', () => {
    const state = TestBed.inject(OverviewState);
    const navigate = vi.fn();
    state.loadDemo(navigate);
    expect(state.busy()).toBe(true);
    const request = http.expectOne('/api/demo');
    expect(request.request.method).toBe('POST');
    expect(request.request.body).toEqual({});
    request.flush({ inventory_id: 19, run_id: 2 });
    expect(state.busy()).toBe(false);
    expect(navigate).toHaveBeenCalledExactlyOnceWith(19);
  });

  it('handles failed demo without navigation or a stuck busy state', () => {
    const state = TestBed.inject(OverviewState);
    const navigate = vi.fn();
    state.loadDemo(navigate);
    http
      .expectOne('/api/demo')
      .flush({ detail: 'Disabled' }, { status: 403, statusText: 'Forbidden' });
    expect(state.busy()).toBe(false);
    expect(state.error()).toBe('Disabled');
    expect(navigate).not.toHaveBeenCalled();
  });

  it('keeps route stores isolated between actual injectors', () => {
    const first = TestBed.inject(OverviewState);
    first.error.set('first route only');
    TestBed.resetTestingModule();
    TestBed.configureTestingModule({
      providers: [OverviewState, provideHttpClient(), provideHttpClientTesting()],
    });
    expect(TestBed.inject(OverviewState).error()).toBe('');
    http = TestBed.inject(HttpTestingController);
  });

  it('projects line response/error without modifying trace, empty values or error detail', () => {
    const state = TestBed.inject(LinesState);
    state.load(7);
    http.expectOne('/api/inventories/7/lines').flush([]);
    expect(state.lines()).toEqual([]);
    state.load(8);
    http
      .expectOne('/api/inventories/8/lines')
      .flush({ detail: 'Missing lines' }, { status: 404, statusText: 'Not Found' });
    expect(state.error()).toBe('Missing lines');
  });
});
