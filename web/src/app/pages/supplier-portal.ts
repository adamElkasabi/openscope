import { HttpClient } from '@angular/common/http';
import { Component, inject, signal } from '@angular/core';
import { FormsModule } from '@angular/forms';
import { errorMessage } from '../api/api.service';

interface Evidence {
  id: string;
  filename: string;
  status: string;
  sha256: string;
  size_bytes: number;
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
  period_start: string;
  period_end: string;
  boundary_description: string;
  reported_gwp_set: string;
  evidence_ids: string[];
}
interface Portal {
  supplier: string;
  reporting_year: number;
  status: string;
  feedback: string | null;
  submission: Submission | null;
  evidence: Evidence[];
}

@Component({
  selector: 'os-supplier-portal',
  imports: [FormsModule],
  template: `
    <div class="max-w-2xl mx-auto">
      <p class="text-sm text-muted mb-2">OPENSCOPE · PRIVATE SUPPLIER EVIDENCE</p>
      <h1 class="text-2xl font-semibold mb-5">Share your emissions data</h1>
      @if (error()) {
        <p role="alert" class="card p-4 mb-4 text-red-600">{{ error() }}</p>
      }
      @if (notice()) {
        <p role="status" class="card p-4 mb-4">{{ notice() }}</p>
      }
      @if (portal(); as p) {
        <section class="card p-5 mb-5 space-y-2">
          <h2 class="font-semibold">{{ p.supplier }} · {{ p.reporting_year }}</h2>
          <p>Status: {{ p.status.replace('_', ' ') }}</p>
          @if (p.feedback) {
            <p>Reviewer feedback: {{ p.feedback }}</p>
          }
          <p class="text-xs text-muted">
            The link is kept in memory, not browser storage. Reopen the original invitation after
            reloading this page.
          </p>
        </section>
        <section class="card p-5 mb-5 space-y-3" aria-label="Supplier evidence files">
          <h2 class="font-semibold">Evidence documents</h2>
          <p class="text-sm text-muted">
            PDF or UTF-8 text only · 5 MiB/file · 10 files / 25 MiB/request. Uploads are encrypted
            and quarantined. Only scanned-clean documents can be downloaded or attached. A clean
            scan is not assurance of the document's accounting claims.
          </p>
          @if (editable()) {
            <label class="block"
              >Upload evidence document<input
                type="file"
                class="input w-full"
                accept=".pdf,.txt,application/pdf,text/plain"
                [disabled]="busy()"
                (change)="upload($event)"
            /></label>
          }
          <button type="button" class="btn" [disabled]="busy()" (click)="refresh()">
            Refresh scan status
          </button>
          @for (f of p.evidence; track f.id) {
            <div class="border-t border-line pt-3 text-sm space-y-2">
              <p>
                <b>{{ f.filename }}</b> · {{ f.status }} · {{ f.size_bytes }} bytes
              </p>
              <p class="text-xs break-all">SHA-256: {{ f.sha256 }}</p>
              @if (editable() && f.status === 'clean') {
                <label
                  ><input
                    type="checkbox"
                    [checked]="model.evidence_ids.includes(f.id)"
                    (change)="attach(f.id, $any($event.target).checked)"
                  />
                  Attach {{ f.filename }}</label
                >
              }
              @if (f.status === 'clean') {
                <button type="button" class="btn" (click)="download(f)">
                  Download {{ f.filename }}
                </button>
              }
              @if (editable() && f.status !== 'withdrawn') {
                <button type="button" class="btn" [disabled]="busy()" (click)="withdraw(f)">
                  Withdraw {{ f.filename }}
                </button>
              }
            </div>
          } @empty {
            <p class="text-sm text-muted">No evidence uploaded.</p>
          }
        </section>
        @if (!editable()) {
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
              Annual gross tCO₂e, no offsets or avoided emissions. Blank optional values mean
              missing; zero means measured zero. Uploaded documents must complete scanning before
              attachment. Acceptance does not automatically change a customer inventory.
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
                >Scope 2 market-based · tCO₂e (optional)<input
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
              <label
                >Period start<input
                  class="input w-full"
                  type="date"
                  name="start"
                  required
                  [(ngModel)]="model.period_start"
              /></label>
              <label
                >Period end<input
                  class="input w-full"
                  type="date"
                  name="end"
                  required
                  [(ngModel)]="model.period_end"
              /></label>
              <label
                >Reported GWP basis<select
                  class="input w-full"
                  name="gwp"
                  [(ngModel)]="model.reported_gwp_set"
                >
                  <option>AR6</option>
                  <option>AR5</option>
                </select></label
              >
            </div>
            <label class="block"
              >Methodology and reporting boundary<textarea
                class="input w-full"
                name="methodology"
                required
                minlength="10"
                maxlength="5000"
                [(ngModel)]="model.methodology"
              ></textarea>
            </label>
            <label class="block"
              >Organizational / operational boundary<textarea
                class="input w-full"
                name="boundary"
                required
                maxlength="2000"
                [(ngModel)]="model.boundary_description"
              ></textarea>
            </label>
            <label class="block"
              >Evidence URL (optional HTTPS reference)<input
                class="input w-full"
                type="url"
                name="url"
                [(ngModel)]="evidenceUrl"
            /></label>
            <label class="block"
              >Your name<input
                class="input w-full"
                name="contact"
                required
                maxlength="200"
                [(ngModel)]="model.contact_name"
            /></label>
            <label class="block"
              ><input type="checkbox" name="assured" [(ngModel)]="model.assured" /> Supplier reports
              external assurance (reviewer must verify evidence)</label
            >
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
  readonly notice = signal('');
  readonly busy = signal(false);
  evidenceUrl = '';
  model: Submission = {
    scope1_tco2e: null,
    scope2_location_tco2e: null,
    scope2_market_tco2e: null,
    scope3_tco2e: null,
    methodology: '',
    evidence_url: null,
    contact_name: '',
    assured: false,
    period_start: '',
    period_end: '',
    boundary_description: '',
    reported_gwp_set: 'AR6',
    evidence_ids: [],
  };
  private initialized = false;
  constructor() {
    if (this.token) history.replaceState(history.state, '', location.pathname + location.search);
    this.refresh();
  }
  private headers() {
    return { Authorization: 'Bearer ' + this.token };
  }
  editable() {
    return ['invited', 'changes_requested'].includes(this.portal()?.status ?? '');
  }
  refresh() {
    if (!this.token) {
      this.error.set('Open the complete private invitation link supplied by your customer.');
      return;
    }
    this.http.get<Portal>('/api/supplier-portal/request', { headers: this.headers() }).subscribe({
      next: (p) => {
        this.portal.set(p);
        if (!this.initialized) {
          this.model.period_start = p.reporting_year + '-01-01';
          this.model.period_end = p.reporting_year + '-12-31';
          if (p.submission) {
            for (const key of Object.keys(this.model) as (keyof Submission)[]) {
              const value = p.submission[key];
              if (value !== null && value !== undefined)
                Object.assign(this.model, { [key]: value });
            }
            this.evidenceUrl = p.submission.evidence_url ?? '';
          }
          this.initialized = true;
        }
      },
      error: (e) => this.error.set(errorMessage(e)),
    });
  }
  attach(id: string, checked: boolean) {
    this.model.evidence_ids = checked
      ? [...new Set([...this.model.evidence_ids, id])]
      : this.model.evidence_ids.filter((x) => x !== id);
  }
  upload(event: Event) {
    const input = event.target as HTMLInputElement;
    const file = input.files?.[0];
    if (!file) return;
    const data = new FormData();
    data.append('file', file);
    this.busy.set(true);
    this.error.set('');
    this.http.post('/api/supplier-portal/evidence', data, { headers: this.headers() }).subscribe({
      next: () => {
        this.busy.set(false);
        input.value = '';
        this.notice.set(
          'Evidence quarantined. Ask your customer to run the scan worker, then refresh scan status.',
        );
        this.refresh();
      },
      error: (e) => {
        this.busy.set(false);
        input.value = '';
        this.error.set(errorMessage(e));
      },
    });
  }
  withdraw(f: Evidence) {
    this.http
      .post(`/api/supplier-portal/evidence/${f.id}/withdraw`, {}, { headers: this.headers() })
      .subscribe({
        next: () => {
          this.attach(f.id, false);
          this.refresh();
        },
        error: (e) => this.error.set(errorMessage(e)),
      });
  }
  download(f: Evidence) {
    this.http
      .get(`/api/supplier-portal/evidence/${f.id}/download`, {
        headers: this.headers(),
        responseType: 'blob',
      })
      .subscribe({
        next: (blob) => {
          const url = URL.createObjectURL(blob);
          const a = document.createElement('a');
          a.href = url;
          a.download = f.filename;
          a.click();
          setTimeout(() => URL.revokeObjectURL(url), 1000);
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
        { ...this.model, evidence_url: this.evidenceUrl.trim() || null },
        { headers: this.headers() },
      )
      .subscribe({
        next: () => {
          this.busy.set(false);
          this.notice.set('');
          this.refresh();
        },
        error: (e) => {
          this.busy.set(false);
          this.error.set(errorMessage(e));
        },
      });
  }
}
