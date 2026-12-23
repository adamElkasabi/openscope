import { Component, inject } from '@angular/core';
import { TaggingState } from '../state/tagging.state';
import { TaggingView } from '../components/tagging-view';
@Component({
  selector: 'os-tagging',
  imports: [TaggingView],
  providers: [TaggingState],
  template: `<os-tagging-view
    [inventories]="state.inventories()"
    [catalog]="state.catalog()"
    [report]="state.report()"
    [validation]="state.validation()"
    [error]="state.error()"
    [busy]="state.busy()"
    [inventoryId]="state.inventoryId"
    [priorId]="state.priorId"
    [baseId]="state.baseId"
    [taxonomyId]="state.taxonomyId"
    [identifier]="state.identifier"
    [scheme]="state.scheme"
    [netRevenue]="state.netRevenue"
    [currency]="state.currency"
    [etsPercent]="state.etsPercent"
    [isCurrent]="state.isCurrent()"
    [canDownload]="state.canDownload()"
    (inventoryIdChanged)="state.inventoryId = $event; state.refresh()"
    (taxonomyIdChanged)="state.taxonomyId = $event; state.refresh()"
    (identifierChanged)="state.identifier = $event"
    (schemeChanged)="state.scheme = $event"
    (priorIdChanged)="state.priorId = $event; state.refresh()"
    (baseIdChanged)="state.baseId = $event; state.refresh()"
    (netRevenueChanged)="state.netRevenue = $event; state.refresh()"
    (currencyChanged)="state.currency = $event; state.refresh()"
    (etsPercentChanged)="state.etsPercent = $event; state.refresh()"
    (validationRequested)="state.validate()"
    (downloadRequested)="state.download($event)"
  />`,
})
export class TaggingPage {
  protected readonly state = inject(TaggingState);
}
