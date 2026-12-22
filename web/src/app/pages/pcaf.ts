import { HttpClient } from '@angular/common/http';
import { DecimalPipe, JsonPipe } from '@angular/common';
import { Component, inject, signal } from '@angular/core';
import { FormsModule } from '@angular/forms';

import { errorMessage } from '../core/api/errors';

interface Portfolio {
  schema_version?: number;
  name: string;
  reporting_year?: number;
  reporting_date?: string;
  currency: string;
  [key: string]: unknown;
}
interface Result {
  schema_version?: number;
  standard_edition?: string;
  total_financed_tco2e: number;
  weighted_data_quality_score: number | null;
  weighted_scope3_data_quality_score?: number | null;
  coverage?: number | null;
  scope3_coverage: number | null;
  financed_scope1_tco2e: number;
  financed_scope2_tco2e: number;
  financed_scope3_tco2e: number;
  calculation_complete?: boolean;
  basis: string;
  issues?: { code: string; exposure_id: string; detail: string }[];
  exclusions?: { id: string; outstanding_amount: number; reason: string }[];
  by_asset_class?: Record<string, unknown>;
  lines: {
    id: string;
    name: string;
    method?: string;
    data_quality_score?: number;
    scope3_data_quality_score?: number | null;
    attribution_factor: number | null;
    financed_scope1_tco2e: number;
    financed_scope2_tco2e: number;
    financed_scope3_tco2e: number | null;
    trace: string[];
    warnings: string[];
  }[];
}
interface Saved {
  id: number;
  data: Portfolio;
  result: Result;
}
interface Coverage {
  standard_edition: string;
  unsupported_asset_classes: string[];
  unsupported: string[];
}

