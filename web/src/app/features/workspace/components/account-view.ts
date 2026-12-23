import { Component, input, output } from '@angular/core';
import { FormsModule } from '@angular/forms';
import { RouterLink } from '@angular/router';
import type { WorkspaceUser, InvitationDraft } from '../data-access/workspace.models';
@Component({
  selector: 'os-account-view',
  imports: [FormsModule, RouterLink],
  templateUrl: './account-view.html',
})
export class AccountView {
  readonly error = input.required<string>();
  readonly message = input.required<string>();
  readonly busy = input.required<boolean>();
  readonly members = input.required<WorkspaceUser[]>();
  readonly registering = input.required<boolean>();
  readonly email = input.required<string>();
  readonly password = input.required<string>();
  readonly totpCode = input.required<string>();
  readonly workspace = input.required<string>();
  readonly enabled = input.required<boolean>();
  readonly user = input.required<WorkspaceUser | null>();
  readonly registrationEnabled = input.required<boolean>();
  readonly member = input.required<InvitationDraft>();
  readonly registeringChanged = output<boolean>();
  readonly emailChanged = output<string>();
  readonly passwordChanged = output<string>();
  readonly totpCodeChanged = output<string>();
  readonly workspaceChanged = output<string>();
  readonly logoutRequested = output<void>();
  readonly submitRequested = output<void>();
  readonly memberRequested = output<void>();
}
