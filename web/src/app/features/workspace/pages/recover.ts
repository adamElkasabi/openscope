import { Component, inject } from '@angular/core';
import { RecoverState } from '../state/recover.state';
import { RecoverView } from '../components/recover-view';
import { RecoveryCapability } from '../data-access/recovery.capability';
@Component({
  selector: 'os-recover',
  imports: [RecoverView],
  providers: [RecoverState, RecoveryCapability],
  template: `<os-recover-view
    [error]="state.error()"
    [message]="state.message()"
    [busy]="state.busy()"
    [complete]="state.complete()"
    [token]="state.token"
    [action]="state.action"
    [email]="state.email"
    [password]="state.password"
    [code]="state.code"
    (emailChanged)="state.email = $event"
    (passwordChanged)="state.password = $event"
    (codeChanged)="state.code = $event"
    (requestRequested)="state.request($event)"
    (finishRequested)="state.finish()"
  />`,
})
export class RecoverPage {
  protected readonly state = inject(RecoverState);
}
