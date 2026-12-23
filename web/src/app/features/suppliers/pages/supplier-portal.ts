import { Component, inject } from '@angular/core';
import { SupplierPortalState } from '../state/supplier-portal.state';
import { SupplierPortalView } from '../components/supplier-portal-view';
import { SupplierPortalCapability } from '../data-access/supplier-portal.capability';
@Component({
  selector: 'os-supplier-portal',
  imports: [SupplierPortalView],
  providers: [SupplierPortalCapability, SupplierPortalState],
  template: `<os-supplier-portal-view
    [portal]="state.portal()"
    [error]="state.error()"
    [notice]="state.notice()"
    [busy]="state.busy()"
    [editable]="state.editable()"
    [model]="state.model"
    [evidenceUrl]="state.evidenceUrl"
    (modelChanged)="state.patchModel($event)"
    (evidenceUrlChanged)="state.evidenceUrl = $event"
    (uploadRequested)="state.upload($event)"
    (refreshRequested)="state.refresh()"
    (attachmentChanged)="state.attach($event.id, $event.checked)"
    (downloadRequested)="state.download($event)"
    (withdrawalRequested)="state.withdraw($event)"
    (submissionRequested)="state.submit()"
  />`,
})
export class SupplierPortalPage {
  protected readonly state = inject(SupplierPortalState);
}
