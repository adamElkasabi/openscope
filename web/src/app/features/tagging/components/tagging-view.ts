import { Component, input, output } from '@angular/core';
import { FormsModule } from '@angular/forms';
import type { InventorySummary, Catalog, Tagging, Validation } from '../data-access/tagging.models';
@Component({
  selector: 'os-tagging-view',
  imports: [FormsModule],
  templateUrl: './tagging-view.html',
})
export class TaggingView {
  readonly inventories = input.required<InventorySummary[]>();
  readonly catalog = input.required<Catalog | null>();
  readonly report = input.required<Tagging | null>();
  readonly validation = input.required<Validation | null>();
  readonly error = input.required<string>();
  readonly busy = input.required<boolean>();
  readonly inventoryId = input.required<number | null>();
  readonly priorId = input.required<number | null>();
  readonly baseId = input.required<number | null>();
  readonly taxonomyId = input.required<string>();
  readonly identifier = input.required<string>();
  readonly scheme = input.required<string>();
  readonly netRevenue = input.required<number | null>();
  readonly currency = input.required<string>();
  readonly etsPercent = input.required<number | null>();
  readonly isCurrent = input.required<boolean>();
  readonly canDownload = input.required<boolean | undefined>();
  readonly inventoryIdChanged = output<number | null>();
  readonly taxonomyIdChanged = output<string>();
  readonly identifierChanged = output<string>();
  readonly schemeChanged = output<string>();
  readonly priorIdChanged = output<number | null>();
  readonly baseIdChanged = output<number | null>();
  readonly netRevenueChanged = output<number | null>();
  readonly currencyChanged = output<string>();
  readonly etsPercentChanged = output<number | null>();
  readonly validationRequested = output<void>();
  readonly downloadRequested = output<boolean>();
  dimensionKeys(value: Record<string, string>) {
    return Object.keys(value);
  }
}
