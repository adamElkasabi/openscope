import { HttpClient } from '@angular/common/http';
import { Component, inject, signal } from '@angular/core';
import { FormsModule } from '@angular/forms';

import { ApiService, InventorySummary, errorMessage } from '../api/api.service';

interface Tagging {
  taxonomy: string;
  mapped: { key: string; concept: string }[];
  unmapped: string[];
  limitations: string[];
}
@Component({
  selector: 'os-tagging',
  imports: [FormsModule],
  template: `
    <h1 class="text-xl font-semibold">ESRS XBRL tagging</h1>
    <p class="text-sm text-muted mb-5">
      Version-pinned EFRAG Set 1 2024 · partial E1-6 numeric export
    </p>
    @if (error()) {
      <p role="alert" class="card p-4 mb-4 text-red-600">{{ error() }}</p>
    }
    <form class="card p-5 space-y-4" (ngSubmit)="download()">
      <div class="grid gap-4 md:grid-cols-3">
        <label
          >Inventory<select
            class="input w-full"
            name="inventory"
            required
            [(ngModel)]="inventoryId"
            (ngModelChange)="refresh()"
          >
            <option [ngValue]="null">Select inventory</option>
            @for (i of inventories(); track i.id) {
              <option [ngValue]="i.id">{{ i.name }}</option>
            }
          </select></label
        >
        <label
          >Entity identifier<input
            class="input w-full"
            name="identifier"
            required
            maxlength="200"
            placeholder="LEI or other legal entity ID"
            [(ngModel)]="identifier"
        /></label>
        <label
          >Identifier scheme<input
            class="input w-full"
            name="scheme"
            type="url"
            required
            [(ngModel)]="scheme"
        /></label>
        <label
          >Prior inventory (optional)<select
            class="input w-full"
            name="prior"
            [(ngModel)]="priorId"
          >
            <option [ngValue]="null">None</option>
            @for (i of inventories(); track i.id) {
              <option [ngValue]="i.id">{{ i.name }}</option>
            }
          </select></label
        >
      </div>
      <p class="text-sm text-muted">
        Exports use calendar-year duration contexts and tonnes CO₂e. A reporting year is required.
        Review inventory readiness in Disclosure before using the facts.
      </p>
      <button class="btn" [disabled]="!inventoryId || busy()">Download XBRL instance</button>
    </form>
    @if (report(); as r) {
      <section class="card p-5 mt-5 space-y-3">
        <h2 class="font-semibold">Tagging coverage</h2>
        <p class="text-xs text-muted break-all">{{ r.taxonomy }}</p>
        @for (m of r.mapped; track m.key) {
          <p class="text-sm break-all">
            <b>{{ m.key }}</b> → {{ m.concept }}
          </p>
        }
        <details>
          <summary>Not tagged ({{ r.unmapped.length }} rows)</summary>
          <p class="text-sm text-muted break-words">{{ r.unmapped.join(', ') }}</p>
        </details>
        @for (l of r.limitations; track l) {
          <p class="text-sm text-muted">{{ l }}</p>
        }
      </section>
    }
  `,
})
export class TaggingPage {
  private readonly api = inject(ApiService);
  private readonly http = inject(HttpClient);
  readonly inventories = signal<InventorySummary[]>([]);
  readonly report = signal<Tagging | null>(null);
  readonly error = signal('');
  readonly busy = signal(false);
  inventoryId: number | null = null;
  priorId: number | null = null;
  identifier = '';
  scheme = 'https://standards.iso.org/iso/17442';
  constructor() {
    this.api.inventories().subscribe({
      next: (i) => this.inventories.set(i),
      error: (e) => this.error.set(errorMessage(e)),
    });
  }
  refresh() {
    this.report.set(null);
    this.error.set('');
    if (this.inventoryId)
      this.http.get<Tagging>(`/api/inventories/${this.inventoryId}/disclosure/tagging`).subscribe({
        next: (r) => this.report.set(r),
        error: (e) => this.error.set(errorMessage(e)),
      });
  }
  download() {
    this.busy.set(true);
    this.error.set('');
    const params: Record<string, string> = {
      entity_identifier: this.identifier,
      entity_scheme: this.scheme,
    };
    if (this.priorId) params['prior_id'] = String(this.priorId);
    this.http
      .get(`/api/inventories/${this.inventoryId}/disclosure/xbrl`, { params, responseType: 'blob' })
      .subscribe({
        next: (blob) => {
          const url = URL.createObjectURL(blob);
          const a = document.createElement('a');
          a.href = url;
          a.download = 'openscope-esrs.xbrl';
          a.click();
          setTimeout(() => URL.revokeObjectURL(url), 1000);
          this.busy.set(false);
        },
        error: async (e) => {
          if (e.error instanceof Blob) {
            try {
              this.error.set(JSON.parse(await e.error.text()).detail);
            } catch {
              this.error.set('XBRL export failed');
            }
          } else this.error.set(errorMessage(e));
          this.busy.set(false);
        },
      });
  }
}
