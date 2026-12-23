import { Injectable, computed, inject, signal } from '@angular/core';
import type { Subscription } from 'rxjs';
import { InventoryApi } from '../../inventories/data-access/inventory.api';
import { errorMessage } from '../../../core/api/errors';
import { DisclosureApi } from '../data-access/disclosure.api';
import type {
  DisclosureOut,
  DisclosureQuery,
  InventorySummary,
  Framework,
  GridKey,
  DisclosureExports,
} from '../data-access/disclosure.models';
/** Per-route disclosure orchestration; the route retains its original latest-input cleanup. */
@Injectable()
export class DisclosureState {
  private readonly inventoryApi = inject(InventoryApi);
  private readonly api = inject(DisclosureApi);
  readonly inventories = signal<InventorySummary[]>([]);
  readonly inventoryId = signal<number | null>(null);
  readonly loaded = signal(false);
  readonly selectingInventory = signal(false);
  readonly error = signal('');
  readonly d = signal<DisclosureOut | null>(null);
  readonly framework = signal<Framework>('esrs');
  readonly priorId = signal<number | null>(null);
  readonly baseId = signal<number | null>(null);
  readonly netRevenue = signal<number | null>(null);
  readonly currency = signal('EUR');
  readonly etsShare = signal<number | null>(null);
  readonly grid = signal<Record<GridKey, number | null>>({
    grid_fossil: null,
    grid_nuclear: null,
    grid_renewable: null,
  });
  readonly query = computed<DisclosureQuery>(() => ({
    framework: this.framework(),
    prior_id: this.priorId(),
    base_id: this.baseId(),
    net_revenue: this.framework() === 'esrs' ? this.netRevenue() : null,
    revenue_currency: this.framework() === 'esrs' && this.netRevenue() ? this.currency() : null,
    ets_share: this.framework() === 'esrs' ? this.etsShare() : null,
    ...(this.framework() === 'esrs' && Object.values(this.grid()).every((v) => v !== null)
      ? this.grid()
      : {}),
  }));
  loadInventories(id: string | undefined): void {
    this.inventoryApi.inventories().subscribe({
      next: (list) => {
        this.inventories.set(list);
        this.loaded.set(true);
        this.inventoryId.set(id ? Number(id) : (list[0]?.id ?? null));
      },
      error: (e: unknown) => this.error.set(errorMessage(e)),
    });
  }
  exportUrl(format: 'csv' | 'md' | 'json'): string {
    const id = this.inventoryId();
    return id === null ? '#' : this.api.disclosureExportUrl(id, this.query(), format);
  }
  setGrid(key: GridKey, value: number | null): void {
    this.grid.update((g) => ({ ...g, [key]: value }));
  }
  loadDisclosure(id: number, q: DisclosureQuery): Subscription {
    return this.api.disclosure(id, q).subscribe({
      next: (d) => {
        this.d.set(d);
        this.error.set('');
      },
      error: (e: unknown) => this.error.set(errorMessage(e)),
    });
  }
  readonly exportUrls = computed<DisclosureExports>(() => ({
    csv: this.exportUrl('csv'),
    md: this.exportUrl('md'),
    json: this.exportUrl('json'),
  }));
  beginSelection(): void {
    this.selectingInventory.set(true);
    this.priorId.set(null);
    this.baseId.set(null);
  }
  endSelection(): void {
    this.selectingInventory.set(false);
  }
}
