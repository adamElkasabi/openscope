import { Injectable, inject, signal } from '@angular/core';
import { InventoryApi } from '../data-access/inventory.api';
import type { InventoryDetail, InventorySummary } from '../data-access/inventory.models';
import { RuntimeApi } from '../../../core/api/runtime.api';
import { errorMessage } from '../../../core/api/errors';

/** Per-route inventory loading/demo state. It does not own navigation or presentation. */
@Injectable()
export class OverviewState {
  private readonly api = inject(InventoryApi);
  private readonly runtime = inject(RuntimeApi);
  readonly inventories = signal<InventorySummary[]>([]);
  readonly inv = signal<InventoryDetail | null>(null);
  readonly loaded = signal(false);
  readonly busy = signal(false);
  readonly error = signal('');

  load(id: string | undefined): void {
    this.api.inventories().subscribe({
      next: (list) => {
        this.inventories.set(list);
        this.loaded.set(true);
        const target = id ? Number(id) : list[0]?.id;
        if (target) this.fetch(target);
      },
      error: (e) => this.error.set(errorMessage(e)),
    });
  }

  private fetch(id: number): void {
    this.api.inventory(id).subscribe({
      next: (d) => this.inv.set(d),
      error: (e) => this.error.set(errorMessage(e)),
    });
  }

  loadDemo(navigate: (id: number) => void): void {
    this.busy.set(true);
    this.runtime.demo().subscribe({
      next: (r) => {
        this.busy.set(false);
        navigate(r.inventory_id);
      },
      error: (e) => {
        this.busy.set(false);
        this.error.set(errorMessage(e));
      },
    });
  }
}
