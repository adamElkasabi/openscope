import { provideHttpClient } from '@angular/common/http';
import { HttpTestingController, provideHttpClientTesting } from '@angular/common/http/testing';
import { TestBed } from '@angular/core/testing';
import { provideRouter, Router } from '@angular/router';
import { PathwaysPage } from './pathways';
import { PlanningState } from '../state/planning.state';
import { inventory } from '../testing/planning.fixtures';
describe('planning actual route composition', () => {
  afterEach(() => {
    TestBed.inject(HttpTestingController).verify();
    localStorage.clear();
  });
  async function boot() {
    TestBed.configureTestingModule({
      providers: [provideRouter([]), provideHttpClient(), provideHttpClientTesting()],
    });
    const f = TestBed.createComponent(PathwaysPage),
      http = TestBed.inject(HttpTestingController);
    http.expectOne('/api/meta').flush({ demo_available: true });
    f.detectChanges();
    http.expectOne('/api/inventories').flush([inventory()]);
    http.expectOne('/api/inventories/7').flush(inventory());
    await f.whenStable();
    return { f, http, el: f.nativeElement as HTMLElement };
  }
  it('wires view edits, persistence, add/remove, simulation and shared failure display to real state', async () => {
    const { f, http, el } = await boot();
    const state = f.debugElement.injector.get(PlanningState);
    const name = el.querySelector<HTMLInputElement>('section[aria-label="Scenario"] input')!;
    name.value = 'Edited in view';
    name.dispatchEvent(new Event('change'));
    expect(state.scenario()?.name).toBe('Edited in view');
    [...el.querySelectorAll('button')].find((b) => b.textContent?.includes('+ Add lever'))!.click();
    await f.whenStable();
    expect(state.scenario()?.levers).toHaveLength(1);
    [...el.querySelectorAll('button')].find((b) => b.textContent?.trim() === 'Remove')!.click();
    await f.whenStable();
    expect(state.scenario()?.levers).toHaveLength(0);
    const run = [...el.querySelectorAll('button')].find(
      (b) => b.textContent?.trim() === 'Run simulation',
    )!;
    run.click();
    await f.whenStable();
    expect(run.disabled).toBe(true);
    const req = http.expectOne('/api/inventories/7/pathway');
    expect(req.request.body.name).toBe('Edited in view');
    req.flush({ detail: 'Reference route failure' }, { status: 422, statusText: 'Invalid' });
    await f.whenStable();
    expect(el.textContent).toContain('Reference route failure');
    expect(run.disabled).toBe(false);
  });
  it('wires native inventory-selection intent to the original string navigation', async () => {
    const { el } = await boot();
    const navigate = vi.spyOn(TestBed.inject(Router), 'navigate').mockResolvedValue(true);
    const select = el.querySelector<HTMLSelectElement>('#inv')!;
    select.value = '7';
    select.dispatchEvent(new Event('change'));
    expect(navigate).toHaveBeenCalledWith(['/pathways', '7']);
  });
});
