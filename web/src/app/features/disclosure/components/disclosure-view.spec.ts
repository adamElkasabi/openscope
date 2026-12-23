import { TestBed } from '@angular/core/testing';
import { provideRouter } from '@angular/router';
import { DisclosureView } from './disclosure-view';
import { INVENTORIES, REPORT } from '../testing/disclosure.fixtures';
describe('native disclosure service-free presentation', () => {
  async function boot() {
    TestBed.configureTestingModule({ providers: [provideRouter([])] });
    const f = TestBed.createComponent(DisclosureView);
    for (const [key, value] of Object.entries({
      inventories: INVENTORIES,
      inventoryId: 7,
      loaded: true,
      selectingInventory: false,
      error: '',
      d: REPORT,
      framework: 'esrs',
      priorId: null,
      baseId: null,
      netRevenue: null,
      currency: 'EUR',
      etsShare: null,
      grid: { grid_fossil: null, grid_nuclear: null, grid_renewable: null },
      exportUrls: { csv: '/reference.csv', md: '/reference.md', json: '/reference.json' },
    }))
      f.componentRef.setInput(key, value);
    await f.whenStable();
    return { f, el: f.nativeElement as HTMLElement };
  }
  it('renders supplied export destinations without HTTP/state/auth providers', async () => {
    const { el } = await boot();
    expect([...el.querySelectorAll('a[download]')].map((a) => a.getAttribute('href'))).toEqual([
      '/reference.csv',
      '/reference.md',
      '/reference.json',
    ]);
    expect(el.textContent).toContain('Reference ESRS disclosure');
  });
  it('retains server ready semantics and displays earlier report beside an error', async () => {
    const { f, el } = await boot();
    f.componentRef.setInput('d', { ...REPORT, ready: true });
    f.componentRef.setInput('error', 'Earlier report remains visible');
    await f.whenStable();
    expect(el.textContent).toContain('No blockers');
    expect(el.textContent).toContain('Reference blocker');
    expect(el.textContent).toContain('Earlier report remains visible');
    expect(el.textContent).toContain('Reference GHG total');
  });
  it('excludes the current inventory from comparisons and emits typed IDs/null and grid values', async () => {
    const { f, el } = await boot();
    const selects = el.querySelectorAll('select');
    expect([...selects[1].querySelectorAll('option')].map((o) => o.value)).toEqual(['', '9', '11']);
    const prior = vi.spyOn(f.componentInstance.priorChanged, 'emit'),
      base = vi.spyOn(f.componentInstance.baseChanged, 'emit'),
      grid = vi.spyOn(f.componentInstance.gridChanged, 'emit');
    selects[1].value = '9';
    selects[1].dispatchEvent(new Event('change'));
    selects[2].value = '';
    selects[2].dispatchEvent(new Event('change'));
    const gridInputs = el.querySelectorAll('fieldset fieldset input');
    const first = gridInputs[0] as HTMLInputElement;
    first.value = '0';
    first.dispatchEvent(new Event('change'));
    expect(prior).toHaveBeenCalledWith(9);
    expect(base).toHaveBeenCalledWith(null);
    expect(grid).toHaveBeenCalledWith({ key: 'grid_fossil', value: 0 });
    expect(f.componentInstance.priorId()).toBeNull();
  });
  it('disables only the original input fieldset during selection and keeps framework controls available', async () => {
    const { f, el } = await boot();
    f.componentRef.setInput('selectingInventory', true);
    await f.whenStable();
    expect(el.querySelector<HTMLFieldSetElement>('fieldset[aria-label=Inputs]')!.disabled).toBe(
      true,
    );
    const framework = vi.spyOn(f.componentInstance.frameworkChanged, 'emit');
    const button = [...el.querySelectorAll('button')].find(
      (b) => b.textContent?.trim() === 'IFRS S2',
    )!;
    expect(button.disabled).toBe(false);
    button.click();
    expect(framework).toHaveBeenCalledWith('issb');
  });
});
