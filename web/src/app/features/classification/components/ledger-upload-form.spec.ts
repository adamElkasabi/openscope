import { TestBed } from '@angular/core/testing';
import { LedgerUploadForm } from './ledger-upload-form';

describe('classification pure ledger upload form', () => {
  it('emits nothing for missing files and needs no HTTP, auth, router or store provider', async () => {
    const fixture = TestBed.createComponent(LedgerUploadForm);
    const submitted = vi.fn();
    fixture.componentInstance.submitted.subscribe(submitted);
    await fixture.whenStable();
    const el = fixture.nativeElement as HTMLElement;
    el.querySelector('form')!.dispatchEvent(new Event('submit', { cancelable: true }));
    expect(submitted).not.toHaveBeenCalled();
    expect(el.querySelector<HTMLInputElement>('[type=checkbox]')?.disabled).toBe(true);
  });
  it('preserves first-file semantics, native NaN number input and currency omission', async () => {
    const fixture = TestBed.createComponent(LedgerUploadForm);
    const submitted = vi.fn();
    fixture.componentInstance.submitted.subscribe(submitted);
    await fixture.whenStable();
    const el = fixture.nativeElement as HTMLElement;
    const files = [new File([], 'first.csv'), new File([], 'second.csv')];
    const picker = el.querySelector<HTMLInputElement>('[type=file]')!;
    Object.defineProperty(picker, 'files', { value: files });
    picker.dispatchEvent(new Event('change'));
    const number = el.querySelector<HTMLInputElement>('[type=number]')!;
    number.value = '';
    number.dispatchEvent(new Event('input'));
    el.querySelector('form')!.dispatchEvent(new Event('submit', { cancelable: true }));
    expect(submitted).toHaveBeenCalledExactlyOnceWith({
      file: files[0],
      form: { name: 'Purchase ledger', threshold: NaN, use_llm: false, currency: undefined },
    });
  });
  it('keeps uppercase-without-trim, checkbox value and externally shared busy gating', async () => {
    const fixture = TestBed.createComponent(LedgerUploadForm);
    fixture.componentRef.setInput('llmEnabled', true);
    const submitted = vi.fn();
    fixture.componentInstance.submitted.subscribe(submitted);
    await fixture.whenStable();
    const el = fixture.nativeElement as HTMLElement;
    const text = el.querySelectorAll<HTMLInputElement>('input:not([type])');
    text[1].value = ' eur ';
    text[1].dispatchEvent(new Event('input'));
    const check = el.querySelector<HTMLInputElement>('[type=checkbox]')!;
    check.checked = true;
    check.dispatchEvent(new Event('change'));
    const file = new File([], 'ledger.csv');
    Object.defineProperty(el.querySelector('[type=file]')!, 'files', { value: [file] });
    el.querySelector('[type=file]')!.dispatchEvent(new Event('change'));
    fixture.componentRef.setInput('busy', true);
    await fixture.whenStable();
    expect(el.querySelector<HTMLButtonElement>('button')?.disabled).toBe(true);
    fixture.componentRef.setInput('busy', false);
    await fixture.whenStable();
    el.querySelector('form')!.dispatchEvent(new Event('submit', { cancelable: true }));
    expect(submitted).toHaveBeenCalledExactlyOnceWith({
      file,
      form: { name: 'Purchase ledger', threshold: 0.85, use_llm: true, currency: ' EUR ' },
    });
  });
});
