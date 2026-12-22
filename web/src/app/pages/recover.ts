import { HttpClient } from '@angular/common/http';
import { Component, inject, signal } from '@angular/core';
import { FormsModule } from '@angular/forms';
import { RouterLink } from '@angular/router';

import { errorMessage } from '../core/api/errors';

@Component({
  selector: 'os-recover',
  imports: [FormsModule, RouterLink],
  template: `
    <div class="max-w-xl mx-auto">
      <h1 class="text-xl font-semibold mb-3">Account recovery and verification</h1>
      @if (error()) {
        <p role="alert" class="card p-4 mb-4 text-red-600">{{ error() }}</p>
      }
      @if (message()) {
        <p role="status" class="card p-4 mb-4">{{ message() }}</p>
      }
      @if (!complete()) {
        @if (token && action === 'verify') {
          <section class="card p-5">
            <p>Confirm that you own this email address. This link is single use.</p>
            <button class="btn mt-3" (click)="finish()" [disabled]="busy()">Verify my email</button>
          </section>
        } @else if (token && (action === 'reset' || action === 'activate')) {
          <form class="card p-5 space-y-4" (ngSubmit)="finish()">
            <h2 class="font-semibold">
              {{ action === 'activate' ? 'Activate workspace account' : 'Set a new password' }}
            </h2>
            <label class="block"
              >New password<input
                class="input w-full"
                name="newPassword"
                type="password"
                minlength="12"
                maxlength="256"
                required
                autocomplete="new-password"
                [(ngModel)]="password"
            /></label>
            <label class="block"
              >Authenticator / recovery code (if enrolled)<input
                class="input w-full"
                name="code"
                maxlength="32"
                autocomplete="one-time-code"
                [(ngModel)]="code"
            /></label>
            <p class="text-sm text-muted">
              Resetting a password does not disable MFA. A lost authenticator requires one of your
              saved recovery codes.
            </p>
            <button class="btn" [disabled]="busy()">Set password</button>
          </form>
        } @else {
          <form class="card p-5 space-y-4" (ngSubmit)="request('recovery')">
            <p class="text-sm text-muted">
              We send a short-lived, single-use link if your account is eligible. No password or
              secret is returned on this page.
            </p>
            <label class="block"
              >Email<input
                class="input w-full"
                name="email"
                type="email"
                required
                autocomplete="email"
                [(ngModel)]="email"
            /></label>
            <button class="btn" [disabled]="busy()">Send password recovery link</button>
            <button
              class="btn ml-2"
              type="button"
              (click)="request('verification')"
              [disabled]="busy() || !email"
            >
              Resend verification email
            </button>
          </form>
        }
      }
      <a class="btn mt-4" routerLink="/account">Back to sign in</a>
    </div>
  `,
})
export class RecoverPage {
  private readonly http = inject(HttpClient);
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
    const params = new URLSearchParams(location.hash.slice(1));
    this.token = params.get('token') ?? '';
    this.action = params.get('action') ?? '';
    if (this.token) history.replaceState(null, '', location.pathname);
  }
  request(kind: string) {
    this.busy.set(true);
    this.error.set('');
    this.http
      .post<{ status: string }>(`/api/auth/${kind}/request`, { email: this.email })
      .subscribe({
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
    this.http.post<{ status: string }>('/api/auth/' + path, body).subscribe({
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
