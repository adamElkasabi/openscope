import { Component, inject } from '@angular/core';
import { FactorsView } from '../components/factors-view';
import { FactorsState } from '../state/factors.state';

@Component({
  selector: 'os-factors',
  imports: [FactorsView],
  providers: [FactorsState],
  template: `<os-factors-view
    [q]="state.q()"
    [items]="state.items()"
    [total]="state.total()"
    [offset]="state.offset()"
    [error]="state.error()"
    (queryChanged)="state.q.set($event)"
    (scopeChanged)="state.scope.set($event)"
    (searched)="state.search($event)"
  />`,
})
export class FactorsPage {
  protected readonly state = inject(FactorsState);
  constructor() {
    this.state.search(0);
  }
}
