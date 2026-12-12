import { HttpClient } from '@angular/common/http';
import { DecimalPipe } from '@angular/common';
import { Component, inject, signal } from '@angular/core';
import { FormsModule } from '@angular/forms';

import { errorMessage } from '../api/api.service';

interface Exposure {
  id: string;
  name: string;
  asset_class: string;
  outstanding_amount: number;
  denominator_type: string;
  denominator_amount: number;
  scope1_tco2e: number;
  scope2_tco2e: number;
  scope3_tco2e: number | null;
  data_quality_score: number;
  emissions_year: number;
  source: string;
}
interface Portfolio {
  name: string;
  reporting_year: number;
  currency: string;
  exposures: Exposure[];
}
interface Result {
  total_financed_tco2e: number;
  weighted_data_quality_score: number | null;
  scope3_coverage: number | null;
  financed_scope1_tco2e: number;
  financed_scope2_tco2e: number;
  financed_scope3_tco2e: number;
  basis: string;
  lines: {
    id: string;
    name: string;
    attribution_factor: number;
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

@Component({
  selector: 'os-pcaf',
  imports: [FormsModule, DecimalPipe],
  template: `
    <h1 class="text-xl font-semibold">PCAF financed emissions</h1>
    <p class="text-sm text-muted mb-5">
      Part A attribution · Scope 3 Category 15 · seven supported asset classes
    </p>
    <div class="card p-4 mb-5 text-sm">
      Supply emissions in <b>tCO₂e</b>. Monetary values must use the same currency and valuation
      date. Quality scores are user-assessed (1 best, 5 weakest). This is an attribution calculator,
      not PCAF certification.
    </div>
    @if (error()) {
      <p role="alert" class="card p-4 mb-4 text-red-600">{{ error() }}</p>
    }
    <form class="space-y-4" (ngSubmit)="calculate(false)">
      <div class="card p-5 grid gap-4 md:grid-cols-3">
        <label
          >Portfolio name<input
            class="input w-full"
            name="name"
            required
            maxlength="200"
            [(ngModel)]="model.name"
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
          >Currency<input
            class="input w-full"
            name="currency"
            pattern="[A-Z]{3}"
            required
            [(ngModel)]="model.currency"
        /></label>
      </div>
      @for (e of model.exposures; track e.id; let i = $index) {
        <fieldset class="card p-5 space-y-4">
          <legend class="font-semibold px-2">Exposure {{ i + 1 }}</legend>
          <div class="grid gap-4 md:grid-cols-3">
            <label
              >Borrower / asset<input
                class="input w-full"
                [name]="'borrower' + i"
                required
                [(ngModel)]="e.name"
            /></label>
            <label
              >Asset class<select
                class="input w-full"
                [name]="'class' + i"
                [(ngModel)]="e.asset_class"
                (ngModelChange)="changeClass(e)"
              >
                @for (c of classes; track c.key) {
                  <option [value]="c.key">{{ c.label }}</option>
                }
              </select></label
            >
            <label
              >Outstanding amount<input
                class="input w-full"
                [name]="'amount' + i"
                type="number"
                min="0"
                step="any"
                required
                [(ngModel)]="e.outstanding_amount"
            /></label>
            <label
              >{{ denominatorLabel(e)
              }}<input
                class="input w-full"
                [name]="'denom' + i"
                type="number"
                min="0.000001"
                step="any"
                required
                [(ngModel)]="e.denominator_amount"
            /></label>
            <label
              >Scope 1 · tCO₂e<input
                class="input w-full"
                [name]="'s1' + i"
                type="number"
                min="0"
                step="any"
                required
                [(ngModel)]="e.scope1_tco2e"
            /></label>
            <label
              >Scope 2 · tCO₂e<input
                class="input w-full"
                [name]="'s2' + i"
                type="number"
                min="0"
                step="any"
                required
                [(ngModel)]="e.scope2_tco2e"
            /></label>
            <label
              >Scope 3 · tCO₂e (optional)<input
                class="input w-full"
                [name]="'s3' + i"
                type="number"
                min="0"
                step="any"
                [(ngModel)]="e.scope3_tco2e"
            /></label>
            <label
              >Data quality score<select
                class="input w-full"
                [name]="'dq' + i"
                [(ngModel)]="e.data_quality_score"
              >
                @for (q of [1, 2, 3, 4, 5]; track q) {
                  <option [ngValue]="q">{{ q }}</option>
                }
              </select></label
            >
            <label
              >Emissions year<input
                class="input w-full"
                [name]="'eyear' + i"
                type="number"
                required
                [(ngModel)]="e.emissions_year"
            /></label>
          </div>
          <label class="block"
            >Source / evidence reference<input
              class="input w-full"
              [name]="'source' + i"
              required
              maxlength="2000"
              [(ngModel)]="e.source"
          /></label>
          @if (model.exposures.length > 1) {
            <button type="button" class="btn" (click)="remove(i)">Remove exposure</button>
          }
        </fieldset>
      }
      <div class="flex flex-wrap gap-3">
        <button type="button" class="btn" (click)="add()">Add exposure</button>
        <button class="btn" [disabled]="busy()">Calculate</button>
        <button type="button" class="btn" [disabled]="busy()" (click)="calculate(true)">
          Calculate & save
        </button>
      </div>
    </form>
    @if (result(); as r) {
      <section class="card p-5 mt-6 space-y-4" aria-label="Financed emissions result">
        <h2 class="font-semibold">Portfolio results</h2>
        <div class="grid gap-4 md:grid-cols-3">
          <p>
            <span class="text-muted text-sm">Financed emissions (known scopes)</span
            ><b class="block text-2xl">{{ r.total_financed_tco2e | number: '1.0-3' }} tCO₂e</b>
          </p>
          <p>
            <span class="text-muted text-sm">Exposure-weighted quality</span
            ><b class="block text-2xl">{{
              r.weighted_data_quality_score === null
                ? 'N/A'
                : (r.weighted_data_quality_score | number: '1.2-2')
            }}</b>
          </p>
          <p>
            <span class="text-muted text-sm">Scope 3 exposure coverage</span
            ><b class="block text-2xl">{{
              r.scope3_coverage === null ? 'N/A' : (r.scope3_coverage * 100 | number: '1.0-1') + '%'
            }}</b>
          </p>
        </div>
        <p>
          Scope 1: {{ r.financed_scope1_tco2e | number }} · Scope 2:
          {{ r.financed_scope2_tco2e | number }} · Known Scope 3:
          {{ r.financed_scope3_tco2e | number }} tCO₂e
        </p>
        @for (line of r.lines; track line.id) {
          <details class="border-t border-line pt-3">
            <summary>
              {{ line.name }} · attribution {{ line.attribution_factor * 100 | number: '1.0-2' }}%
            </summary>
            @for (w of line.warnings; track w) {
              <p class="text-amber-700">{{ w }}</p>
            }
            @for (t of line.trace; track t) {
              <p class="text-sm text-muted">{{ t }}</p>
            }
          </details>
        }
        <p class="text-xs text-muted">{{ r.basis }}</p>
      </section>
    }
    <section class="mt-6">
      <h2 class="font-semibold mb-3">Saved portfolios</h2>
      <div class="flex flex-wrap gap-3">
        @for (p of saved(); track p.id) {
          <button class="btn" (click)="load(p)">
            {{ p.data.name }} · {{ p.data.reporting_year }}
          </button>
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
  readonly classes = [
    {
      key: 'listed_equity_corporate_bonds',
      label: 'Listed equity & corporate bonds',
      denominator: 'evic',
      title: 'EVIC (including cash)',
    },
    {
      key: 'business_loans_unlisted_equity',
      label: 'Business loans & unlisted equity',
      denominator: 'total_equity_plus_debt',
      title: 'Total equity + debt',
    },
    {
      key: 'project_finance',
      label: 'Project finance',
      denominator: 'project_equity_plus_debt',
      title: 'Project equity + debt',
    },
    {
      key: 'commercial_real_estate',
      label: 'Commercial real estate',
      denominator: 'property_value_at_origination',
      title: 'Property value at origination',
    },
    {
      key: 'mortgages',
      label: 'Mortgages',
      denominator: 'property_value_at_origination',
      title: 'Property value at origination',
    },
    {
      key: 'motor_vehicle_loans',
      label: 'Motor vehicle loans',
      denominator: 'vehicle_value_at_origination',
      title: 'Vehicle value at origination',
    },
    {
      key: 'sovereign_debt',
      label: 'Sovereign debt',
      denominator: 'ppp_adjusted_gdp',
      title: 'PPP-adjusted GDP',
    },
  ];
  model: Portfolio = {
    name: 'Example portfolio',
    reporting_year: 2025,
    currency: 'EUR',
    exposures: [],
  };
  constructor() {
    this.add();
    this.refresh();
  }
  add() {
    this.model.exposures.push({
      id: crypto.randomUUID(),
      name: 'Example borrower',
      asset_class: 'business_loans_unlisted_equity',
      outstanding_amount: 1000000,
      denominator_type: 'total_equity_plus_debt',
      denominator_amount: 10000000,
      scope1_tco2e: 1000,
      scope2_tco2e: 200,
      scope3_tco2e: null,
      data_quality_score: 3,
      emissions_year: 2025,
      source: 'Example only — replace with verified borrower data',
    });
  }
  remove(i: number) {
    this.model.exposures.splice(i, 1);
  }
  changeClass(e: Exposure) {
    e.denominator_type = this.classes.find((c) => c.key === e.asset_class)!.denominator;
  }
  denominatorLabel(e: Exposure) {
    return this.classes.find((c) => c.key === e.asset_class)?.title;
  }
  load(p: Saved) {
    this.model = structuredClone(p.data);
    this.result.set(p.result);
  }
  refresh() {
    this.http
      .get<Saved[]>('/api/pcaf/portfolios')
      .subscribe({ next: (p) => this.saved.set(p), error: (e) => this.error.set(errorMessage(e)) });
  }
  calculate(save: boolean) {
    this.busy.set(true);
    this.error.set('');
    if (save)
      this.http.post<Saved>('/api/pcaf/portfolios', this.model).subscribe({
        next: (p) => {
          this.result.set(p.result);
          this.busy.set(false);
          this.refresh();
        },
        error: (e) => {
          this.busy.set(false);
          this.error.set(errorMessage(e));
        },
      });
    else
      this.http.post<Result>('/api/pcaf/calculate', this.model).subscribe({
        next: (r) => {
          this.result.set(r);
          this.busy.set(false);
        },
        error: (e) => {
          this.busy.set(false);
          this.error.set(errorMessage(e));
        },
      });
  }
}
