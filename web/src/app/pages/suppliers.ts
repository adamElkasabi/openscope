import { HttpClient } from '@angular/common/http';
import { DatePipe, DecimalPipe, JsonPipe } from '@angular/common';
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
  version: number;
  current_submission_id: number | null;
  delivery_status: string;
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
interface Evidence {
  id: string;
  filename: string;
  status: string;
  sha256: string;
  size_bytes: number;
}
interface History {
  id: number;
  kind: string;
  actor: string;
  occurred_at: string;
  data: Record<string, unknown>;
}
interface Preview {
  preview_token: string;
  allocated_tco2e: number;
  removed_tco2e: number;
  delta_tco2e: number;
  warnings: string[];
}
interface Applied {
  inventory_id: number;
  incorporation_event_id: number;
}

@Component({
  selector: 'os-suppliers',
  imports: [FormsModule, DatePipe, DecimalPipe, JsonPipe],
  template: `
    <h1 class="text-xl font-semibold">Supplier engagement</h1>
    <p class="text-sm text-muted mb-5">
      Private evidence · invitation delivery · immutable review history · explicit inventory
      allocation
    </p>
    @if (error()) {
      <p role="alert" class="card p-4 mb-4 text-red-600 whitespace-pre-wrap">{{ error() }}</p>
    }
    @if (notice()) {
      <p role="status" class="card p-4 mb-4">{{ notice() }}</p>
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
        <label
          >Invitation delivery<select
            class="input w-full"
            name="delivery"
            [(ngModel)]="model.delivery"
          >
            <option value="manual">Manual private link</option>
            <option value="email">Queue invitation email</option>
          </select></label
        >
      </div>
      <button class="btn" [disabled]="busy()">Create invitation</button>
      <p class="text-xs text-muted">
        Manual mode sends no email. Email mode requires configured HTTPS, encryption and SMTP; a
        scheduled outbox worker delivers it. Resending rotates the capability and invalidates old
        links.
      </p>
    </form>
    @if (link()) {
      <section class="card p-5 mb-5 space-y-2" aria-label="Supplier invitation">
        <h2 class="font-semibold">Private invitation link — copy now</h2>
        <p class="text-sm text-muted">
          Shown once. Anyone holding this capability can submit for this request; never post it
          publicly.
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
        <article class="card p-5 space-y-3" [attr.aria-label]="'Supplier request ' + r.supplier">
          <div class="flex justify-between gap-3">
            <h2 class="font-semibold">{{ r.supplier }}</h2>
            <span class="text-sm">{{ r.status.replace('_', ' ') }}</span>
          </div>
          <p class="text-sm text-muted">
            {{ r.email }} · {{ r.reporting_year }} · Expires
            {{ r.expires_at * 1000 | date: 'mediumDate' }} · Delivery: {{ r.delivery_status }}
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
              Contact: {{ s.contact_name }} · Assurance is supplier-reported, not automatically
              verified.
            </p>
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
                (click)="review(r, 'accepted')"
              >
                Accept data
              </button>
              <button
                class="btn"
                [disabled]="busy() || !notes[r.id]"
                (click)="review(r, 'changes_requested')"
              >
                Request changes
              </button>
            </div>
          }
          <div class="flex flex-wrap gap-2">
            <button class="btn" (click)="inspect(r)">Evidence & history</button>
            @if (r.status === 'accepted') {
              <button class="btn" (click)="allocate(r)">Prepare inventory allocation</button>
            }
            @if (r.status !== 'revoked') {
              <button class="btn" [disabled]="busy()" (click)="redeliver(r.id)">
                Rotate link & queue email
              </button>
              <button class="btn" [disabled]="busy()" (click)="revoke(r.id)">Revoke link</button>
            }
          </div>
        </article>
      } @empty {
        <p class="text-muted">No supplier requests yet.</p>
      }
    </div>
    @if (selected(); as r) {
      <section class="card p-5 mt-5 space-y-4" aria-label="Supplier evidence and history">
        <h2 class="font-semibold">{{ r.supplier }} · evidence and immutable history</h2>
        @for (f of files(); track f.id) {
          <p class="text-sm break-all">
            {{ f.filename }} · {{ f.status }} · SHA-256 {{ f.sha256 }}
            @if (f.status === 'clean') {
              <button class="btn" (click)="download(r.id, f)">Download {{ f.filename }}</button>
            }
          </p>
        }
        @for (e of history(); track e.id) {
          <details class="border-t border-line pt-2">
            <summary>
              #{{ e.id }} · {{ e.kind }} · {{ e.actor }} · {{ e.occurred_at | date: 'medium' }}
            </summary>
            <pre class="text-xs whitespace-pre-wrap break-words mt-2">{{ e.data | json }}</pre>
            @if (e.kind === 'inventory.incorporated') {
              <button class="btn" (click)="prepareReverse(e)">
                Prepare reversal of #{{ e.id }}
              </button>
            }
          </details>
        }
      </section>
    }
    @if (allocationRequest(); as r) {
      <section class="card p-5 mt-5 space-y-4" aria-label="Inventory incorporation">
        <h2 class="font-semibold">Reviewed allocation · {{ r.supplier }}</h2>
        <p class="text-sm">
          Choose the inventory ID and record customer share, goods boundary, upstream treatment and
          approval. Replace only explicitly selected estimates for this supplier/category.
          Company-level allocation is not a product footprint. Matching calendar-year period, GWP
          basis and scanned-clean evidence are required.
        </p>
        <details>
          <summary>Available inventory IDs</summary>
          <pre class="text-xs whitespace-pre-wrap break-words">{{ inventories() | json }}</pre>
        </details>
        <label class="block"
          >Allocation input JSON<textarea
            class="input w-full font-mono text-sm"
            rows="17"
            [(ngModel)]="allocationText"
            name="allocation-json"
          ></textarea>
        </label>
        <button class="btn" [disabled]="busy()" (click)="previewAllocation()">
          Preview inventory change
        </button>
        @if (preview(); as p) {
          <div role="region" class="space-y-2" aria-label="Incorporation preview">
            <p>
              Allocated: {{ p.allocated_tco2e | number }} tCO₂e · Replaced:
              {{ p.removed_tco2e | number }} · Delta: {{ p.delta_tco2e | number }} tCO₂e
            </p>
            @for (w of p.warnings; track w) {
              <p class="text-sm text-amber-700">{{ w }}</p>
            }
            <button
              class="btn"
              [disabled]="busy() || allocationText !== previewInput"
              (click)="applyAllocation()"
            >
              Apply reviewed preview
            </button>
          </div>
        }
        <p class="text-xs text-muted">
          Apply creates a new inventory snapshot. The original remains unchanged. Active allocations
          cannot be imported twice. Later reversals create another snapshot and restore replaced
          estimates while retaining the audit trail.
        </p>
      </section>
    }
    @if (reverseText) {
      <section class="card p-5 mt-5 space-y-4" aria-label="Inventory reversal">
        <h2 class="font-semibold">Reverse an active incorporation</h2>
        <p class="text-sm">
          Use the latest inventory lineage head and an active incorporation event. Supply a reviewed
          reason.
        </p>
        <label
          >Reversal input JSON<textarea
            class="input w-full font-mono text-sm"
            rows="6"
            name="reverse-json"
            [(ngModel)]="reverseText"
          ></textarea>
        </label>
        <button class="btn" [disabled]="busy()" (click)="reverse()">
          Create reversal snapshot
        </button>
      </section>
    }
    <p class="text-xs text-muted mt-5">
      Acceptance alone never changes inventory totals. Documents remain private and quarantined
      until scanning. Review/history cannot be edited through the application.
    </p>
  `,
})
export class SuppliersPage {
  private readonly http = inject(HttpClient);
  readonly requests = signal<SupplierRequest[]>([]);
  readonly link = signal('');
  readonly error = signal('');
  readonly notice = signal('');
  readonly busy = signal(false);
  readonly selected = signal<SupplierRequest | null>(null);
  readonly files = signal<Evidence[]>([]);
  readonly history = signal<History[]>([]);
  readonly allocationRequest = signal<SupplierRequest | null>(null);
  readonly preview = signal<Preview | null>(null);
  readonly inventories = signal<{ id: number; name: string; reporting_year: number }[]>([]);
  notes: Record<number, string> = {};
  allocationText = '';
  previewInput = '';
  reverseText = '';
  private reverseRequestId: number | null = null;
  model = {
    supplier: '',
    email: '',
    reporting_year: 2025,
    expires_in_days: 30,
    delivery: 'manual',
  };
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
  review(r: SupplierRequest, decision: string) {
    this.mutate(`/api/supplier-requests/${r.id}/review`, {
      decision,
      note: this.notes[r.id],
      submission_id: r.current_submission_id,
      expected_version: r.version,
    });
  }
  revoke(id: number) {
    this.mutate(`/api/supplier-requests/${id}/revoke`, {});
  }
  redeliver(id: number) {
    this.error.set('');
    this.busy.set(true);
    this.http
      .post<{ portal_path: string }>(`/api/supplier-requests/${id}/delivery`, {
        delivery: 'email',
        expires_in_days: 30,
      })
      .subscribe({
        next: (r) => {
          this.link.set(location.origin + r.portal_path);
          this.notice.set(
            'New invitation queued; old link invalidated. Run the outbox worker for delivery.',
          );
          this.busy.set(false);
          this.refresh();
        },
        error: (e) => {
          this.busy.set(false);
          this.error.set(errorMessage(e));
        },
      });
  }
  inspect(r: SupplierRequest) {
    this.selected.set(r);
    this.files.set([]);
    this.history.set([]);
    this.http
      .get<Evidence[]>(`/api/supplier-requests/${r.id}/evidence`)
      .subscribe({ next: (f) => this.files.set(f), error: (e) => this.error.set(errorMessage(e)) });
    this.http.get<History[]>(`/api/supplier-requests/${r.id}/history`).subscribe({
      next: (h) => this.history.set(h),
      error: (e) => this.error.set(errorMessage(e)),
    });
  }
  download(id: number, f: Evidence) {
    this.http
      .get(`/api/supplier-requests/${id}/evidence/${f.id}/download`, { responseType: 'blob' })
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
  allocate(r: SupplierRequest) {
    this.allocationRequest.set(r);
    this.preview.set(null);
    this.error.set('');
    this.http
      .get<{ id: number; name: string; reporting_year: number }[]>('/api/inventories')
      .subscribe({
        next: (list) => {
          this.inventories.set(list);
          this.allocationText = JSON.stringify(
            {
              inventory_id: list.find((i) => i.reporting_year === r.reporting_year)?.id ?? 0,
              submission_id: r.current_submission_id,
              category: 1,
              allocation_share: 0.1,
              allocation_basis: '',
              goods_boundary: '',
              period_start: r.reporting_year + '-01-01',
              period_end: r.reporting_year + '-12-31',
              scope2_basis: 'location_based',
              include_supplier_scope3: false,
              upstream_boundary_note: '',
              replace_activity_ids: [],
              approval_note: '',
            },
            null,
            2,
          );
        },
        error: (e) => this.error.set(errorMessage(e)),
      });
  }
  previewAllocation() {
    const r = this.allocationRequest();
    if (!r) return;
    let body: object;
    try {
      body = JSON.parse(this.allocationText);
    } catch {
      this.error.set('Invalid allocation JSON');
      return;
    }
    const input = this.allocationText;
    this.preview.set(null);
    this.error.set('');
    this.busy.set(true);
    this.http
      .post<Preview>(`/api/supplier-requests/${r.id}/incorporation/preview`, body)
      .subscribe({
        next: (p) => {
          this.previewInput = input;
          this.preview.set(p);
          this.busy.set(false);
        },
        error: (e) => {
          this.busy.set(false);
          this.error.set(errorMessage(e));
        },
      });
  }
  applyAllocation() {
    const r = this.allocationRequest(),
      p = this.preview();
    if (!r || !p || this.allocationText !== this.previewInput) return;
    this.busy.set(true);
    this.error.set('');
    this.http
      .post<Applied>(`/api/supplier-requests/${r.id}/incorporation`, {
        ...JSON.parse(this.previewInput),
        preview_token: p.preview_token,
      })
      .subscribe({
        next: (a) => {
          this.busy.set(false);
          this.preview.set(null);
          this.notice.set(
            'Created inventory snapshot #' +
              a.inventory_id +
              '; original unchanged. Incorporation event #' +
              a.incorporation_event_id +
              '.',
          );
          this.reverseRequestId = r.id;
          this.reverseText = JSON.stringify(
            {
              inventory_id: a.inventory_id,
              incorporation_event_id: a.incorporation_event_id,
              reason: '',
            },
            null,
            2,
          );
          this.inspect(r);
          this.refresh();
        },
        error: (e) => {
          this.busy.set(false);
          this.error.set(errorMessage(e));
        },
      });
  }
  prepareReverse(e: History) {
    const r = this.selected();
    if (!r) return;
    this.reverseRequestId = r.id;
    this.reverseText = JSON.stringify(
      { inventory_id: e.data['result_inventory_id'], incorporation_event_id: e.id, reason: '' },
      null,
      2,
    );
  }
  reverse() {
    if (!this.reverseRequestId) return;
    let body: object;
    try {
      body = JSON.parse(this.reverseText);
    } catch {
      this.error.set('Invalid reversal JSON');
      return;
    }
    this.busy.set(true);
    this.error.set('');
    this.http
      .post<{ inventory_id: number }>(
        `/api/supplier-requests/${this.reverseRequestId}/incorporation/reverse`,
        body,
      )
      .subscribe({
        next: (r) => {
          this.busy.set(false);
          this.notice.set(
            'Created reversal inventory snapshot #' +
              r.inventory_id +
              '. Prior snapshots retained.',
          );
          this.reverseText = '';
          this.refresh();
          if (this.selected()) this.inspect(this.selected()!);
        },
        error: (e) => {
          this.busy.set(false);
          this.error.set(errorMessage(e));
        },
      });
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
