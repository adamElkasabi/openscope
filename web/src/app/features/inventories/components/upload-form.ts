import { Component, input, output, signal } from '@angular/core';
import type { InventoryUploadRequest } from '../data-access/inventory.models';
import { eventValue, eventNumber, eventChecked, eventFile } from '../../../shared/ui/form-events';

@Component({ selector: 'os-inventory-upload-form', templateUrl: './upload-form.html' })
export class InventoryUploadForm {
  readonly busy = input(false);
  readonly submitted = output<InventoryUploadRequest>();
  protected readonly invName = signal('My inventory');
  protected readonly gwp = signal('AR6');
  protected readonly year = signal<number | null>(new Date().getFullYear() - 1);
  protected readonly deriveCat3 = signal(true);
  protected readonly actFile = signal<File | null>(null);
  protected readonly value = eventValue;
  protected readonly number = eventNumber;
  protected readonly checked = eventChecked;
  protected readonly file = eventFile;
  protected submit(): void {
    const file = this.actFile();
    if (!file) return;
    this.submitted.emit({
      file,
      form: {
        name: this.invName(),
        gwp_set: this.gwp(),
        reporting_year: this.year(),
        derive_cat3: this.deriveCat3(),
      },
    });
  }
}