@Component({
  selector: 'os-pcaf',
  imports: [FormsModule, DecimalPipe, JsonPipe],
  template: `
    <h1 class="text-xl font-semibold">PCAF financed emissions</h1>
    <p class="text-sm text-muted mb-5">Part A 2025 · versioned methods and financial controls</p>
    <div class="card p-4 mb-5 text-sm space-y-2">
      <p>
        Asset-specific templates cover seven asset classes. All examples are <b>synthetic</b>, not
        official factors or evidence. Replace every source and reconcile the full financial
        perimeter.
      </p>
      <p>
        Outstanding balances and sourced FX rates use the reporting date. Origination values keep
        their original date. Quality is derived from the selected method, not entered as a free
        score. This is not certification or complete-standard compliance.
      </p>
      @if (coverage(); as c) {
        <details>
          <summary>Methodology coverage and limitations</summary>
          <p class="mt-2">{{ c.standard_edition }}</p>
          <p>Unsupported asset classes: {{ c.unsupported_asset_classes.join(', ') }}</p>
          <p>Other unsupported methods: {{ c.unsupported.join('; ') }}</p>
          <p>
            Record unsupported positions as exclusions with balances and reasons; do not omit them.
          </p>
        </details>
      }
    </div>
    @if (error()) {
      <p role="alert" class="card p-4 mb-4 text-red-600 whitespace-pre-wrap">{{ error() }}</p>
    }
    <div class="card p-5 space-y-4">
      <div class="flex flex-wrap gap-3 items-end">
        <label class="grow"
          >Asset class / methodology template
          <select
            class="input w-full"
            aria-label="Asset class / methodology template"
            [(ngModel)]="selectedTemplate"
            name="template"
          >
            @for (key of templateNames(); track key) {
              <option [value]="key">{{ key }}</option>
            }
          </select>
        </label>
        <button type="button" class="btn" (click)="useTemplate()">Use synthetic template</button>
      </div>
      <p class="text-sm text-muted">
        The structured editor exposes all asset-specific fields, sources, valuation components,
        estimation inputs and exclusions. Monetary intensities state tCO₂e per currency unit;
        physical factors state kgCO₂e per declared unit. No guessed conversions or market data.
      </p>
      <label class="block"
        >Portfolio input JSON
        <textarea
          class="input w-full font-mono text-sm mt-2"
          rows="24"
          spellcheck="false"
          name="portfolio-json"
          [(ngModel)]="input"
          aria-describedby="pcaf-input-help"
        ></textarea>
      </label>
      <p id="pcaf-input-help" class="text-sm text-muted">
        Calculate validates without saving. Calculate & save stores an immutable input/result
        snapshot in this workspace. Historic legacy snapshots remain viewable but cannot be silently
        upgraded.
      </p>
      <div class="flex flex-wrap gap-3">
        <button type="button" class="btn" [disabled]="busy()" (click)="calculate(false)">
          Calculate
        </button>
        <button type="button" class="btn" [disabled]="busy()" (click)="calculate(true)">
          Calculate & save
        </button>
      </div>
    </div>
    @if (result(); as r) {
      <section class="card p-5 mt-6 space-y-4" aria-label="Financed emissions result">
        <h2 class="font-semibold">Portfolio results</h2>
        @if (r.schema_version !== 2) {
          <p role="status" class="text-amber-700">
            Legacy snapshot: supplied-emissions arithmetic only. Dates, currency controls and method
            evidence were not validated. Create a new version 2 portfolio; this snapshot is
            unchanged.
          </p>
        } @else {
          <p role="status">
            {{
              r.calculation_complete
                ? 'Supported calculations complete'
                : 'Coverage / review issues remain'
            }}
            · Not a filing-compliance determination
          </p>
          <p class="text-sm text-muted">{{ r.standard_edition }}</p>
        }
        <div class="grid gap-4 md:grid-cols-3">
          <p>
            <span class="text-muted text-sm">Financed emissions (known scopes)</span>
            <b class="block text-2xl">{{ r.total_financed_tco2e | number: '1.0-3' }} tCO₂e</b>
          </p>
          <p>
            <span class="text-muted text-sm">Scope 1/2 exposure-weighted quality</span>
            <b class="block text-2xl">{{
              r.weighted_data_quality_score === null
                ? 'N/A'
                : (r.weighted_data_quality_score | number: '1.2-2')
            }}</b>
          </p>
          <p>
            <span class="text-muted text-sm">Full-portfolio exposure coverage</span>
            <b class="block text-2xl">{{ percent(r.coverage) }}</b>
          </p>
          <p>Scope 3 exposure coverage: {{ percent(r.scope3_coverage) }}</p>
          <p>
            Separate Scope 3 quality:
            {{
              r.weighted_scope3_data_quality_score == null
                ? 'N/A'
                : (r.weighted_scope3_data_quality_score | number: '1.2-2')
            }}
          </p>
        </div>
        <p>
          Scope 1: {{ r.financed_scope1_tco2e | number }} · Scope 2:
          {{ r.financed_scope2_tco2e | number }} · Known Scope 3:
          {{ r.financed_scope3_tco2e | number }} tCO₂e
        </p>
        @for (issue of r.issues ?? []; track $index) {
          <p class="text-amber-700">
            {{ issue.exposure_id }} · {{ issue.code }}: {{ issue.detail }}
          </p>
        }
        @for (e of r.exclusions ?? []; track e.id) {
          <p>Excluded: {{ e.id }} · {{ e.outstanding_amount | number }} · {{ e.reason }}</p>
        }
        @for (line of r.lines; track line.id) {
          <details class="border-t border-line pt-3">
            <summary>
              {{ line.name }} · {{ line.method ?? 'legacy' }} · attribution
              {{
                line.attribution_factor === null
                  ? 'direct financed estimate'
                  : percent(line.attribution_factor)
              }}
            </summary>
            <p>
              Financed Scope 1 / 2 / 3: {{ line.financed_scope1_tco2e | number }} /
              {{ line.financed_scope2_tco2e | number }} /
              {{
                line.financed_scope3_tco2e === null
                  ? 'missing'
                  : (line.financed_scope3_tco2e | number)
              }}
              tCO₂e
            </p>
            @for (w of line.warnings; track w) {
              <p class="text-amber-700">{{ w }}</p>
            }
            @for (t of line.trace; track t) {
              <p class="text-sm text-muted">{{ t }}</p>
            }
          </details>
        }
        @if (r.by_asset_class) {
          <details>
            <summary>Asset-class totals, quality and coverage</summary>
            <pre class="whitespace-pre-wrap break-words text-xs mt-2">{{
              r.by_asset_class | json
            }}</pre>
          </details>
        }
        <p class="text-xs text-muted">{{ r.basis }}</p>
        <button class="btn" type="button" (click)="download()">
          Download input and result JSON
        </button>
      </section>
    }
    <section class="mt-6">
      <h2 class="font-semibold mb-3">Saved portfolios</h2>
      <div class="flex flex-wrap gap-3">
        @for (p of saved(); track p.id) {
          <button class="btn" (click)="load(p)">{{ p.data.name }} · {{ year(p.data) }}</button>
        } @empty {
          <p class="text-sm text-muted">No saved portfolios yet.</p>
        }
      </div>
    </section>
  `,
})
export class PcafPage {
  private readonly http = inject(HttpClient);
  readonly error = signal('');
  readonly busy = signal(false);
  readonly result = signal<Result | null>(null);
  readonly saved = signal<Saved[]>([]);
  readonly coverage = signal<Coverage | null>(null);
  readonly templateNames = signal<string[]>([]);
  private templates: Record<string, Portfolio> = {};
  private calculatedInput: Portfolio | null = null;
  selectedTemplate = 'business_loans_unlisted_equity/reported';
  input = '';

