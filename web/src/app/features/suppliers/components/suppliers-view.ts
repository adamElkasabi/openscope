import { Component, input, output } from '@angular/core';
import { FormsModule } from '@angular/forms';
import { DatePipe, DecimalPipe, JsonPipe } from '@angular/common';
import type {
  SupplierRequest,
  Evidence,
  History,
  Preview,
  InvitationDraft,
  InventoryOption,
} from '../data-access/suppliers.models';
@Component({
  selector: 'os-suppliers-view',
  imports: [FormsModule, DatePipe, DecimalPipe, JsonPipe],
  templateUrl: './suppliers-view.html',
})
export class SuppliersView {
  readonly requests = input.required<SupplierRequest[]>();
  readonly link = input.required<string>();
  readonly error = input.required<string>();
  readonly notice = input.required<string>();
  readonly busy = input.required<boolean>();
  readonly selected = input.required<SupplierRequest | null>();
  readonly files = input.required<Evidence[]>();
  readonly history = input.required<History[]>();
  readonly allocationRequest = input.required<SupplierRequest | null>();
  readonly preview = input.required<Preview | null>();
  readonly inventories = input.required<InventoryOption[]>();
  readonly notes = input.required<Record<number, string>>();
  readonly allocationText = input.required<string>();
  readonly previewInput = input.required<string>();
  readonly reverseText = input.required<string>();
  readonly model = input.required<InvitationDraft>();
  readonly invitationRequested = output<void>();
  readonly linkDismissed = output<void>();
  readonly modelChanged = output<Partial<InvitationDraft>>();
  readonly noteChanged = output<{ id: number; value: string }>();
  readonly reviewRequested = output<{ request: SupplierRequest; decision: string }>();
  readonly inspectionRequested = output<SupplierRequest>();
  readonly allocationRequested = output<SupplierRequest>();
  readonly redeliveryRequested = output<number>();
  readonly revocationRequested = output<number>();
  readonly downloadRequested = output<{ id: number; file: Evidence }>();
  readonly reversalPrepared = output<History>();
  readonly previewRequested = output<void>();
  readonly applyRequested = output<void>();
  readonly reverseRequested = output<void>();
  readonly allocationChanged = output<string>();
  readonly reverseChanged = output<string>();
  editModel<K extends keyof InvitationDraft>(key: K, value: InvitationDraft[K]): void {
    this.modelChanged.emit({ [key]: value });
  }
  selectLink(event: Event): void {
    (event.target as HTMLInputElement).select();
  }
}
