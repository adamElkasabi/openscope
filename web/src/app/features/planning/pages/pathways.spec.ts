import { provideHttpClient } from '@angular/common/http';
import { HttpTestingController, provideHttpClientTesting } from '@angular/common/http/testing';
import { TestBed } from '@angular/core/testing';
import type { Signal } from '@angular/core';
import { Router, provideRouter } from '@angular/router';
import { PathwaysPage } from './pathways';
import { PlanningState } from '../state/planning.state';
import type { Scenario, Lever, PathwayOut } from '../data-access/planning.models';
import { inventory, SCENARIO, RESULT } from '../testing/planning.fixtures';

interface Harness {
  scenario: Signal<Scenario | null>;
  result: Signal<PathwayOut | null>;
  inventoryId: Signal<number | null>;
  loaded: Signal<boolean>;
  busy: Signal<boolean>;
  error: Signal<string>;
  initiallyOpen: Signal<string | null>;
  demoAvailable: Signal<boolean>;
  set<K extends keyof Scenario>(key: K, value: Scenario[K]): void;
  setGrowth(scope: string, value: number): void;
  setLever(i: number, patch: Partial<Lever>): void;
  setSelector(i: number, patch: Partial<Lever['selector']>): void;
  addLever(): void;
  removeLever(i: number): void;
  runPathway(): void;
  loadDemoScenario(): void;
  downloadTargets(format: 'md' | 'csv' | 'json'): void;
}
describe('planning independent orchestration preflight contracts', () => {
  beforeEach(() => {
    localStorage.clear();
    TestBed.configureTestingModule({
      providers: [provideRouter([]), provideHttpClient(), provideHttpClientTesting()],
    });
    TestBed.overrideComponent(PathwaysPage, { set: { template: '' } });
  });
  afterEach(() => {
    TestBed.inject(HttpTestingController).verify();
    vi.restoreAllMocks();
    vi.unstubAllGlobals();
    localStorage.clear();
  });
  async function boot(
    id?: string,
    options: { empty?: boolean; restore?: string; year?: number | null } = {},
  ) {
    if (options.restore !== undefined)
      localStorage.setItem('openscope.scenario.7', options.restore);
    const fixture = TestBed.createComponent(PathwaysPage);
    const state = fixture.debugElement.injector.get(PlanningState) as unknown as Harness;
    if (id !== undefined) fixture.componentRef.setInput('id', id);
    const http = TestBed.inject(HttpTestingController);
    http.expectOne('/api/meta').flush({ demo_available: true });
    fixture.detectChanges();
    http.expectOne('/api/inventories').flush(options.empty ? [] : [inventory(7), inventory(9)]);
    const target = id ? Number(id) : options.empty ? undefined : 7;
    if (target)
      http.expectOne(`/api/inventories/${target}`).flush({
        ...inventory(target),
        reporting_year: options.year === undefined ? 2025 : options.year,
      });
    await fixture.whenStable();
    return { fixture, state, http };
  }
  for (const id of [undefined, '9', '99'])
    it(`uses original explicit numeric identifier or first inventory: ${String(id)}`, async () => {
      const { state } = await boot(id);
      expect(state.inventoryId()).toBe(id ? Number(id) : 7);
      expect(state.scenario()).toEqual({
        ...SCENARIO,
        name: 'My scenario',
        currency: 'USD',
        bau_growth: { '1': 0, '2': 0, '3': 0 },
      });
      expect(state.loaded()).toBe(true);
      expect(state.result()).toBeNull();
      expect(state.demoAvailable()).toBe(true);
    });
  for (const id of ['0', 'not-a-number'])
    it(`does not load a falsy numeric inventory: ${id}`, async () => {
      const { state } = await boot(id);
      expect(state.inventoryId()).toBeNull();
      expect(state.scenario()).toBeNull();
      state.runPathway();
      state.downloadTargets('md');
    });
  it('keeps empty inventories without inventing a scenario', async () => {
    const { state } = await boot(undefined, { empty: true });
    expect(state.loaded()).toBe(true);
    expect(state.scenario()).toBeNull();
  });
  it('restores the exact stored scenario without resetting the first-open marker', async () => {
    const { state } = await boot(undefined, { restore: JSON.stringify(SCENARIO) });
    expect(state.scenario()).toEqual(SCENARIO);
    expect(state.initiallyOpen()).toBeNull();
  });
  it('falls back from malformed storage and missing reporting year to the previous year', async () => {
    const { state } = await boot(undefined, { restore: '{broken', year: null });
    expect(state.scenario()?.base_year).toBe(new Date().getFullYear() - 1);
    expect(state.scenario()?.target_year).toBe(new Date().getFullYear() + 9);
  });
  it('keeps a parseable stored shape rather than adding schema validation', async () => {
    const { state } = await boot(undefined, { restore: '{"name":"raw"}' });
    expect(state.scenario()).toEqual({ name: 'raw' });
  });
  it('keeps in-memory changes when storage reads and writes are unavailable', async () => {
    vi.spyOn(Storage.prototype, 'getItem').mockImplementation(() => {
      throw new Error('blocked');
    });
    vi.spyOn(Storage.prototype, 'setItem').mockImplementation(() => {
      throw new Error('blocked');
    });
    const { state } = await boot();
    state.set('name', 'session');
    expect(state.scenario()?.name).toBe('session');
  });
  it('updates and persists exact field/growth/lever/selector values without mutating unrelated rows', async () => {
    const { state } = await boot();
    state.set('currency', ' EUR ');
    state.setGrowth('2', -0.02);
    state.addLever();
    state.addLever();
    state.setLever(0, { name: 'Changed', capex: -3 });
    state.setSelector(0, { scopes: [1, 3], text: null });
    const sc = state.scenario()!;
    expect(sc.currency).toBe(' EUR ');
    expect(sc.bau_growth).toEqual({ '1': 0, '2': -0.02, '3': 0 });
    expect(sc.levers?.[0]).toMatchObject({
      id: 'lever-1',
      name: 'Changed',
      capex: -3,
      selector: { text: null, scopes: [1, 3] },
      start_year: 2026,
      ramp_years: 2,
      reduction: 0.5,
      reduction_low: 0.3,
      reduction_high: 0.7,
      lifetime_years: 10,
      annual_opex_change: 0,
      assumptions: '',
    });
    expect(sc.levers?.[1].name).toBe('New lever');
    expect(state.initiallyOpen()).toBe('lever-2');
    state.removeLever(0);
    expect(state.scenario()?.levers?.map((l) => l.id)).toEqual(['lever-2']);
    expect(JSON.parse(localStorage.getItem('openscope.scenario.7')!)).toEqual(state.scenario());
  });
  for (const success of [true, false])
    it(`keeps simulation busy/result/error semantics: ${success}`, async () => {
      const { state, http } = await boot();
      state.runPathway();
      expect(state.busy()).toBe(true);
      expect(state.error()).toBe('');
      const req = http.expectOne('/api/inventories/7/pathway');
      expect(req.request.body).toEqual(state.scenario());
      if (success) {
        req.flush(RESULT);
        expect(state.result()).toEqual(RESULT);
      } else {
        req.flush(
          { detail: 'Simulation reference failure' },
          { status: 422, statusText: 'Invalid' },
        );
        expect(state.error()).toContain('Simulation reference failure');
      }
      expect(state.busy()).toBe(false);
    });
  it('retains an earlier result during a new request and after its failure', async () => {
    const { state, http } = await boot();
    state.runPathway();
    http.expectOne('/api/inventories/7/pathway').flush(RESULT);
    state.runPathway();
    expect(state.result()).toEqual(RESULT);
    http
      .expectOne('/api/inventories/7/pathway')
      .flush({ detail: 'failed' }, { status: 500, statusText: 'failed' });
    expect(state.result()).toEqual(RESULT);
  });
  it('loads demo, opens its first lever, saves it then immediately simulates the same scenario', async () => {
    const { state, http } = await boot();
    state.addLever();
    const sc = { ...SCENARIO, levers: state.scenario()!.levers };
    state.loadDemoScenario();
    http.expectOne('/api/pathway/demo-scenario').flush(sc);
    expect(state.initiallyOpen()).toBe('lever-1');
    expect(state.scenario()).toEqual(sc);
    expect(JSON.parse(localStorage.getItem('openscope.scenario.7')!)).toEqual(sc);
    const req = http.expectOne('/api/inventories/7/pathway');
    expect(req.request.body).toEqual(sc);
    req.flush(RESULT);
  });
  it('surfaces demo failure without starting simulation or resetting the draft', async () => {
    const { state, http } = await boot();
    const sc = state.scenario();
    state.loadDemoScenario();
    http
      .expectOne('/api/pathway/demo-scenario')
      .flush({ detail: 'No demo' }, { status: 404, statusText: 'Missing' });
    expect(state.scenario()).toBe(sc);
    expect(state.error()).toContain('No demo');
  });
  it('keeps route changes clearing only result and restoring the next inventory scenario', async () => {
    const { fixture, state, http } = await boot();
    state.runPathway();
    http.expectOne('/api/inventories/7/pathway').flush(RESULT);
    localStorage.setItem('openscope.scenario.9', JSON.stringify({ ...SCENARIO, name: 'Nine' }));
    fixture.componentRef.setInput('id', '9');
    fixture.detectChanges();
    http.expectOne('/api/inventories').flush([inventory(7), inventory(9)]);
    http.expectOne('/api/inventories/9').flush(inventory(9));
    await fixture.whenStable();
    expect(state.result()).toBeNull();
    expect(state.scenario()?.name).toBe('Nine');
    expect(state.inventoryId()).toBe(9);
  });
  for (const format of ['md', 'csv', 'json'] as const)
    it(`downloads the original ${format} filename and revokes its object URL asynchronously`, async () => {
      const { state, http } = await boot();
      const create = vi.fn(() => 'blob:reference');
      const revoke = vi.fn();
      vi.stubGlobal(
        'URL',
        Object.assign(class extends URL {}, { createObjectURL: create, revokeObjectURL: revoke }),
      );
      const click = vi.spyOn(HTMLAnchorElement.prototype, 'click').mockImplementation(() => {});
      const make = vi.spyOn(document, 'createElement');
      state.downloadTargets(format);
      const req = http.expectOne(`/api/inventories/7/pathway/e1-4?format=${format}`);
      expect(req.request.body).toEqual(state.scenario());
      const blob = new Blob(['reference']);
      req.flush(blob);
      expect(create).toHaveBeenCalledWith(blob);
      const anchor = make.mock.results.find(
        (r) => r.type === 'return' && (r.value as HTMLElement).tagName === 'A',
      )?.value as HTMLAnchorElement;
      expect(anchor.download).toBe(`openscope-esrs-e1-4-2025-2035.${format}`);
      expect(anchor.href).toBe('blob:reference');
      expect(click).toHaveBeenCalledOnce();
      expect(revoke).not.toHaveBeenCalled();
      await new Promise((resolve) => setTimeout(resolve, 1));
      expect(revoke).toHaveBeenCalledWith('blob:reference');
    });
  it('surfaces target download failure without setting simulation busy', async () => {
    const { state, http } = await boot();
    state.downloadTargets('md');
    expect(state.busy()).toBe(false);
    http
      .expectOne('/api/inventories/7/pathway/e1-4?format=md')
      .flush(new Blob(['Target failure']), { status: 422, statusText: 'Invalid' });
    expect(state.error()).toContain('422 Invalid');
  });
  it('keeps inventory selection navigation identifiers as strings', async () => {
    const { fixture } = await boot();
    const navigate = vi.spyOn(TestBed.inject(Router), 'navigate').mockResolvedValue(true);
    const ev = { target: { value: '9' } } as unknown as Event;
    (fixture.componentInstance as unknown as { selectInventory(ev: Event): void }).selectInventory(
      ev,
    );
    expect(navigate).toHaveBeenCalledWith(['/pathways', '9']);
  });
});
