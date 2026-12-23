import { Component, effect, inject, input } from '@angular/core';
import { Router } from '@angular/router';
import { DisclosureView } from '../components/disclosure-view';
import { DisclosureState } from '../state/disclosure.state';
@Component({
  selector: 'os-disclosure',
  imports: [DisclosureView],
  providers: [DisclosureState],
  template: `<os-disclosure-view
    [inventories]="state.inventories()"
    [inventoryId]="state.inventoryId()"
    [loaded]="state.loaded()"
    [selectingInventory]="state.selectingInventory()"
    [error]="state.error()"
    [d]="state.d()"
    [framework]="state.framework()"
    [priorId]="state.priorId()"
    [baseId]="state.baseId()"
    [netRevenue]="state.netRevenue()"
    [currency]="state.currency()"
    [etsShare]="state.etsShare()"
    [grid]="state.grid()"
    [exportUrls]="state.exportUrls()"
    (inventorySelected)="selectInventory($event)"
    (frameworkChanged)="state.framework.set($event)"
    (priorChanged)="state.priorId.set($event)"
    (baseChanged)="state.baseId.set($event)"
    (revenueChanged)="state.netRevenue.set($event)"
    (currencyChanged)="state.currency.set($event)"
    (etsChanged)="state.etsShare.set($event)"
    (gridChanged)="state.setGrid($event.key, $event.value)"
  />`,
})
export class DisclosurePage {
  readonly id = input<string>();
  protected readonly state = inject(DisclosureState);
  private readonly router = inject(Router);
  constructor() {
    effect(() => this.state.loadInventories(this.id()));
    // Retain the existing latest-input unsubscribe policy, including route destruction.
    effect((onCleanup) => {
      const id = this.state.inventoryId();
      const q = this.state.query();
      if (id === null) return;
      const sub = this.state.loadDisclosure(id, q);
      onCleanup(() => sub.unsubscribe());
    });
  }
  protected selectInventory(ev: Event): void {
    this.state.beginSelection();
    void this.router
      .navigate(['/disclosure', (ev.target as HTMLSelectElement).value])
      .finally(() => this.state.endSelection());
  }
}
