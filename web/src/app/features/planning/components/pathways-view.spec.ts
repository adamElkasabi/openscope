import { Directive, input } from '@angular/core';
import { TestBed } from '@angular/core/testing';
import { By } from '@angular/platform-browser';
import { provideRouter } from '@angular/router';
import { NgxEchartsDirective } from 'ngx-echarts';
import type { EChartsCoreOption } from 'echarts/core';
import { PathwaysView } from './pathways-view';
import type { ChartTokens } from '../../../shared/charts/tokens';
import { inventory, SCENARIO, RESULT, TARGETS } from '../testing/planning.fixtures';
import { newLever } from '../state/scenario.defaults';
@Directive({ selector: '[echarts]' })
class ChartProbe {
  readonly options = input<EChartsCoreOption>();
}
const TOKENS: ChartTokens = {
  surface: '#fff',
  textPrimary: '#111',
  textSecondary: '#666',
  grid: '#ddd',
  axis: '#ccc',
  border: '#bbb',
  scope: ['#123', '#234', '#345'],
  seq: '#456',
};
describe('native planning service-free presentation', () => {
  async function boot() {
    TestBed.configureTestingModule({ providers: [provideRouter([])] });
    TestBed.overrideComponent(PathwaysView, {
      remove: { imports: [NgxEchartsDirective] },
      add: { imports: [ChartProbe] },
    });
    const f = TestBed.createComponent(PathwaysView);
    for (const [key, value] of Object.entries({
      inventories: [inventory()],
      inventoryId: 7,
      scenario: SCENARIO,
      result: null,
      loaded: true,
      busy: false,
      error: '',
      demoAvailable: true,
      initiallyOpen: null,
      tokens: TOKENS,
    }))
      f.componentRef.setInput(key, value);
    await f.whenStable();
    return f;
  }
  function change(el: HTMLElement, label: string, value: string) {
    const input = [...el.querySelectorAll('label')]
      .find((l) => l.textContent?.trim().startsWith(label))!
      .querySelector('input')!;
    input.value = value;
    input.dispatchEvent(new Event('change'));
  }
  it('renders original empty/loading/error precedence without HTTP, state or theme injection', async () => {
    const f = await boot();
    f.componentRef.setInput('inventories', []);
    f.componentRef.setInput('scenario', null);
    f.componentRef.setInput('error', 'Hidden before scenario');
    await f.whenStable();
    expect((f.nativeElement as HTMLElement).textContent).toContain('No inventory to plan from');
    expect((f.nativeElement as HTMLElement).textContent).not.toContain('Hidden before scenario');
    f.componentRef.setInput('loaded', false);
    await f.whenStable();
    expect((f.nativeElement as HTMLElement).textContent?.trim()).toBe('Loading…');
  });
  it('emits exact raw strings, uppercase currency and unary-plus percentage/year semantics', async () => {
    const f = await boot();
    const emit = vi.spyOn(f.componentInstance.scenarioEdited, 'emit');
    const el = f.nativeElement as HTMLElement;
    change(el, 'Name', ' Draft ');
    change(el, 'Currency', ' eur ');
    change(el, 'Base year', '');
    change(el, 'Target cut, Scope 1+2', '4.25');
    expect(emit.mock.calls.map((a) => a[0])).toEqual([
      { key: 'name', value: ' Draft ' },
      { key: 'currency', value: ' EUR ' },
      { key: 'base_year', value: 0 },
      { key: 'target_rate_scope12', value: 0.0425 },
    ]);
    expect(f.componentInstance.scenario()).toBe(SCENARIO);
  });
  it('retains selector list filtering, blank-null text and per-lever typed intents', async () => {
    const f = await boot();
    f.componentRef.setInput('scenario', { ...SCENARIO, levers: [newLever(2025, 1)] });
    await f.whenStable();
    const emit = vi.spyOn(f.componentInstance.selectorEdited, 'emit');
    const el = f.nativeElement as HTMLElement;
    change(el, 'Scopes', '1,0,-2,3.5,2,2,nope');
    change(el, 'Scope 3 categories', '');
    change(el, 'Applies to lines', '');
    expect(emit.mock.calls.map((a) => a[0])).toEqual([
      { index: 0, patch: { scopes: [1, 2, 2] } },
      { index: 0, patch: { scope3_categories: null } },
      { index: 0, patch: { text: null } },
    ]);
  });
  it('renders independent result tables, scope groups, warning and chart options from inputs', async () => {
    const f = await boot();
    f.componentRef.setInput('scenario', {
      ...SCENARIO,
      levers: [{ ...newLever(2025, 1), assumptions: 'ILLUSTRATIVE estimate' }],
    });
    f.componentRef.setInput('result', { ...RESULT, e1_4: TARGETS });
    await f.whenStable();
    const el = f.nativeElement as HTMLElement;
    expect(el.textContent).toContain('Illustrative assumptions.');
    expect(el.textContent).toContain('On track');
    expect(el.textContent).toContain('Short by 2.0 t');
    expect(el.textContent).toContain('−46.7%');
    expect(el.textContent).toContain('Reference blocker');
    const charts = f.debugElement.queryAll(By.directive(ChartProbe));
    expect(charts).toHaveLength(2);
    expect(charts[0].injector.get(ChartProbe).options()).toMatchObject({
      xAxis: { data: ['2025', '2035'] },
      legend: { data: ['Pathway', 'Target', 'Business as usual'] },
    });
    f.componentRef.setInput('tokens', { ...TOKENS, seq: '#abcdef' });
    await f.whenStable();
    expect(JSON.stringify(charts[0].injector.get(ChartProbe).options())).toContain('#abcdef');
  });
});
