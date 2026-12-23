import { DecimalPipe, JsonPipe } from '@angular/common';
import { Component, input, output } from '@angular/core';
import { FormsModule } from '@angular/forms';
import type { Portfolio, Result, Saved, Coverage } from '../data-access/pcaf.models';
@Component({
  selector: 'os-pcaf-view',
  imports: [FormsModule, DecimalPipe, JsonPipe],
  templateUrl: './pcaf-view.html',
})
export class PcafView {
  readonly error = input.required<string>();
  readonly busy = input.required<boolean>();
  readonly result = input.required<Result | null>();
  readonly saved = input.required<Saved[]>();
  readonly coverage = input.required<Coverage | null>();
  readonly templateNames = input.required<string[]>();
  readonly selectedTemplate = input.required<string>();
  readonly input = input.required<string>();
  readonly templateChanged = output<string>();
  readonly inputChanged = output<string>();
  readonly templateRequested = output<void>();
  readonly calculationRequested = output<boolean>();
  readonly savedSelected = output<Saved>();
  readonly downloadRequested = output<void>();
  percent(value: number | null | undefined) {
    return value == null
      ? 'N/A'
      : (value * 100).toLocaleString(undefined, { maximumFractionDigits: 2 }) + '%';
  }
  year(p: Portfolio) {
    return p.reporting_date?.slice(0, 4) ?? p.reporting_year;
  }
}
