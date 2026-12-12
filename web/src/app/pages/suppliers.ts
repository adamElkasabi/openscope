import { HttpClient } from '@angular/common/http';
import { DatePipe, DecimalPipe } from '@angular/common';
import { Component, inject, signal } from '@angular/core';
import { FormsModule } from '@angular/forms';

import { errorMessage } from '../api/api.service';

interface SupplierRequest {
  id: number;
  supplier: string;
  email: string;
  reporting_year: number;
  expires_at: number;
  status: string;
  submission: {
    scope1_tco2e: number;
    scope2_location_tco2e: number;
    scope3_tco2e: number | null;
    methodology: string;
    contact_name: string;
    evidence_url: string | null;
    assured: boolean;
  } | null;
  review: { reviewer: string; note: string } | null;
}
@Component({
  selector: 'os-suppliers',
  imports: [FormsModule, DatePipe, DecimalPipe],
  template: `
    <h1 class="text-xl font-semibold">Supplier engagement</h1>
    <p class="text-sm text-muted mb-5">
      Collect primary emissions data, request improvements and record a review.
    </p>
    @if (error()) {
      <p role="alert" class="card p-4 mb-4 text-red-600">{{ error() }}</p>
    }
    <form class="card p-5 space-y-4 mb-5" (ngSubmit)="invite()">
      <h2 class="font-semibold">Invite a supplier</h2>
      <div class="grid gap-4 md:grid-cols-4">
        <label
          >Supplier name<input
            class="input w-full"
            name="supplier"
            required
            maxlength="200"
            [(ngModel)]="model.supplier"
        /></label>
        <label
          >Contact email<input
            class="input w-full"
            name="email"
            type="email"
            required
            [(ngModel)]="model.email"
        /></label>
        <label
          >Reporting year<input
            class="input w-full"
            name="year"
            type="number"
            required
            [(ngModel)]="model.reporting_year"
        /></label>
        <label
          >Link validity (days)<input
            class="input w-full"
            name="expiry"
            type="number"
            min="1"
            max="90"
            required
            [(ngModel)]="model.expires_in_days"
        /></label>
      </div>
      <button class="btn" [disabled]="busy()">Create invitation</button>
      <p class="text-xs text-muted">
        No email is sent automatically. Copy and send the private link through your trusted channel.
      </p>
    </form>
    @if (link()) {
      <section class="card p-5 mb-5 space-y-2" aria-label="Supplier invitation">
        <h2 class="font-semibold">Private invitation link — copy now</h2>
        <p class="text-sm text-muted">
          Anyone with this link can submit for this request. It is shown only once.
        </p>
        <input
          class="input w-full"
          aria-label="Private invitation link"
          readonly
          [value]="link()"
          (click)="$any($event.target).select()"
        />
        <button class="btn" (click)="link.set('')">Dismiss link</button>
      </section>
    }
    <div class="grid gap-4 lg:grid-cols-2">
      @for (r of requests(); track r.id) {
        <article class="card p-5 space-y-3">
          <div class="flex justify-between gap-3">
            <h2 class="font-semibold">{{ r.supplier }}</h2>
            <span class="text-sm rounded bg-accent-soft px-2">{{
              r.status.replace('_', ' ')
            }}</span>
          </div>
          <p class="text-sm text-muted">
            {{ r.email }} · {{ r.reporting_year }} · Expires
            {{ r.expires_at * 1000 | date: 'mediumDate' }}
          </p>
          @if (r.submission; as s) {
            <p>
              Scope 1: <b>{{ s.scope1_tco2e | number }}</b> · Scope 2 location:
              <b>{{ s.scope2_location_tco2e | number }}</b> tCO₂e
            </p>
            <p>
              Scope 3: {{ s.scope3_tco2e === null ? 'Not supplied' : (s.scope3_tco2e | number) }}
            </p>
            <p class="text-sm">{{ s.methodology }}</p>
            <p class="text-xs text-muted">
              Contact: {{ s.contact_name }} · Supplier reports
              {{ s.assured ? 'external assurance' : 'no external assurance' }}
            </p>
            @if (s.evidence_url) {
              <a
                class="underline text-sm"
                [href]="s.evidence_url"
                target="_blank"
                rel="noopener noreferrer"
                >Evidence reference</a
              >
            }
          }
          @if (r.review; as review) {
            <p class="text-sm border-t border-line pt-2">
              {{ review.reviewer }}: {{ review.note }}
            </p>
          }
          @if (r.status === 'submitted') {
            <label class="block text-sm"
              >Review note<textarea
                class="input w-full"
                [name]="'note' + r.id"
                [(ngModel)]="notes[r.id]"
                maxlength="2000"
              ></textarea>
            </label>
            <div class="flex flex-wrap gap-2">
              <button
                class="btn"
                [disabled]="busy() || !notes[r.id]"
                (click)="review(r.id, 'accepted')"
              >
                Accept data</button
              ><button
                class="btn"
                [disabled]="busy() || !notes[r.id]"
                (click)="review(r.id, 'changes_requested')"
              >
                Request changes
              </button>
            </div>
          }
          @if (r.status !== 'revoked') {
            <button class="btn text-sm" [disabled]="busy()" (click)="revoke(r.id)">
              Revoke link
            </button>
          }
        </article>
      } @empty {
        <p class="text-muted">No supplier requests yet. Create an invitation to get started.</p>
      }
    </div>
    <p class="text-xs text-muted mt-5">
      Accepted submissions remain evidence records. They do not automatically overwrite calculated
      inventory totals or receive a better quality score.
    </p>
  `,
})
export class SuppliersPage {
  private readonly http = inject(HttpClient);
  readonly requests = signal<SupplierRequest[]>([]);
  readonly link = signal('');
  readonly error = signal('');
  readonly busy = signal(false);
  notes: Record<number, string> = {};
  model = { supplier: '', email: '', reporting_year: 2025, expires_in_days: 30 };
  constructor() {
    this.refresh();
  }
  refresh() {
    this.http.get<SupplierRequest[]>('/api/supplier-requests').subscribe({
      next: (r) => this.requests.set(r),
      error: (e) => this.error.set(errorMessage(e)),
    });
  }
  invite() {
    this.busy.set(true);
    this.error.set('');
    this.link.set('');
    this.http.post<{ portal_path: string }>('/api/supplier-requests', this.model).subscribe({
      next: (r) => {
        this.link.set(location.origin + r.portal_path);
        this.busy.set(false);
        this.refresh();
      },
      error: (e) => {
        this.busy.set(false);
        this.error.set(errorMessage(e));
      },
    });
  }
  review(id: number, decision: string) {
    this.mutate(`/api/supplier-requests/${id}/review`, { decision, note: this.notes[id] });
  }
  revoke(id: number) {
    this.mutate(`/api/supplier-requests/${id}/revoke`, {});
  }
  mutate(path: string, body: object) {
    this.busy.set(true);
    this.error.set('');
    this.http.post(path, body).subscribe({
      next: () => {
        this.busy.set(false);
        this.refresh();
      },
      error: (e) => {
        this.busy.set(false);
        this.error.set(errorMessage(e));
      },
    });
  }
}
