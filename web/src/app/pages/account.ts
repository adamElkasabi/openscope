import { HttpClient } from '@angular/common/http';
import { Component, inject, signal } from '@angular/core';
import { FormsModule } from '@angular/forms';
import { Router } from '@angular/router';

import { errorMessage } from '../api/api.service';
import { AuthService, WorkspaceUser } from '../core/auth.service';

@Component({
  selector: 'os-account',
  imports: [FormsModule],
  template: `
    <h1 class="text-xl font-semibold mb-2">Workspace account</h1>
    <p class="text-muted mb-5">
      Private workspaces keep inventories, portfolios and supplier data separate.
    </p>
    @if (error()) {
      <p role="alert" class="card p-4 mb-4 text-red-600">{{ error() }}</p>
    }
    @if (!auth.enabled()) {
      <div class="card p-5">
        Authentication is disabled on this server. All data is shared. Set OPENSCOPE_AUTH_ENABLED=1
        on a private deployment to enable workspace accounts.
      </div>
    } @else if (auth.user(); as user) {
      <section class="card p-5 mb-5 space-y-3">
        <h2 class="font-semibold">{{ user.workspace }}</h2>
        <p>{{ user.email }} · {{ user.role }}</p>
        <button class="btn" (click)="logout()">Sign out</button>
      </section>
      @if (user.role === 'admin') {
        <form class="card p-5 space-y-3 max-w-xl" (ngSubmit)="addMember()">
          <h2 class="font-semibold">Add workspace member</h2>
          <p class="text-sm text-muted">
            Share the initial password securely. Email delivery and password reset are not
            configured.
          </p>
          <label class="block"
            >Member email<input
              class="input w-full"
              name="memberEmail"
              type="email"
              required
              [(ngModel)]="member.email"
          /></label>
          <label class="block"
            >Initial password<input
              class="input w-full"
              name="memberPassword"
              type="password"
              minlength="12"
              maxlength="256"
              required
              [(ngModel)]="member.password"
              autocomplete="new-password"
          /></label>
          <label class="block"
            >Role<select class="input w-full" name="role" [(ngModel)]="member.role">
              <option value="member">Member</option>
              <option value="viewer">Viewer (read only)</option>
              <option value="admin">Administrator</option>
            </select></label
          >
          <button class="btn" [disabled]="busy()">Add member</button>
          @if (message()) {
            <p role="status">{{ message() }}</p>
          }
          <ul class="text-sm">
            @for (m of members(); track m.id) {
              <li>{{ m.email }} · {{ m.role }}</li>
            }
          </ul>
        </form>
      }
    } @else {
      <form class="card p-5 space-y-4 max-w-lg" (ngSubmit)="submit()">
        <h2 class="font-semibold">{{ registering ? 'Create a workspace' : 'Sign in' }}</h2>
        @if (registering) {
          <label class="block"
            >Workspace name<input
              class="input w-full"
              name="workspace"
              required
              maxlength="200"
              [(ngModel)]="workspace"
          /></label>
        }
        <label class="block"
          >Email<input
            class="input w-full"
            name="email"
            type="email"
            autocomplete="username"
            required
            [(ngModel)]="email"
        /></label>
        <label class="block"
          >Password<input
            class="input w-full"
            name="password"
            type="password"
            minlength="12"
            maxlength="256"
            autocomplete="current-password"
            required
            [(ngModel)]="password"
        /></label>
        <p class="text-xs text-muted">
          Use at least 12 characters. Sessions expire after 12 hours.
        </p>
        <button class="btn" [disabled]="busy()">
          {{ busy() ? 'Please wait…' : registering ? 'Create workspace' : 'Sign in' }}
        </button>
        <button class="btn ml-2" type="button" (click)="registering = !registering">
          {{ registering ? 'Use existing account' : 'New workspace' }}
        </button>
      </form>
    }
  `,
})
export class AccountPage {
  readonly auth = inject(AuthService);
  private readonly http = inject(HttpClient);
  private readonly router = inject(Router);
  readonly error = signal('');
  readonly message = signal('');
  readonly busy = signal(false);
  readonly members = signal<WorkspaceUser[]>([]);
  registering = false;
  email = '';
  password = '';
  workspace = '';
  member = { email: '', password: '', role: 'member' };
  constructor() {
    this.auth
      .refresh()
      .subscribe({ next: () => this.loadMembers(), error: (e) => this.error.set(errorMessage(e)) });
  }
  loadMembers() {
    if (this.auth.user()?.role === 'admin')
      this.http.get<WorkspaceUser[]>('/api/auth/members').subscribe({
        next: (m) => this.members.set(m),
        error: (e) => this.error.set(errorMessage(e)),
      });
  }
  submit() {
    this.busy.set(true);
    this.error.set('');
    this.auth
      .login(
        { email: this.email, password: this.password, workspace: this.workspace },
        this.registering,
      )
      .subscribe({
        next: () => {
          this.busy.set(false);
          this.password = '';
          void this.router.navigateByUrl('/overview');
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
    this.http.post('/api/auth/members', this.member).subscribe({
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
