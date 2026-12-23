import { Component, input, output } from '@angular/core';
import { FormsModule } from '@angular/forms';
import type { Portal, Submission } from '../data-access/supplier-portal.models';
import type { Evidence } from '../data-access/suppliers.models';
import { eventChecked } from '../../../shared/ui/form-events';
@Component({
  selector: 'os-supplier-portal-view',
  imports: [FormsModule],
  templateUrl: './supplier-portal-view.html',
})
export class SupplierPortalView {
  readonly portal = input.required<Portal | null>();
  readonly error = input.required<string>();
  readonly notice = input.required<string>();
  readonly busy = input.required<boolean>();
  readonly editable = input.required<boolean>();
  readonly model = input.required<Submission>();
  readonly evidenceUrl = input.required<string>();
  readonly modelChanged = output<Partial<Submission>>();
  readonly evidenceUrlChanged = output<string>();
  readonly uploadRequested = output<Event>();
  readonly refreshRequested = output<void>();
  readonly attachmentChanged = output<{ id: string; checked: boolean }>();
  readonly downloadRequested = output<Evidence>();
  readonly withdrawalRequested = output<Evidence>();
  readonly submissionRequested = output<void>();
  editModel<K extends keyof Submission>(key: K, value: Submission[K]): void {
    this.modelChanged.emit({ [key]: value });
  }
  readonly eventChecked = eventChecked;
}
