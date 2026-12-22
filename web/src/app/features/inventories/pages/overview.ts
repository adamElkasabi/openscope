import { Component, effect, inject, input } from '@angular/core';
import { Router } from '@angular/router';
import { ThemeService } from '../../../core/theme/theme.service';
import { InventoryOverviewView } from '../components/overview-view';
import { OverviewState } from '../state/overview.state';

@Component({
  selector: 'os-overview',
  imports: [InventoryOverviewView],
  providers: [OverviewState],
  template: `<os-inventory-overview
    [inv]="state.inv()"
    [inventories]="state.inventories()"
    [loaded]="state.loaded()"
    [busy]="state.busy()"
    [error]="state.error()"
    [tokens]="tokens()"
    (selected)="select($event)"
    (demoRequested)="loadDemo()"
  />`,
})
export class OverviewPage {
  protected readonly state = inject(OverviewState);
  protected readonly tokens = inject(ThemeService).tokens;
  private readonly router = inject(Router);
  readonly id = input<string>();
  constructor() {
    effect(() => this.state.load(this.id()));
  }
  protected select(id: string): void {
    void this.router.navigate(['/overview', id]);
  }
  protected loadDemo(): void {
    this.state.loadDemo((id) => {
      void this.router.navigate(['/overview', id]);
    });
  }
}
