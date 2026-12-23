import { provideHttpClient } from '@angular/common/http';
import { HttpTestingController, provideHttpClientTesting } from '@angular/common/http/testing';
import type { TestRequest } from '@angular/common/http/testing';
import { TestBed } from '@angular/core/testing';
import type { WritableSignal, Signal } from '@angular/core';
import { provideRouter, Router } from '@angular/router';
import { DisclosurePage } from './disclosure';
import { DisclosureState } from '../state/disclosure.state';
import type { DisclosureOut, DisclosureQuery } from '../data-access/disclosure.models';
import { INVENTORIES, REPORT } from '../testing/disclosure.fixtures';
interface Harness {
  inventoryId: WritableSignal<number | null>;
  loaded: Signal<boolean>;
  selectingInventory: Signal<boolean>;
  error: Signal<string>;
  d: Signal<DisclosureOut | null>;
  framework: WritableSignal<'esrs' | 'issb'>;
  priorId: WritableSignal<number | null>;
  baseId: WritableSignal<number | null>;
  netRevenue: WritableSignal<number | null>;
  currency: WritableSignal<string>;
  etsShare: WritableSignal<number | null>;
  grid: Signal<Record<'grid_fossil' | 'grid_nuclear' | 'grid_renewable', number | null>>;
  query: Signal<DisclosureQuery>;
  setGrid(key: 'grid_fossil' | 'grid_nuclear' | 'grid_renewable', value: number | null): void;
  exportUrl(format: 'csv' | 'md' | 'json'): string;
}
describe('disclosure independent original route/state preflight contracts', () => {
  beforeEach(() => {
    TestBed.configureTestingModule({
      providers: [provideRouter([]), provideHttpClient(), provideHttpClientTesting()],
    });
    TestBed.overrideComponent(DisclosurePage, { set: { template: '' } });
  });
  afterEach(() => {
    TestBed.inject(HttpTestingController).verify();
    vi.restoreAllMocks();
  });
  async function boot(
    id?: string,
    options: { empty?: boolean; pending?: boolean; listError?: boolean } = {},
  ) {
    const fixture = TestBed.createComponent(DisclosurePage),
      http = TestBed.inject(HttpTestingController),
      state = fixture.debugElement.injector.get(DisclosureState) as unknown as Harness;
    if (id !== undefined) fixture.componentRef.setInput('id', id);
    fixture.detectChanges();
    const list = http.expectOne('/api/inventories');
    if (options.listError)
      list.flush({ detail: 'Reference list failure' }, { status: 500, statusText: 'Failed' });
    else list.flush(options.empty ? [] : INVENTORIES);
    await fixture.whenStable();
    let request: TestRequest | undefined;
    if (state.inventoryId() !== null) {
      request = http.expectOne(
        (r) => r.url === `/api/inventories/${String(state.inventoryId())}/disclosure`,
      );
      if (!options.pending) request.flush(REPORT);
      await fixture.whenStable();
    }
    return { fixture, http, state, request };
  }
  const reportRequest = (http: HttpTestingController, id = 7) =>
    http.expectOne((r) => r.url === `/api/inventories/${id}/disclosure`);
  for (const id of [undefined, '9', '99', '0', 'not-a-number'])
    it(`keeps original numeric ID selection including zero/NaN and explicit absent ID: ${String(id)}`, async () => {
      const { state } = await boot(id);
      expect(state.inventoryId()).toBe(id ? Number(id) : 7);
      expect(state.loaded()).toBe(true);
      expect(state.d()).toEqual(REPORT);
      expect(state.query()).toEqual({
        framework: 'esrs',
        prior_id: null,
        base_id: null,
        net_revenue: null,
        revenue_currency: null,
        ets_share: null,
      });
    });
  it('keeps empty-list state and null-ID export without a report request', async () => {
    const { state } = await boot(undefined, { empty: true });
    expect(state.inventoryId()).toBeNull();
    expect(state.loaded()).toBe(true);
    expect(state.d()).toBeNull();
    expect(state.exportUrl('csv')).toBe('#');
  });
  it('surfaces inventory-list failure without marking loaded', async () => {
    const { state } = await boot(undefined, { listError: true });
    expect(state.loaded()).toBe(false);
    expect(state.error()).toContain('Reference list failure');
    expect(state.d()).toBeNull();
  });
  it('sends comparisons, zero values and currency truthiness exactly as before', async () => {
    const { fixture, state, http } = await boot();
    state.priorId.set(9);
    state.baseId.set(11);
    state.netRevenue.set(0);
    state.currency.set(' USD ');
    state.etsShare.set(0);
    await fixture.whenStable();
    let req = reportRequest(http);
    expect(req.request.params.get('net_revenue')).toBe('0');
    expect(req.request.params.has('revenue_currency')).toBe(false);
    expect(req.request.params.get('prior_id')).toBe('9');
    expect(req.request.params.get('base_id')).toBe('11');
    expect(req.request.params.get('ets_share')).toBe('0');
    req.flush(REPORT);
    state.netRevenue.set(12.5);
    await fixture.whenStable();
    req = reportRequest(http);
    expect(req.request.params.get('revenue_currency')).toBe(' USD ');
    req.flush(REPORT);
  });
  it('omits partial grid mixes, includes all-zero mixes, and preserves partial edits', async () => {
    const { fixture, state, http } = await boot();
    state.setGrid('grid_fossil', 0);
    await fixture.whenStable();
    let req = reportRequest(http);
    expect(req.request.params.has('grid_fossil')).toBe(false);
    req.flush(REPORT);
    state.setGrid('grid_nuclear', 0);
    state.setGrid('grid_renewable', 0);
    await fixture.whenStable();
    req = reportRequest(http);
    for (const key of ['grid_fossil', 'grid_nuclear', 'grid_renewable'])
      expect(req.request.params.get(key)).toBe('0');
    req.flush(REPORT);
    state.setGrid('grid_nuclear', null);
    await fixture.whenStable();
    req = reportRequest(http);
    expect(req.request.params.has('grid_fossil')).toBe(false);
    req.flush(REPORT);
    expect(state.grid()).toEqual({ grid_fossil: 0, grid_nuclear: null, grid_renewable: 0 });
  });
  it('ISSB omits ESRS inputs but retains drafts and comparison selections when switched back', async () => {
    const { fixture, state, http } = await boot();
    state.netRevenue.set(10);
    state.etsShare.set(40);
    state.priorId.set(9);
    state.baseId.set(11);
    for (const key of ['grid_fossil', 'grid_nuclear', 'grid_renewable'] as const)
      state.setGrid(key, 0);
    state.framework.set('issb');
    await fixture.whenStable();
    let req = reportRequest(http);
    expect(req.request.params.keys()).toEqual(['framework', 'prior_id', 'base_id']);
    expect(req.request.params.get('framework')).toBe('issb');
    req.flush({ ...REPORT, framework: 'issb' });
    state.framework.set('esrs');
    await fixture.whenStable();
    req = reportRequest(http);
    expect(req.request.params.get('net_revenue')).toBe('10');
    expect(req.request.params.get('revenue_currency')).toBe('EUR');
    expect(req.request.params.get('ets_share')).toBe('40');
    expect(req.request.params.get('grid_fossil')).toBe('0');
    req.flush(REPORT);
  });
  it('cancels the previous report on query changes and keeps an earlier result visible', async () => {
    const { fixture, state, http } = await boot();
    state.priorId.set(9);
    await fixture.whenStable();
    const first = reportRequest(http);
    expect(state.d()).toEqual(REPORT);
    state.baseId.set(11);
    await fixture.whenStable();
    expect(first.cancelled).toBe(true);
    const second = reportRequest(http);
    second.flush({ ...REPORT, title: 'Latest result' });
    expect(state.d()?.title).toBe('Latest result');
  });
  it('cancels the previous report on route inventory change while preserving comparison drafts', async () => {
    const { fixture, state, http, request } = await boot(undefined, { pending: true });
    state.priorId.set(11);
    fixture.componentRef.setInput('id', '9');
    fixture.detectChanges();
    http.expectOne('/api/inventories').flush(INVENTORIES);
    await fixture.whenStable();
    expect(request?.cancelled).toBe(true);
    const pending = http.match((r) => r.url.endsWith('/disclosure'));
    for (const req of pending)
      if (!req.cancelled) {
        expect(req.request.url).toBe('/api/inventories/9/disclosure');
        expect(req.request.params.get('prior_id')).toBe('11');
        req.flush(REPORT);
      }
    expect(state.inventoryId()).toBe(9);
  });
  it('unsubscribes the pending report on actual route destruction', async () => {
    const { fixture, request } = await boot(undefined, { pending: true });
    fixture.destroy();
    expect(request?.cancelled).toBe(true);
  });
  it('retains an earlier report after failure and clears error only on a successful response', async () => {
    const { fixture, state, http } = await boot();
    state.priorId.set(9);
    await fixture.whenStable();
    reportRequest(http).flush(
      { detail: 'Reference report failure' },
      { status: 422, statusText: 'Invalid' },
    );
    expect(state.d()).toEqual(REPORT);
    expect(state.error()).toContain('Reference report failure');
    state.baseId.set(11);
    await fixture.whenStable();
    expect(state.error()).toContain('Reference report failure');
    reportRequest(http).flush(REPORT);
    expect(state.error()).toBe('');
  });
  for (const format of ['csv', 'md', 'json'] as const)
    it(`exports the current query rather than a stale successful report query: ${format}`, async () => {
      const { state } = await boot();
      state.framework.set('issb');
      state.priorId.set(9);
      state.baseId.set(11);
      const url = new URL(state.exportUrl(format), 'https://example.test');
      expect([...url.searchParams.entries()]).toEqual([
        ['framework', 'issb'],
        ['prior_id', '9'],
        ['base_id', '11'],
        ['format', format],
      ]);
    });
  for (const rejected of [false, true])
    it(`locks selection, resets comparison IDs before navigation, and unlocks in finally: ${rejected}`, async () => {
      const { fixture, state } = await boot();
      state.priorId.set(9);
      state.baseId.set(11);
      let resolve!: (value: boolean) => void;
      let reject!: (error: Error) => void;
      const promise = new Promise<boolean>((yes, no) => {
        resolve = yes;
        reject = no;
      });
      const navigate = vi.spyOn(TestBed.inject(Router), 'navigate').mockReturnValue(promise);
      const done = vi.spyOn(promise, 'finally');
      (
        fixture.componentInstance as unknown as { selectInventory(ev: Event): void }
      ).selectInventory({ target: { value: '9' } } as unknown as Event);
      expect(state.selectingInventory()).toBe(true);
      expect(state.priorId()).toBeNull();
      expect(state.baseId()).toBeNull();
      expect(navigate).toHaveBeenCalledWith(['/disclosure', '9']);
      const completion = done.mock.results[0].value as Promise<boolean>;
      const observed = completion.catch(() => false);
      if (rejected) reject(new Error('Navigation rejected'));
      else resolve(false);
      await observed;
      expect(state.selectingInventory()).toBe(false);
    });
});
