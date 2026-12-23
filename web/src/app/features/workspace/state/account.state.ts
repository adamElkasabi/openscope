import { Injectable, inject, signal } from '@angular/core';
import { errorMessage } from '../../../core/api/errors';
import { AccountApi } from '../data-access/account.api';
import { AuthService } from '../../../core/auth/auth.service';
import { WORKSPACE_NAVIGATION } from '../data-access/workspace.navigation';
import type { WorkspaceUser } from '../data-access/workspace.models';
@Injectable()
export class AccountState {
  readonly auth = inject(AuthService);
  private readonly api = inject(AccountApi);
  private readonly navigate = inject(WORKSPACE_NAVIGATION);
  readonly error = signal('');
  readonly message = signal('');
  readonly busy = signal(false);
  readonly members = signal<WorkspaceUser[]>([]);
  registering = false;
  email = '';
  password = '';
  totpCode = '';
  workspace = '';
  member = { email: '', password: '', role: 'member' };
  constructor() {
    this.auth
      .refresh()
      .subscribe({ next: () => this.loadMembers(), error: (e) => this.error.set(errorMessage(e)) });
  }
  loadMembers() {
    if (this.auth.user()?.role === 'admin')
      this.api.members().subscribe({
        next: (m) => this.members.set(m),
        error: (e) => this.error.set(errorMessage(e)),
      });
  }
  submit() {
    this.busy.set(true);
    this.error.set('');
    this.auth
      .login(
        {
          email: this.email,
          password: this.password,
          workspace: this.workspace,
          totp_code: this.totpCode,
        },
        this.registering,
      )
      .subscribe({
        next: (result) => {
          this.busy.set(false);
          this.password = '';
          this.totpCode = '';
          if ('verification_required' in result) {
            this.message.set('Check your email to verify the account before signing in.');
            return;
          }
          this.navigate('/overview');
        },
        error: (e) => {
          this.error.set(errorMessage(e));
          this.busy.set(false);
        },
      });
  }
  logout() {
    this.auth.logout().subscribe({
      next: () => this.members.set([]),
      error: (e) => this.error.set(errorMessage(e)),
    });
  }
  addMember() {
    this.busy.set(true);
    this.error.set('');
    this.api.invite({ email: this.member.email, role: this.member.role }).subscribe({
      next: () => {
        this.member = { email: '', password: '', role: 'member' };
        this.busy.set(false);
        this.message.set('Member added.');
        this.loadMembers();
      },
      error: (e) => {
        this.error.set(errorMessage(e));
        this.busy.set(false);
      },
    });
  }
}
