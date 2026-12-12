import { HttpClient } from '@angular/common/http';
import { Component, inject, signal } from '@angular/core';
import { FormsModule } from '@angular/forms';

import { errorMessage } from '../api/api.service';

interface Portal {
  supplier: string;
  reporting_year: number;
  status: string;
  feedback: string | null;
  submission: Submission | null;
}
interface Submission {
  scope1_tco2e: number | null;
  scope2_location_tco2e: number | null;
  scope2_market_tco2e: number | null;
  scope3_tco2e: number | null;
  methodology: string;
  evidence_url: string | null;
  contact_name: string;
  assured: boolean;
}
@Component({
  selector: 'os-supplier-portal',
  imports: [FormsModule],
  template: `
    <div class="max-w-2xl mx-auto">
      <p class="text-sm text-muted mb-2">OPENSCOPE · SUPPLIER DATA COLLECTION</p>
      <h1 class="text-2xl font-semibold mb-5">Share your emissions data</h1>
      @if (error()) {
        <p role="alert" class="card p-4 mb-4 text-red-600">{{ error() }}</p>
      }
      @if (portal(); as p) {
        <section class="card p-5 mb-5 space-y-2">
          <h2 class="font-semibold">{{ p.supplier }} · {{ p.reporting_year }}</h2>
          <p>Status: {{ p.status.replace('_', ' ') }}</p>
          @if (p.feedback) {
            <p>Reviewer feedback: {{ p.feedback }}</p>
          }
        </section>
        @if (p.status === 'submitted' || p.status === 'accepted') {
          <div role="status" class="card p-5">
            {{
              p.status === 'accepted'
                ? 'Your submission has been accepted.'
                : 'Thank you. Your data has been submitted for review.'
            }}
          </div>
        } @else {
          <form class="card p-5 space-y-4" (ngSubmit)="submit()">
            <p class="text-sm text-muted">
              Report annual gross emissions in tonnes of CO₂ equivalent. Leave optional values blank
              if unavailable; zero means measured zero.
            </p>
            <div class="grid gap-4 sm:grid-cols-2">
              <label
                >Scope 1 · tCO₂e<input
                  class="input w-full"
                  name="s1"
                  type="number"
                  min="0"
                  step="any"
                  required
                  [(ngModel)]="model.scope1_tco2e"
              /></label>
              <label
                >Scope 2 location-based · tCO₂e<input
                  class="input w-full"
                  name="s2"
                  type="number"
                  min="0"
                  step="any"
                  required
                  [(ngModel)]="model.scope2_location_tco2e"
              /></label>
              <label
                >Scope 2 market-based (optional)<input
                  class="input w-full"
                  name="s2m"
                  type="number"
                  min="0"
                  step="any"
                  [(ngModel)]="model.scope2_market_tco2e"
              /></label>
              <label
                >Scope 3 · tCO₂e (optional)<input
                  class="input w-full"
                  name="s3"
                  type="number"
                  min="0"
                  step="any"
                  [(ngModel)]="model.scope3_tco2e"
              /></label>
            </div>
            <label class="block"
              >Methodology and reporting boundary<textarea
                class="input w-full"
                name="methodology"
                rows="4"
                required
                minlength="10"
                maxlength="5000"
                [(ngModel)]="model.methodology"
              ></textarea>
            </label>
            <label class="block"
              >Evidence URL (optional, HTTPS)<input
                class="input w-full"
                name="evidence"
                type="url"
                pattern="https://.*"
                [(ngModel)]="evidence"
            /></label>
            <label class="block"
              >Your name<input
                class="input w-full"
                name="contact"
                required
                maxlength="200"
                [(ngModel)]="model.contact_name"
            /></label>
            <label class="flex gap-2"
              ><input name="assured" type="checkbox" [(ngModel)]="model.assured" />These figures
              have external assurance</label
            >
            <p class="text-xs text-muted">
              Only your requesting workspace can review this submission. Do not share this
              invitation link.
            </p>
            <button class="btn" [disabled]="busy()">
              {{ busy() ? 'Submitting…' : 'Submit emissions data' }}
            </button>
          </form>
        }
      }
    </div>
  `,
})
export class SupplierPortalPage {
  private readonly http = inject(HttpClient);
  private readonly token = new URLSearchParams(location.hash.slice(1)).get('token') ?? '';
  readonly portal = signal<Portal | null>(null);
  readonly error = signal('');
  readonly busy = signal(false);
  evidence = '';
  model: Submission = {
    scope1_tco2e: null,
    scope2_location_tco2e: null,
    scope2_market_tco2e: null,
    scope3_tco2e: null,
    methodology: '',
    evidence_url: null,
    contact_name: '',
    assured: false,
  };
  constructor() {
    this.refresh();
  }
  private headers() {
    return { Authorization: 'Bearer ' + this.token };
  }
  refresh() {
    if (!this.token) {
      this.error.set('Open the complete private invitation link supplied by your customer.');
      return;
    }
    this.http.get<Portal>('/api/supplier-portal/request', { headers: this.headers() }).subscribe({
      next: (p) => {
        this.portal.set(p);
        if (p.submission) {
          const s = p.submission;
          this.model = {
            scope1_tco2e: s.scope1_tco2e,
            scope2_location_tco2e: s.scope2_location_tco2e,
            scope2_market_tco2e: s.scope2_market_tco2e,
            scope3_tco2e: s.scope3_tco2e,
            methodology: s.methodology,
            evidence_url: s.evidence_url,
            contact_name: s.contact_name,
            assured: s.assured,
          };
          this.evidence = s.evidence_url ?? '';
        }
      },
      error: (e) => this.error.set(errorMessage(e)),
    });
  }
  submit() {
    this.busy.set(true);
    this.error.set('');
    this.http
      .post(
        '/api/supplier-portal/request',
        { ...this.model, evidence_url: this.evidence.trim() || null },
        { headers: this.headers() },
      )
      .subscribe({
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
