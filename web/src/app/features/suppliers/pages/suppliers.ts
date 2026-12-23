import { Component, inject } from '@angular/core';
import { SuppliersState } from '../state/suppliers.state';
import { SuppliersView } from '../components/suppliers-view';
@Component({
  selector: 'os-suppliers',
  imports: [SuppliersView],
  providers: [SuppliersState],
  template: `<os-suppliers-view
    [requests]="state.requests()"
    [link]="state.link()"
    [error]="state.error()"
    [notice]="state.notice()"
    [busy]="state.busy()"
    [selected]="state.selected()"
    [files]="state.files()"
    [history]="state.history()"
    [allocationRequest]="state.allocationRequest()"
    [preview]="state.preview()"
    [inventories]="state.inventories()"
    [notes]="state.notes"
    [allocationText]="state.allocationText"
    [previewInput]="state.previewInput"
    [reverseText]="state.reverseText"
    [model]="state.model"
    (invitationRequested)="state.invite()"
    (linkDismissed)="state.link.set('')"
    (modelChanged)="state.patchModel($event)"
    (noteChanged)="state.setNote($event.id, $event.value)"
    (reviewRequested)="state.review($event.request, $event.decision)"
    (inspectionRequested)="state.inspect($event)"
    (allocationRequested)="state.allocate($event)"
    (redeliveryRequested)="state.redeliver($event)"
    (revocationRequested)="state.revoke($event)"
    (downloadRequested)="state.download($event.id, $event.file)"
    (reversalPrepared)="state.prepareReverse($event)"
    (previewRequested)="state.previewAllocation()"
    (applyRequested)="state.applyAllocation()"
    (reverseRequested)="state.reverse()"
    (allocationChanged)="state.allocationText = $event"
    (reverseChanged)="state.reverseText = $event"
  />`,
})
export class SuppliersPage {
  protected readonly state = inject(SuppliersState);
}
