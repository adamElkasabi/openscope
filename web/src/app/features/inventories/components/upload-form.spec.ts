import { TestBed } from '@angular/core/testing';
import { InventoryUploadForm } from './upload-form';
import type { InventoryUploadRequest } from '../data-access/inventory.models';

async function render() {
  const fixture = TestBed.createComponent(InventoryUploadForm);
  await fixture.whenStable();
  return fixture;
}

describe('inventory upload presentation', () => {
  it('keeps the original default names, GWP, category-3 derivation and prior calendar year', async () => {
    const fixture = await render();
    const el = fixture.nativeElement as HTMLElement;
    expect(el.querySelector<HTMLInputElement>('input[required]')?.value).toBe('My inventory');
    expect(el.querySelector('select')?.value).toBe('AR6');
    expect(el.querySelector<HTMLInputElement>('input[type=number]')?.valueAsNumber).toBe(
      new Date().getFullYear() - 1,
    );
    expect(el.querySelector<HTMLInputElement>('input[type=checkbox]')?.checked).toBe(true);
    expect(el.querySelector('button')?.disabled).toBe(true);
  });

  it('emits the exact inventory request instead of performing HTTP or navigation', async () => {
    const fixture = await render();
    const el = fixture.nativeElement as HTMLElement;
    const emitted: InventoryUploadRequest[] = [];
    fixture.componentInstance.submitted.subscribe((request) => emitted.push(request));
    const file = new File(['activity_id,quantity\nA1,1'], 'reference.csv');
    const picker = el.querySelector<HTMLInputElement>('input[type=file]')!;
    Object.defineProperty(picker, 'files', { value: [file] });
    picker.dispatchEvent(new Event('change'));
    const checkbox = el.querySelector<HTMLInputElement>('input[type=checkbox]')!;
    checkbox.checked = false;
    checkbox.dispatchEvent(new Event('change'));
    const year = el.querySelector<HTMLInputElement>('input[type=number]')!;
    year.value = '2024';
    year.dispatchEvent(new Event('input'));
    await fixture.whenStable();
    expect(el.querySelector('button')?.disabled).toBe(false);
    el.querySelector('form')!.dispatchEvent(new Event('submit', { cancelable: true }));
    expect(emitted).toEqual([
      {
        file,
        form: { name: 'My inventory', gwp_set: 'AR6', reporting_year: 2024, derive_cat3: false },
      },
    ]);
  });

  it('honors busy from the shared upload route without owning a feature-global busy flag', async () => {
    const fixture = await render();
    fixture.componentRef.setInput('busy', true);
    await fixture.whenStable();
    expect((fixture.nativeElement as HTMLElement).querySelector('button')?.disabled).toBe(true);
  });
});
