import { Injectable, inject, signal } from '@angular/core';
import { errorMessage } from '../../../core/api/errors';
import { RecoveryApi } from '../data-access/recovery.api';
import { RecoveryCapability } from '../data-access/recovery.capability';
@Injectable()
export class RecoverState {
  private readonly capability = inject(RecoveryCapability);
  private readonly api = inject(RecoveryApi);
  readonly error = signal('');
  readonly message = signal('');
  readonly busy = signal(false);
  readonly complete = signal(false);
  token = '';
  action = '';
  email = '';
  password = '';
  code = '';
  constructor() {
    this.capability.capture(this);
  }
  request(kind: string) {
    this.busy.set(true);
    this.error.set('');
    this.api.request(kind, { email: this.email }).subscribe({
      next: (r) => {
        this.message.set(r.status);
        this.busy.set(false);
      },
      error: (e) => this.failed(e),
    });
  }
  finish() {
    this.busy.set(true);
    this.error.set('');
    const path =
      this.action === 'verify'
        ? 'verification/complete'
        : this.action === 'activate'
          ? 'activate'
          : 'recovery/complete';
    const body =
      this.action === 'verify'
        ? { token: this.token }
        : { token: this.token, new_password: this.password, totp_code: this.code || null };
    this.api.complete(path, body).subscribe({
      next: (r) => {
        this.message.set(r.status);
        this.token = '';
        this.password = '';
        this.code = '';
        this.complete.set(true);
        this.busy.set(false);
      },
      error: (e) => this.failed(e),
    });
  }
  failed(e: unknown) {
    this.error.set(errorMessage(e));
    this.busy.set(false);
  }
}
