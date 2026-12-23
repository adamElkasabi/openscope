import { Component, input, output } from '@angular/core';
import { FormsModule } from '@angular/forms';
import { RouterLink } from '@angular/router';
import { DatePipe } from '@angular/common';
import type { WorkspaceUser, SessionInfo } from '../data-access/workspace.models';
@Component({
  selector: 'os-security-view',
  imports: [FormsModule, RouterLink, DatePipe],
  templateUrl: './security-view.html',
})
export class SecurityView {
  readonly error = input.required<string>();
  readonly message = input.required<string>();
  readonly busy = input.required<boolean>();
  readonly secret = input.required<string>();
  readonly recoveryCodes = input.required<string[]>();
  readonly sessions = input.required<SessionInfo[]>();
  readonly password = input.required<string>();
  readonly code = input.required<string>();
  readonly oldPassword = input.required<string>();
  readonly newPassword = input.required<string>();
  readonly factorCode = input.required<string>();
  readonly disablePassword = input.required<string>();
  readonly disableCode = input.required<string>();
  readonly user = input.required<WorkspaceUser | null>();
  readonly databaseIsolation = input.required<string>();
  readonly passwordChanged = output<string>();
  readonly codeChanged = output<string>();
  readonly oldPasswordChanged = output<string>();
  readonly newPasswordChanged = output<string>();
  readonly factorCodeChanged = output<string>();
  readonly disablePasswordChanged = output<string>();
  readonly disableCodeChanged = output<string>();
  readonly setupRequested = output<void>();
  readonly confirmRequested = output<void>();
  readonly passwordChangeRequested = output<void>();
  readonly mfaDisableRequested = output<void>();
  readonly revokeRequested = output<void>();
  readonly codesDismissed = output<void>();
}
