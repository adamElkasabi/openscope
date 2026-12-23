import { Component, inject } from '@angular/core';
import { AccountState } from '../state/account.state';
import { AccountView } from '../components/account-view';
import { WORKSPACE_NAVIGATION_PROVIDER } from './workspace-navigation';
@Component({
  selector: 'os-account',
  imports: [AccountView],
  providers: [AccountState, WORKSPACE_NAVIGATION_PROVIDER],
  template: `<os-account-view
    [error]="state.error()"
    [message]="state.message()"
    [busy]="state.busy()"
    [members]="state.members()"
    [registering]="state.registering"
    [email]="state.email"
    [password]="state.password"
    [totpCode]="state.totpCode"
    [workspace]="state.workspace"
    [enabled]="state.auth.enabled()"
    [user]="state.auth.user()"
    [registrationEnabled]="state.auth.registrationEnabled()"
    [member]="state.member"
    (registeringChanged)="state.registering = $event"
    (emailChanged)="state.email = $event"
    (passwordChanged)="state.password = $event"
    (totpCodeChanged)="state.totpCode = $event"
    (workspaceChanged)="state.workspace = $event"
    (logoutRequested)="state.logout()"
    (submitRequested)="state.submit()"
    (memberRequested)="state.addMember()"
  />`,
})
export class AccountPage {
  protected readonly state = inject(AccountState);
}
