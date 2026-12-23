import { TestBed } from '@angular/core/testing';
import { PcafView } from './pcaf-view';
import { COVERAGE, TEMPLATES, KEY, PORTFOLIO, SAVED, RESULT } from '../testing/pcaf.fixtures';
describe('Native PCAF service-independent presentation', () => {
  async function boot() {
    TestBed.configureTestingModule({ imports: [PcafView] });
    const f = TestBed.createComponent(PcafView);
    for (const [k, v] of Object.entries({
      error: '',
      busy: false,
      result: RESULT,
      saved: [SAVED],
      coverage: COVERAGE,
      templateNames: Object.keys(TEMPLATES),
      selectedTemplate: KEY,
      input: JSON.stringify(PORTFOLIO, null, 2),
    }))
      f.componentRef.setInput(k, v);
    await f.whenStable();
    return { f, view: f.componentInstance, el: f.nativeElement as HTMLElement };
  }
  it('renders without HTTP/router/auth/workspace/state providers and emits all user intents without mutating supplied data', async () => {
    const { f, view, el } = await boot();
    const intents: unknown[] = [];
    view.templateChanged.subscribe((v) => intents.push(['template', v]));
    view.inputChanged.subscribe((v) => intents.push(['input', v]));
    view.templateRequested.subscribe(() => intents.push('use'));
    view.calculationRequested.subscribe((v) => intents.push(['calculate', v]));
    view.savedSelected.subscribe((v) => intents.push(['load', v]));
    view.downloadRequested.subscribe(() => intents.push('download'));
    const select = el.querySelector('select')!;
    select.value = 'reference/other';
    select.dispatchEvent(new Event('change'));
    const editor = el.querySelector('textarea')!;
    editor.value = 'editor draft';
    editor.dispatchEvent(new Event('input'));
    await f.whenStable();
    for (const label of [
      'Use synthetic template',
      'Calculate',
      'Calculate & save',
      'Download input and result JSON',
      'Reference portfolio · 2025',
    ]) {
      const b = [...el.querySelectorAll('button')].find((b) => b.textContent?.trim() === label)!;
      b.click();
    }
    expect(intents).toEqual([
      ['template', 'reference/other'],
      ['input', 'editor draft'],
      'use',
      ['calculate', false],
      ['calculate', true],
      'download',
      ['load', SAVED],
    ]);
    expect(view.input()).toBe(JSON.stringify(PORTFOLIO, null, 2));
    expect(view.selectedTemplate()).toBe(KEY);
    expect(view.result()).toBe(RESULT);
  });
  it('keeps percentage and reporting-year edge semantics including zero and empty date', async () => {
    const { view } = await boot();
    expect(view.percent(null)).toBe('N/A');
    expect(view.percent(undefined)).toBe('N/A');
    expect(view.percent(0)).toBe('0%');
    expect(view.percent(0.123456)).toBe(
      (12.3456).toLocaleString(undefined, { maximumFractionDigits: 2 }) + '%',
    );
    expect(view.year({ ...PORTFOLIO, reporting_date: '', reporting_year: 1990 })).toBe('');
    expect(view.year({ ...PORTFOLIO, reporting_date: undefined, reporting_year: 1990 })).toBe(1990);
  });
});
