import { InventoryApi } from '../features/inventories/data-access/inventory.api';
import { HttpClient } from '@angular/common/http';
import { Component, inject, signal } from '@angular/core';
import { FormsModule } from '@angular/forms';
import { InventorySummary } from '../features/inventories/data-access/inventory.models';
import { errorMessage } from '../core/api/errors';

interface Tagging {
  taxonomy: string;
  taxonomy_id: string;
  mapping_version: string;
  mapped: {
    key: string;
    concept: string;
    dimensions: Record<string, string>;
    source_unit: string;
    export_unit: string;
    scale: string;
    populated_periods: string[];
  }[];
  unmapped_details: { key: string; reason: string }[];
  missing_data: string[];
  coverage: {
    source_rows: number;
    mapped_rows: number;
    populated_mapped_rows: number;
    denominator: string;
  };
  limitations: string[];
}
interface Validation {
  valid: boolean;
  scope: string;
  errors: string[];
  warnings: string[];
  xml_sha256: string | null;
  coverage: Tagging;
}
interface Catalog {
  supported: { id: string; label: string }[];
  unsupported: { id: string; reason: string }[];
  supported_intensity_currencies: string[];
}

@Component({
  selector: 'os-tagging',
  imports: [FormsModule],
  template: `
    <h1 class="text-xl font-semibold">ESRS XBRL tagging</h1>
    <p class="text-sm text-muted mb-5">
      Version-controlled E1-5 / E1-6 inventory facts · partial voluntary export, not filing
      compliance
    </p>
    @if (error()) {
      <p role="alert" class="card p-4 mb-4 text-red-600">{{ error() }}</p>
    }
    <form class="card p-5 space-y-4" (ngSubmit)="validate()">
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
          >Taxonomy version<select
            class="input w-full"
            name="taxonomy"
            [(ngModel)]="taxonomyId"
            (ngModelChange)="refresh()"
          >
            @for (t of catalog()?.supported ?? []; track t.id) {
              <option [value]="t.id">{{ t.label }}</option>
            }
          </select></label
        >
        <label
          >Entity identifier<input
            class="input w-full"
            name="identifier"
            required
            maxlength="200"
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
            (ngModelChange)="refresh()"
          >
            <option [ngValue]="null">None</option>
            @for (i of inventories(); track i.id) {
              <option [ngValue]="i.id">{{ i.name }}</option>
            }
          </select></label
        >
        <label
          >Base inventory (optional)<select
            class="input w-full"
            name="base"
            [(ngModel)]="baseId"
            (ngModelChange)="refresh()"
          >
            <option [ngValue]="null">None</option>
            @for (i of inventories(); track i.id) {
              <option [ngValue]="i.id">{{ i.name }}</option>
            }
          </select></label
        >
        <label
          >Current net revenue (optional)<input
            class="input w-full"
            name="revenue"
            type="number"
            min="0.01"
            step="any"
            [(ngModel)]="netRevenue"
            (ngModelChange)="refresh()"
        /></label>
        <label
          >Revenue currency<select
            class="input w-full"
            name="currency"
            [(ngModel)]="currency"
            (ngModelChange)="refresh()"
          >
            <option value="">Not supplied</option>
            @for (c of catalog()?.supported_intensity_currencies ?? []; track c) {
              <option [value]="c">{{ c }}</option>
            }
          </select></label
        >
        <label
          >Scope 1 ETS share (%) (optional)<input
            class="input w-full"
            name="ets"
            type="number"
            min="0"
            max="100"
            step="any"
            [(ngModel)]="etsPercent"
            (ngModelChange)="refresh()"
        /></label>
      </div>
      <p class="text-sm text-muted">
        Calendar-year duration contexts only. Select the legally applicable taxonomy yourself;
        reporting year does not automatically select a version. Intensity is exported per currency
        unit (display values per million are rescaled). Base-year facts have an explicit baseline
        dimension.
      </p>
      @for (t of catalog()?.unsupported ?? []; track t.id) {
        <p class="text-xs text-muted">Unsupported: {{ t.id }} — {{ t.reason }}</p>
      }
      <div class="flex flex-wrap gap-3">
        <button class="btn" [disabled]="!inventoryId || busy()">Validate supported subset</button>
        <button type="button" class="btn" [disabled]="!canDownload()" (click)="download(false)">
          Download XBRL instance
        </button>
        <button type="button" class="btn" [disabled]="!canDownload()" (click)="download(true)">
          Download XBRL evidence bundle
        </button>
      </div>
    </form>
    @if (validation(); as v) {
      <section role="region" aria-label="XBRL validation result" class="card p-5 mt-5 space-y-3">
        <h2 class="font-semibold">
          {{ v.valid ? 'Supported-subset checks passed' : 'Export blocked' }}
        </h2>
        @if (!isCurrent()) {
          <p role="status">Inputs changed. Validate again before download.</p>
        }
        <p class="text-sm">
          Scope: {{ v.scope }}. Independent Arelle/DTS/UTR checks are not run in this request. Full
          ESRS formula completeness and filing compliance are not established.
        </p>
        @for (e of v.errors; track e) {
          <p role="alert" class="text-red-600">{{ e }}</p>
        }
        @for (w of v.warnings; track w) {
          <p class="text-sm text-amber-700">{{ w }}</p>
        }
        @if (v.xml_sha256) {
          <p class="text-xs break-all">Instance SHA-256: {{ v.xml_sha256 }}</p>
        }
      </section>
    }
    @if (report(); as r) {
      <section role="region" aria-label="XBRL tagging coverage" class="card p-5 mt-5 space-y-3">
        <h2 class="font-semibold">Tagging coverage</h2>
        <p class="text-xs break-all">{{ r.taxonomy }} · {{ r.mapping_version }}</p>
        <p>
          {{ r.coverage.populated_mapped_rows }} populated mapped rows /
          {{ r.coverage.source_rows }} source rows; {{ r.coverage.mapped_rows }} rows have a
          reviewed mapping.
        </p>
        <p class="text-sm text-muted">
          {{ r.coverage.denominator }}. This is not an ESRS compliance percentage.
        </p>
        @for (m of r.mapped; track m.key) {
          <details class="border-t border-line pt-2">
            <summary class="text-sm break-all">
              <b>{{ m.key }}</b> → {{ m.concept }}
            </summary>
            <p class="text-xs">
              {{ m.source_unit }} → {{ m.export_unit }} · Scale {{ m.scale }} · Populated:
              {{ m.populated_periods.join(', ') || 'none' }}
            </p>
            @for (axis of dimensionKeys(m.dimensions); track axis) {
              <p class="text-xs break-all">{{ axis }}: {{ m.dimensions[axis] }}</p>
            }
          </details>
        }
        <details>
          <summary>Not tagged ({{ r.unmapped_details.length }} rows)</summary>
          @for (u of r.unmapped_details; track u.key) {
            <p class="text-sm">
              <b>{{ u.key }}</b>: {{ u.reason }}
            </p>
          }
        </details>
        <p class="text-sm">
          Mapped but missing source data: {{ r.missing_data.join(', ') || 'none' }}
        </p>
        @for (l of r.limitations; track l) {
          <p class="text-xs text-muted">{{ l }}</p>
        }
      </section>
    }
  `,
})
export class TaggingPage {
  private readonly inventoryApi = inject(InventoryApi);
  private readonly http = inject(HttpClient);
  readonly inventories = signal<InventorySummary[]>([]);
  readonly catalog = signal<Catalog | null>(null);
  readonly report = signal<Tagging | null>(null);
  readonly validation = signal<Validation | null>(null);
  readonly error = signal('');
  readonly busy = signal(false);
  inventoryId: number | null = null;
  priorId: number | null = null;
  baseId: number | null = null;
  taxonomyId = 'esrs-set1-2024';
  identifier = '';
  scheme = 'https://standards.iso.org/iso/17442';
  netRevenue: number | null = null;
  currency = '';
  etsPercent: number | null = null;
  private validatedInput = '';
  private coverageSequence = 0;
  constructor() {
    this.inventoryApi.inventories().subscribe({
      next: (i) => this.inventories.set(i),
      error: (e) => this.error.set(errorMessage(e)),
    });
    this.http.get<Catalog>('/api/xbrl/taxonomies').subscribe({
      next: (c) => this.catalog.set(c),
      error: (e) => this.error.set(errorMessage(e)),
    });
  }
  dimensionKeys(value: Record<string, string>) {
    return Object.keys(value);
  }
  params(): Record<string, string> {
    const p: Record<string, string> = {
      taxonomy_id: this.taxonomyId,
      entity_identifier: this.identifier,
      entity_scheme: this.scheme,
    };
    if (this.priorId) p['prior_id'] = String(this.priorId);
    if (this.baseId) p['base_id'] = String(this.baseId);
    if (this.netRevenue !== null) p['net_revenue'] = String(this.netRevenue);
    if (this.currency) p['revenue_currency'] = this.currency;
    if (this.etsPercent !== null) p['ets_share'] = String(this.etsPercent / 100);
    return p;
  }
  private fingerprint() {
    return JSON.stringify([this.inventoryId, this.params()]);
  }
  isCurrent() {
    return this.validatedInput === this.fingerprint();
  }
  canDownload() {
    return this.validation()?.valid && this.isCurrent() && !this.busy();
  }
  refresh() {
    const sequence = ++this.coverageSequence;
    this.report.set(null);
    this.validation.set(null);
    this.error.set('');
    if (!this.inventoryId) return;
    this.http
      .get<Tagging>(`/api/inventories/${this.inventoryId}/disclosure/tagging`, {
        params: this.params(),
      })
      .subscribe({
        next: (r) => {
          if (sequence === this.coverageSequence) this.report.set(r);
        },
        error: (e) => {
          if (sequence === this.coverageSequence) this.error.set(errorMessage(e));
        },
      });
  }
  validate() {
    if (!this.inventoryId) return;
    const key = this.fingerprint();
    this.error.set('');
    this.validation.set(null);
    this.busy.set(true);
    this.http
      .get<Validation>(`/api/inventories/${this.inventoryId}/disclosure/xbrl/validation`, {
        params: this.params(),
      })
      .subscribe({
        next: (v) => {
          this.busy.set(false);
          if (key !== this.fingerprint()) return;
          this.validatedInput = key;
          this.validation.set(v);
          this.report.set(v.coverage);
        },
        error: (e) => {
          this.busy.set(false);
          if (key === this.fingerprint()) this.error.set(errorMessage(e));
        },
      });
  }
  download(bundle: boolean) {
    if (!this.canDownload()) return;
    this.busy.set(true);
    this.error.set('');
    this.http
      .get(`/api/inventories/${this.inventoryId}/disclosure/xbrl${bundle ? '/bundle' : ''}`, {
        params: this.params(),
        responseType: 'blob',
      })
      .subscribe({
        next: (blob) => {
          const url = URL.createObjectURL(blob);
          const a = document.createElement('a');
          a.href = url;
          a.download = 'openscope-esrs.' + (bundle ? 'zip' : 'xbrl');
          a.click();
          setTimeout(() => URL.revokeObjectURL(url), 1000);
          this.busy.set(false);
        },
        error: async (e) => {
          this.busy.set(false);
          this.validation.set(null);
          if (e.error instanceof Blob) {
            try {
              this.error.set(JSON.parse(await e.error.text()).detail);
            } catch {
              this.error.set('XBRL export failed');
            }
          } else this.error.set(errorMessage(e));
        },
      });
  }
}
