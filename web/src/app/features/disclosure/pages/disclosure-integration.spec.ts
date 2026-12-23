import { provideHttpClient } from '@angular/common/http';
import { HttpTestingController, provideHttpClientTesting } from '@angular/common/http/testing';
import { TestBed } from '@angular/core/testing';
import { provideRouter, Router } from '@angular/router';
import { DisclosurePage } from './disclosure';
import { DisclosureState } from '../state/disclosure.state';
import { INVENTORIES, REPORT } from '../testing/disclosure.fixtures';
describe('native disclosure actual route composition', () => {
  afterEach(() => TestBed.inject(HttpTestingController).verify());
  async function boot() {
    TestBed.configureTestingModule({
      providers: [provideRouter([]), provideHttpClient(), provideHttpClientTesting()],
    });
    const f = TestBed.createComponent(DisclosurePage),
      http = TestBed.inject(HttpTestingController);
    f.detectChanges();
    http.expectOne('/api/inventories').flush(INVENTORIES);
    await f.whenStable();
    http.expectOne((r) => r.url === '/api/inventories/7/disclosure').flush(REPORT);
    await f.whenStable();
    return {
      f,
      http,
      el: f.nativeElement as HTMLElement,
      state: f.debugElement.injector.get(DisclosureState),
    };
  }
  it('wires comparison intent to query cancellation and URL replacement then destroys the pending request', async () => {
    const { f, http, el, state } = await boot();
    const select = el.querySelectorAll('select')[1];
    select.value = '9';
    select.dispatchEvent(new Event('change'));
    await f.whenStable();
    expect(state.priorId()).toBe(9);
    const first = http.expectOne((r) => r.url === '/api/inventories/7/disclosure');
    expect(el.querySelector<HTMLAnchorElement>('a[download]')?.href).toContain('prior_id=9');
    [...el.querySelectorAll('button')].find((b) => b.textContent?.trim() === 'IFRS S2')!.click();
    await f.whenStable();
    expect(first.cancelled).toBe(true);
    const pending = http.expectOne('/api/inventories/7/disclosure?framework=issb&prior_id=9');
    expect(state.framework()).toBe('issb');
    f.destroy();
    expect(pending.cancelled).toBe(true);
  });
  it('locks actual controls until navigation settles while preserving string destination and finally cleanup', async () => {
    const { f, http, el, state } = await boot();
    state.priorId.set(9);
    let finish!: (value: boolean) => void;
    const promise = new Promise<boolean>((resolve) => (finish = resolve));
    const navigate = vi.spyOn(TestBed.inject(Router), 'navigate').mockReturnValue(promise);
    const select = el.querySelector('select')!;
    select.value = '9';
    select.dispatchEvent(new Event('change'));
    await f.whenStable();
    expect(navigate).toHaveBeenCalledWith(['/disclosure', '9']);
    expect(state.priorId()).toBeNull();
    expect(el.querySelector<HTMLFieldSetElement>('fieldset[aria-label=Inputs]')!.disabled).toBe(
      true,
    );
    finish(false);
    await promise;
    await f.whenStable();
    expect(el.querySelector<HTMLFieldSetElement>('fieldset[aria-label=Inputs]')!.disabled).toBe(
      false,
    );
    const refreshed = http.expectOne('/api/inventories/7/disclosure?framework=esrs');
    refreshed.flush(REPORT);
  });
});
