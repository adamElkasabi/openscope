import { Component, computed, input, signal } from '@angular/core';
import { RouterLink } from '@angular/router';
import type { Line } from '../data-access/inventory.models';
import type { ChartTokens } from '../../../shared/charts/tokens';
import { METHOD_LABELS, kgco2e } from '../../../shared/format/format';
import { eventValue } from '../../../shared/ui/form-events';
import { Notice } from '../../../shared/ui/ui';

/** Local filtering/expanded-row state only; no transport, router service or feature store. */
@Component({
  selector: 'os-inventory-lines',
  imports: [RouterLink, Notice],
  templateUrl: './lines-view.html',
})
export class InventoryLinesView {
  readonly id = input.required<string>();
  readonly lines = input<Line[]>([]);
  readonly error = input('');
  readonly tokens = input.required<ChartTokens>();
  protected readonly query = signal('');
  protected readonly scope = signal('');
  protected readonly open = signal<string | null>(null);
  protected readonly value = eventValue;
  protected readonly filtered = computed(() => {
    const q = this.query().toLowerCase().trim();
    const s = this.scope();
    return this.lines().filter(
      (l) =>
        (!s || String(l.scope) === s) &&
        (!q ||
          [l.activity_id, l.description, l.factor_id, l.site, l.supplier]
            .join(' ')
            .toLowerCase()
            .includes(q)),
    );
  });

  protected readonly kg = kgco2e;
  protected method(m: string): string {
    return METHOD_LABELS[m] ?? m;
  }
  protected key(l: Line): string {
    return l.activity_id + (l.scope2_method ?? '');
  }
  protected toggle(l: Line): void {
    this.open.update((o) => (o === this.key(l) ? null : this.key(l)));
  }
}
