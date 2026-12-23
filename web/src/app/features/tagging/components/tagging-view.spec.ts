import { TestBed } from '@angular/core/testing';
import { TaggingView } from './tagging-view';
import { INVENTORIES, CATALOG, REPORT, VALIDATION } from '../testing/tagging.fixtures';
describe('Native tagging service-independent presentation', () => {
  async function boot() {
    TestBed.configureTestingModule({ imports: [TaggingView] });
    const f = TestBed.createComponent(TaggingView);
    for (const [k, v] of Object.entries({
      inventories: INVENTORIES,
      catalog: CATALOG,
      report: REPORT,
      validation: VALIDATION,
      error: '',
      busy: false,
      inventoryId: 7,
      priorId: null,
      baseId: null,
      taxonomyId: 'esrs-set1-2024',
      identifier: 'Native entity',
      scheme: 'https://example.invalid/scheme',
      netRevenue: null,
      currency: '',
      etsPercent: null,
      isCurrent: true,
      canDownload: true,
    }))
      f.componentRef.setInput(k, v);
    await f.whenStable();
    return { f, view: f.componentInstance, el: f.nativeElement as HTMLElement };
  }
  it('emits raw/native form values for all nine fields without mutating supplied inputs or injecting state/services', async () => {
    const { f, view, el } = await boot(),
      intents: unknown[] = [];
    view.inventoryIdChanged.subscribe((v) => intents.push(['inventory', v]));
    view.taxonomyIdChanged.subscribe((v) => intents.push(['taxonomy', v]));
    view.identifierChanged.subscribe((v) => intents.push(['identifier', v]));
    view.schemeChanged.subscribe((v) => intents.push(['scheme', v]));
    view.priorIdChanged.subscribe((v) => intents.push(['prior', v]));
    view.baseIdChanged.subscribe((v) => intents.push(['base', v]));
    view.netRevenueChanged.subscribe((v) => intents.push(['revenue', v]));
    view.currencyChanged.subscribe((v) => intents.push(['currency', v]));
    view.etsPercentChanged.subscribe((v) => intents.push(['ets', v]));
    for (const [name, index] of [
      ['inventory', 2],
      ['taxonomy', 1],
      ['prior', 2],
      ['base', 2],
      ['currency', 1],
    ] as const) {
      const e = el.querySelector<HTMLSelectElement>(`[name=${name}]`)!;
      e.selectedIndex = index;
      e.dispatchEvent(new Event('change'));
    }
    for (const [name, value] of [
      ['identifier', ' Raw entity '],
      ['scheme', ' Raw scheme '],
      ['revenue', '0'],
      ['ets', '0'],
    ] as const) {
      const e = el.querySelector<HTMLInputElement>(`[name=${name}]`)!;
      e.value = value;
      e.dispatchEvent(new Event('input'));
    }
    await f.whenStable();
    expect(intents).toEqual([
      ['inventory', 6],
      ['taxonomy', 'reference-other'],
      ['prior', 6],
      ['base', 6],
      ['currency', 'EUR'],
      ['identifier', ' Raw entity '],
      ['scheme', 'Raw scheme'],
      ['revenue', 0],
      ['ets', 0],
    ]);
    expect(view.inventoryId()).toBe(7);
    expect(view.identifier()).toBe('Native entity');
    expect(view.netRevenue()).toBeNull();
  });
  it('emits validation/instance/bundle intents and retains unsorted dimension keys and supplied stale/busy guards', async () => {
    const { f, view, el } = await boot(),
      intents: unknown[] = [];
    view.validationRequested.subscribe(() => intents.push('validate'));
    view.downloadRequested.subscribe((v) => intents.push(['download', v]));
    el.querySelector('form')!.dispatchEvent(
      new Event('submit', { bubbles: true, cancelable: true }),
    );
    for (const b of [...el.querySelectorAll('button')].filter((b) =>
      b.textContent?.trim().startsWith('Download'),
    ))
      b.click();
    expect(intents).toEqual(['validate', ['download', false], ['download', true]]);
    expect(view.dimensionKeys({ z: 'last', a: 'first' })).toEqual(['z', 'a']);
    f.componentRef.setInput('isCurrent', false);
    f.componentRef.setInput('canDownload', false);
    f.componentRef.setInput('busy', true);
    await f.whenStable();
    expect(el.textContent).toContain('Inputs changed. Validate again before download.');
    expect([...el.querySelectorAll('button')].every((b) => b.disabled)).toBe(true);
  });
});
