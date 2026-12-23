import { provideHttpClient } from '@angular/common/http';
import { HttpTestingController, provideHttpClientTesting } from '@angular/common/http/testing';
import { TestBed } from '@angular/core/testing';
import { provideRouter } from '@angular/router';
import { DisclosureState } from './disclosure.state';
import { DisclosurePage } from '../pages/disclosure';
import { REPORT } from '../testing/disclosure.fixtures';
describe('native disclosure state ownership', () => {
  it('creates isolated state in actual route instances', () => {
    TestBed.configureTestingModule({
      providers: [provideRouter([]), provideHttpClient(), provideHttpClientTesting()],
    });
    TestBed.overrideComponent(DisclosurePage, { set: { template: '' } });
    const a = TestBed.createComponent(DisclosurePage),
      b = TestBed.createComponent(DisclosurePage);
    const sa = a.debugElement.injector.get(DisclosureState),
      sb = b.debugElement.injector.get(DisclosureState);
    expect(sa).not.toBe(sb);
    sa.framework.set('issb');
    sa.netRevenue.set(0);
    expect(sb.framework()).toBe('esrs');
    expect(sb.netRevenue()).toBeNull();
    a.destroy();
    b.destroy();
    TestBed.inject(HttpTestingController).verify();
  });
  it('loads reports and builds reactive exports without Router/auth/runtime/browser storage providers', () => {
    TestBed.configureTestingModule({
      providers: [DisclosureState, provideHttpClient(), provideHttpClientTesting()],
    });
    const state = TestBed.inject(DisclosureState),
      http = TestBed.inject(HttpTestingController);
    expect(state.exportUrls()).toEqual({ csv: '#', md: '#', json: '#' });
    state.inventoryId.set(7);
    state.priorId.set(9);
    state.framework.set('issb');
    expect(state.exportUrls().csv).toBe(
      '/api/inventories/7/disclosure/export?framework=issb&prior_id=9&format=csv',
    );
    const sub = state.loadDisclosure(7, state.query());
    http.expectOne('/api/inventories/7/disclosure?framework=issb&prior_id=9').flush(REPORT);
    expect(state.d()).toEqual(REPORT);
    expect(state.error()).toBe('');
    expect(sub.closed).toBe(true);
    http.verify();
  });
  it('selection lifecycle resets only comparisons, not other query drafts or the report', () => {
    TestBed.configureTestingModule({
      providers: [DisclosureState, provideHttpClient(), provideHttpClientTesting()],
    });
    const state = TestBed.inject(DisclosureState);
    state.d.set(REPORT);
    state.priorId.set(9);
    state.baseId.set(11);
    state.netRevenue.set(0);
    state.currency.set(' USD ');
    state.etsShare.set(30);
    state.setGrid('grid_fossil', 0);
    state.beginSelection();
    expect(state.selectingInventory()).toBe(true);
    expect(state.priorId()).toBeNull();
    expect(state.baseId()).toBeNull();
    expect(state.netRevenue()).toBe(0);
    expect(state.currency()).toBe(' USD ');
    expect(state.etsShare()).toBe(30);
    expect(state.grid().grid_fossil).toBe(0);
    expect(state.d()).toBe(REPORT);
    state.endSelection();
    expect(state.selectingInventory()).toBe(false);
    TestBed.inject(HttpTestingController).verify();
  });
});
