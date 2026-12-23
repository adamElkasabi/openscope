import { Component, inject } from '@angular/core';
import { SecurityState } from '../state/security.state';
import { SecurityView } from '../components/security-view';
import { WORKSPACE_NAVIGATION_PROVIDER } from './workspace-navigation';
@Component({
  selector: 'os-security',
  imports: [SecurityView],
  providers: [SecurityState, WORKSPACE_NAVIGATION_PROVIDER],
  template: `<os-security-view
    [error]="state.error()"
    [message]="state.message()"
    [busy]="state.busy()"
    [secret]="state.secret()"
    [recoveryCodes]="state.recoveryCodes()"
    [sessions]="state.sessions()"
    [password]="state.password"
    [code]="state.code"
    [oldPassword]="state.oldPassword"
    [newPassword]="state.newPassword"
    [factorCode]="state.factorCode"
    [disablePassword]="state.disablePassword"
    [disableCode]="state.disableCode"
    [user]="state.auth.user()"
    [databaseIsolation]="state.auth.databaseIsolation()"
    (passwordChanged)="state.password = $event"
    (codeChanged)="state.code = $event"
    (oldPasswordChanged)="state.oldPassword = $event"
    (newPasswordChanged)="state.newPassword = $event"
    (factorCodeChanged)="state.factorCode = $event"
    (disablePasswordChanged)="state.disablePassword = $event"
    (disableCodeChanged)="state.disableCode = $event"
    (setupRequested)="state.setup()"
    (confirmRequested)="state.confirm()"
    (passwordChangeRequested)="state.changePassword()"
    (mfaDisableRequested)="state.disableMfa()"
    (revokeRequested)="state.revoke()"
    (codesDismissed)="state.recoveryCodes.set([])"
  />`,
})
export class SecurityPage {
  protected readonly state = inject(SecurityState);
}
