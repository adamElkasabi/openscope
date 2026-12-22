import { Component, effect, inject, input } from '@angular/core';
import { Router } from '@angular/router';
import { ThemeService } from '../../../core/theme/theme.service';
import { PathwaysView } from '../components/pathways-view';
import { PlanningState } from '../state/planning.state';
@Component({
  selector: 'os-pathways',
  imports: [PathwaysView],
  providers: [PlanningState],
  template: `<os-pathways-view
    [inventories]="state.inventories()"
    [inventoryId]="state.inventoryId()"
    [scenario]="state.scenario()"
    [result]="state.result()"
    [loaded]="state.loaded()"
    [busy]="state.busy()"
    [error]="state.error()"
    [demoAvailable]="state.demoAvailable()"
    [initiallyOpen]="state.initiallyOpen()"
    [tokens]="tokens()"
    (inventorySelected)="selectInventory($event)"
    (demoRequested)="state.loadDemoScenario()"
    (simulationRequested)="state.runPathway()"
    (targetsRequested)="state.downloadTargets($event)"
    (scenarioEdited)="state.set($event.key, $event.value)"
    (growthEdited)="state.setGrowth($event.scope, $event.value)"
    (leverEdited)="state.setLever($event.index, $event.patch)"
    (selectorEdited)="state.setSelector($event.index, $event.patch)"
    (leverAdded)="state.addLever()"
    (leverRemoved)="state.removeLever($event)"
  />`,
})
export class PathwaysPage {
  readonly id = input<string>();
  protected readonly state = inject(PlanningState);
  protected readonly tokens = inject(ThemeService).tokens;
  private readonly router = inject(Router);
  constructor() {
    effect(() => this.state.load(this.id()));
  }
  protected selectInventory(ev: Event): void {
    this.router.navigate(['/pathways', (ev.target as HTMLSelectElement).value]);
  }
}
