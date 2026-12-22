import { HttpClient } from '@angular/common/http';
import { DatePipe } from '@angular/common';
import { Component, inject, signal } from '@angular/core';
import { FormsModule } from '@angular/forms';
import { Router, RouterLink } from '@angular/router';

import { errorMessage } from '../core/api/errors';
import { AuthService } from '../core/auth/auth.service';
import { WorkspaceUser } from '../core/auth/auth.models';

interface SessionInfo {
  expires_at: number;
  current: boolean;
  mfa_authenticated: boolean;
}
@Component({
  selector: 'os-security',
  imports: [FormsModule, DatePipe, RouterLink],
  template: `
    <h1 class="text-xl font-semibold mb-2">Account security</h1>
    <p class="text-sm text-muted mb-5">
      Enroll an authenticator before accessing private data. Recovery never silently bypasses MFA.
    </p>
    @if (error()) {
      <p role="alert" class="card p-4 mb-4 text-red-600">{{ error() }}</p>
    }
    @if (message()) {
      <p role="status" class="card p-4 mb-4">{{ message() }}</p>
    }
    @if (auth.user(); as user) {
      <div class="card p-4 mb-5 text-sm">
        {{ user.email }} · Email {{ user.email_verified ? 'verified' : 'not verified' }} · MFA
        {{ user.mfa_enrolled ? 'enrolled' : 'not enrolled' }}
        <p>Database isolation: {{ auth.databaseIsolation() }}</p>
        @if (auth.databaseIsolation() === 'orm-only-sqlite') {
          <p>
            SQLite has no row-level security. Use the PostgreSQL deployment procedure before
            accepting confidential customer data.
          </p>
        }
      </div>
      @if (!user.mfa_enrolled) {
        <form class="card p-5 mb-5 space-y-3 max-w-xl" (ngSubmit)="setup()">
          <h2 class="font-semibold">Enroll authenticator</h2>
          <label class="block"
            >Current password<input
              class="input w-full"
              name="setupPassword"
              type="password"
              autocomplete="current-password"
              required
              [(ngModel)]="password"
          /></label>
          <button class="btn" [disabled]="busy()">Start MFA setup</button>
        </form>
        @if (secret()) {
          <form class="card p-5 mb-5 space-y-3 max-w-xl" (ngSubmit)="confirm()">
            <h2 class="font-semibold">Add this key to your authenticator</h2>
            <p class="text-sm text-muted">
              Choose time-based codes (TOTP). Setup expires after five minutes. Do not share this
              key.
            </p>
            <input
              class="input w-full font-mono"
              aria-label="Authenticator setup key"
              readonly
              [value]="secret()"
            />
            <label class="block"
              >Six-digit authenticator code<input
                class="input w-full"
                name="confirmCode"
                inputmode="numeric"
                autocomplete="one-time-code"
                pattern="[0-9]{6}"
                required
                [(ngModel)]="code"
            /></label>
            <button class="btn" [disabled]="busy()">Confirm MFA enrollment</button>
          </form>
        }
      } @else {
        <div class="card p-5 mb-5">
          <b>Authenticator protection is active.</b>
          <a class="underline" routerLink="/overview">Continue to workspace</a>
        </div>
      }
      @if (recoveryCodes().length) {
        <section class="card p-5 mb-5" aria-label="Recovery codes">
          <h2 class="font-semibold">Save these recovery codes now</h2>
          <p class="text-sm text-muted">
            Each code can be used once. They are not retrievable later. Store them in your password
            manager.
          </p>
          <pre class="mt-3">{{
            recoveryCodes().join(
              '
'
            )
          }}</pre>
          <button class="btn mt-3" (click)="recoveryCodes.set([])">
            I have saved my recovery codes
          </button>
        </section>
      }
      <form class="card p-5 mb-5 space-y-3 max-w-xl" (ngSubmit)="changePassword()">
        <h2 class="font-semibold">Change password</h2>
        <label class="block"
          >Existing password<input
            class="input w-full"
            name="oldPassword"
            type="password"
            autocomplete="current-password"
            required
            [(ngModel)]="oldPassword"
        /></label>
        <label class="block"
          >New password<input
            class="input w-full"
            name="newPassword"
            type="password"
            minlength="12"
            maxlength="256"
            autocomplete="new-password"
            required
            [(ngModel)]="newPassword"
        /></label>
        <label class="block"
          >Authenticator / recovery code<input
            class="input w-full"
            name="factor"
            autocomplete="one-time-code"
            maxlength="32"
            [(ngModel)]="factorCode"
        /></label>
        <button class="btn" [disabled]="busy()">Change password and revoke other sessions</button>
      </form>
      @if (user.mfa_enrolled) {
        <form class="card p-5 mb-5 space-y-3 max-w-xl" (ngSubmit)="disableMfa()">
          <h2 class="font-semibold">Replace an authenticator</h2>
          <p class="text-sm text-muted">
            Disabling MFA revokes all sessions. If MFA is required, private data stays locked until
            you enroll again.
          </p>
          <label class="block"
            >Password to disable MFA<input
              class="input w-full"
              name="disablePassword"
              type="password"
              required
              [(ngModel)]="disablePassword"
          /></label>
          <label class="block"
            >Code to disable MFA<input
              class="input w-full"
              name="disableCode"
              required
              maxlength="32"
              [(ngModel)]="disableCode"
          /></label>
          <button class="btn" [disabled]="busy()">Disable MFA and revoke sessions</button>
        </form>
      }
      <section class="card p-5 space-y-3">
        <h2 class="font-semibold">Active sessions</h2>
        @for (s of sessions(); track $index) {
          <p class="text-sm">
            {{ s.current ? 'This browser' : 'Other session' }} · expires
            {{ s.expires_at * 1000 | date: 'medium' }} · MFA
            {{ s.mfa_authenticated ? 'verified' : 'not verified' }}
          </p>
        }
        <button class="btn" (click)="revoke()" [disabled]="busy()">Sign out all sessions</button>
      </section>
    } @else {
      <a routerLink="/account" class="btn">Sign in</a>
    }
  `,
})
export class SecurityPage {
  readonly auth = inject(AuthService);
  private readonly http = inject(HttpClient);
  private readonly router = inject(Router);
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
          this.http.get<SessionInfo[]>('/api/auth/sessions').subscribe({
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
    this.http
      .post<{ secret: string }>('/api/auth/mfa/setup', { current_password: this.password })
      .subscribe({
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
    this.http
      .post<{ user: WorkspaceUser; recovery_codes: string[] }>('/api/auth/mfa/confirm', {
        code: this.code,
      })
      .subscribe({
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
    this.http.post(path, body).subscribe({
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
    this.http.post('/api/auth/sessions/revoke', {}).subscribe({
      next: () => {
        this.auth.user.set(null);
        void this.router.navigateByUrl('/account');
      },
      error: (e) => this.failed(e),
    });
  }
  failed(e: unknown) {
    this.busy.set(false);
    this.error.set(errorMessage(e));
  }
}
