import { TestBed } from '@angular/core/testing';
import { provideRouter } from '@angular/router';
import { ReviewView } from './review-view';
import { AUDIT, FACTORS, META, line, run } from '../testing/classification.fixtures';

/** RouterLink is presentation; no HTTP, feature store, runtime or auth provider is installed. */
describe('classification pure review presentation', () => {
  beforeEach(() => TestBed.configureTestingModule({ providers: [provideRouter([])] }));
  it('keeps loading/empty precedence and emits demo intent without transport', async () => {
    const fixture = TestBed.createComponent(ReviewView);
    fixture.componentRef.setInput('error', 'Hidden initial error');
    await fixture.whenStable();
    const el = fixture.nativeElement as HTMLElement;
    expect(el.textContent).toContain('Loading…');
    expect(el.textContent).not.toContain('Hidden initial error');
    fixture.componentRef.setInput('loaded', true);
    await fixture.whenStable();
    const demo = vi.fn();
    fixture.componentInstance.demoRequested.subscribe(demo);
    expect(el.textContent).toContain('No classification runs yet');
    el.querySelector('button')!.click();
    expect(demo).toHaveBeenCalledOnce();
    expect(el.textContent).not.toContain('Hidden initial error');
  });
  it('retains zero-denominator percentage, unknown confidence and failed-batch notice projections', async () => {
    const fixture = TestBed.createComponent(ReviewView);
    fixture.componentRef.setInput(
      'run',
      run(7, { spend_by_status: {}, llm_usage: { failed_batches: ['a', 'b'] } }),
    );
    fixture.componentRef.setInput('runs', [run()]);
    fixture.componentRef.setInput('lines', [
      line({ source: 'none', decision: 'unresolved', factor_id: null, scope3_category: null }),
    ]);
    fixture.componentRef.setInput('audit', [AUDIT]);
    fixture.componentRef.setInput('meta', META);
    await fixture.whenStable();
    const el = fixture.nativeElement as HTMLElement;
    expect(el.textContent).toContain('Some model batches failed.');
    expect(el.textContent).toContain('0% of spend');
    expect(el.textContent).not.toContain('NaN');
    expect(el.textContent).toContain('No proposal');
    expect(el.textContent).toContain('Prior reviewer');
    expect([...el.querySelectorAll('button')].some((b) => b.textContent?.trim() === 'Accept')).toBe(
      false,
    );
  });
  it('emits typed override drafts, trim and cancel intents without mutating bound state', async () => {
    const fixture = TestBed.createComponent(ReviewView);
    const record = run();
    const item = line();
    fixture.componentRef.setInput('run', record);
    fixture.componentRef.setInput('lines', [item]);
    fixture.componentRef.setInput('meta', META);
    fixture.componentRef.setInput('spendFactors', FACTORS);
    fixture.componentRef.setInput('editing', item.line_id);
    const factor = vi.fn();
    const note = vi.fn();
    const cancel = vi.fn();
    const submit = vi.fn();
    fixture.componentInstance.factorChanged.subscribe(factor);
    fixture.componentInstance.noteChanged.subscribe(note);
    fixture.componentInstance.editingChanged.subscribe(cancel);
    fixture.componentInstance.overrideSubmitted.subscribe(submit);
    await fixture.whenStable();
    const el = fixture.nativeElement as HTMLElement;
    const factorInput = el.querySelector<HTMLInputElement>('[aria-label="Emission factor"]')!;
    factorInput.value = ' F-4 ';
    factorInput.dispatchEvent(new Event('input'));
    expect(factor).toHaveBeenCalledExactlyOnceWith('F-4');
    expect(fixture.componentInstance.ovFactor()).toBe('');
    const noteInput = el.querySelector<HTMLInputElement>('[aria-label="Note"]')!;
    noteInput.value = ' raw note ';
    noteInput.dispatchEvent(new Event('input'));
    expect(note).toHaveBeenCalledExactlyOnceWith(' raw note ');
    el.querySelector('form')!.dispatchEvent(new Event('submit', { cancelable: true }));
    expect(submit).toHaveBeenCalledExactlyOnceWith({ run: record, line: item });
    [...el.querySelectorAll('button')].find((b) => b.textContent?.trim() === 'Cancel')!.click();
    expect(cancel).toHaveBeenCalledExactlyOnceWith(null);
  });
});