  constructor() {
    this.http
      .get<Coverage>('/api/pcaf/methodology')
      .subscribe({ next: (c) => this.coverage.set(c) });
    this.http.get<Record<string, Portfolio>>('/api/pcaf/templates').subscribe({
      next: (templates) => {
        this.templates = templates;
        this.templateNames.set(Object.keys(templates));
        this.useTemplate();
      },
      error: (e) => this.error.set(errorMessage(e)),
    });
    this.refresh();
  }
  percent(value: number | null | undefined) {
    return value == null
      ? 'N/A'
      : (value * 100).toLocaleString(undefined, { maximumFractionDigits: 2 }) + '%';
  }
  year(p: Portfolio) {
    return p.reporting_date?.slice(0, 4) ?? p.reporting_year;
  }
  useTemplate() {
    if (!this.templates[this.selectedTemplate]) return;
    this.input = JSON.stringify(this.templates[this.selectedTemplate], null, 2);
    this.error.set('');
    this.result.set(null);
    this.calculatedInput = null;
  }
  load(p: Saved) {
    this.input = JSON.stringify(p.data, null, 2);
    this.calculatedInput = structuredClone(p.data);
    this.result.set(p.result);
    this.error.set('');
  }
  refresh() {
    this.http.get<Saved[]>('/api/pcaf/portfolios').subscribe({
      next: (p) => this.saved.set(p),
      error: (e) => this.error.set(errorMessage(e)),
    });
  }
  calculate(save: boolean) {
    this.error.set('');
    let body: Portfolio;
    try {
      body = JSON.parse(this.input);
      if (body.schema_version !== 2)
        throw new Error(
          'Use an explicit schema_version 2 portfolio. Legacy snapshots are view-only here.',
        );
    } catch (e) {
      this.error.set(e instanceof Error ? e.message : 'Invalid portfolio JSON');
      return;
    }
    this.busy.set(true);
    // The displayed result remains tied to this exact submitted snapshot, not later editor changes.
    const snapshot = structuredClone(body);
    if (save)
      this.http.post<Saved>('/api/pcaf/portfolios', body).subscribe({
        next: (p) => {
          this.calculatedInput = snapshot;
          this.result.set(p.result);
          this.busy.set(false);
          this.refresh();
        },
        error: (e) => {
          this.busy.set(false);
          this.result.set(null);
          this.error.set(errorMessage(e));
        },
      });
    else
      this.http.post<Result>('/api/pcaf/calculate', body).subscribe({
        next: (r) => {
          this.calculatedInput = snapshot;
          this.result.set(r);
          this.busy.set(false);
        },
        error: (e) => {
          this.busy.set(false);
          this.result.set(null);
          this.error.set(errorMessage(e));
        },
      });
  }
  download() {
    if (!this.result() || !this.calculatedInput) return;
    const blob = new Blob(
      [JSON.stringify({ data: this.calculatedInput, result: this.result() }, null, 2)],
      { type: 'application/json' },
    );
    const url = URL.createObjectURL(blob);
    const link = document.createElement('a');
    link.href = url;
    link.download = 'pcaf-input-result.json';
    link.click();
    setTimeout(() => URL.revokeObjectURL(url), 1000);
  }
}
