import { Injectable, inject, signal } from '@angular/core';
import { errorMessage } from '../../../core/api/errors';
import { SecurityApi } from '../data-access/security.api';
import { AuthService } from '../../../core/auth/auth.service';
import { WORKSPACE_NAVIGATION } from '../data-access/workspace.navigation';
import type { SessionInfo } from '../data-access/workspace.models';
@Injectable()
export class SecurityState {
  readonly auth = inject(AuthService);
  private readonly api = inject(SecurityApi);
  private readonly navigate = inject(WORKSPACE_NAVIGATION);
  readonly error = signal('');
  readonly message = signal('');
  readonly busy = signal(false);
  readonly secret = signal('');
  readonly recoveryCodes = signal<string[]>([]);
  readonly sessions = signal<SessionInfo[]>([]);
  password = '';
  code = '';
  oldPassword = '';
  newPassword = '';
  factorCode = '';
  disablePassword = '';
  disableCode = '';
  constructor() {
    this.refresh();
  }
  refresh() {
    this.auth.refresh().subscribe({
      next: (s) => {
        if (s.user)
          this.api.sessions().subscribe({
            next: (rows) => this.sessions.set(rows),
            error: (e) => this.error.set(errorMessage(e)),
          });
      },
      error: (e) => this.error.set(errorMessage(e)),
    });
  }
  setup() {
    this.busy.set(true);
    this.error.set('');
    this.api.setup({ current_password: this.password }).subscribe({
      next: (s) => {
        this.secret.set(s.secret);
        this.password = '';
        this.busy.set(false);
      },
      error: (e) => this.failed(e),
    });
  }
  confirm() {
    this.busy.set(true);
    this.error.set('');
    this.api.confirm({ code: this.code }).subscribe({
      next: (r) => {
        this.secret.set('');
        this.code = '';
        this.recoveryCodes.set(r.recovery_codes);
        this.busy.set(false);
        this.message.set('MFA enrollment complete.');
        this.refresh();
      },
      error: (e) => this.failed(e),
    });
  }
  changePassword() {
    this.mutate(
      '/api/auth/password',
      {
        current_password: this.oldPassword,
        new_password: this.newPassword,
        totp_code: this.factorCode || null,
      },
      'Password changed; other sessions revoked.',
    );
  }
  disableMfa() {
    this.mutate(
      '/api/auth/mfa/disable',
      { current_password: this.disablePassword, totp_code: this.disableCode },
      'MFA disabled. Enroll again before using confidential data.',
    );
  }
  mutate(path: string, body: object, message: string) {
    this.busy.set(true);
    this.error.set('');
    this.api.mutate(path, body).subscribe({
      next: () => {
        this.oldPassword = '';
        this.newPassword = '';
        this.factorCode = '';
        this.disablePassword = '';
        this.disableCode = '';
        this.recoveryCodes.set([]);
        this.busy.set(false);
        this.message.set(message);
        this.refresh();
      },
      error: (e) => this.failed(e),
    });
  }
  revoke() {
    this.api.revoke().subscribe({
      next: () => {
        this.auth.user.set(null);
        this.navigate('/account');
      },
      error: (e) => this.failed(e),
    });
  }
  failed(e: unknown) {
    this.busy.set(false);
    this.error.set(errorMessage(e));
  }
}
