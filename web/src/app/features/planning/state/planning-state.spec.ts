import { provideHttpClient } from '@angular/common/http';
import { HttpTestingController, provideHttpClientTesting } from '@angular/common/http/testing';
import { TestBed } from '@angular/core/testing';
import { provideRouter } from '@angular/router';
import { PathwaysPage } from '../pages/pathways';
import { PlanningState } from './planning.state';
import { blankScenario, newLever } from './scenario.defaults';
import { inventory, SCENARIO } from '../testing/planning.fixtures';
describe('native planning state ownership', () => {
  it('constructs separately scoped state for actual route instances', () => {
    TestBed.configureTestingModule({
      providers: [provideRouter([]), provideHttpClient(), provideHttpClientTesting()],
    });
    TestBed.overrideComponent(PathwaysPage, { set: { template: '' } });
    const a = TestBed.createComponent(PathwaysPage),
      b = TestBed.createComponent(PathwaysPage);
    const sa = a.debugElement.injector.get(PlanningState),
      sb = b.debugElement.injector.get(PlanningState);
    expect(sa).not.toBe(sb);
    sa.scenario.set(SCENARIO);
    expect(sb.scenario()).toBeNull();
    const http = TestBed.inject(HttpTestingController);
    for (const r of http.match('/api/meta')) r.flush({ demo_available: false });
    a.destroy();
    b.destroy();
    http.verify();
  });
  it('orchestrates API/storage/download without requiring Router, auth, theme or chart providers', () => {
    TestBed.configureTestingModule({
      providers: [PlanningState, provideHttpClient(), provideHttpClientTesting()],
    });
    const state = TestBed.inject(PlanningState);
    const http = TestBed.inject(HttpTestingController);
    http.expectOne('/api/meta').flush({ demo_available: false });
    state.inventory.set(inventory());
    state.scenario.set(SCENARIO);
    state.set('name', 'Native');
    expect(state.scenario()?.name).toBe('Native');
    expect(localStorage.getItem('openscope.scenario.7')).toContain('Native');
    localStorage.clear();
    http.verify();
  });
  it('preserves exact deterministic scenario and new-lever defaults', () => {
    expect(blankScenario(2025)).toEqual({
      ...SCENARIO,
      name: 'My scenario',
      currency: 'USD',
      bau_growth: { '1': 0, '2': 0, '3': 0 },
    });
    expect(newLever(2025, 3)).toEqual({
      id: 'lever-3',
      name: 'New lever',
      selector: { text: '' },
      reduction: 0.5,
      reduction_low: 0.3,
      reduction_high: 0.7,
      start_year: 2026,
      ramp_years: 2,
      capex: 0,
      annual_opex_change: 0,
      lifetime_years: 10,
      assumptions: '',
    });
  });
});
