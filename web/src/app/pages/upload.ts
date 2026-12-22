import { InventoryUploadForm } from '../features/inventories/components/upload-form';
import type { InventoryUploadRequest } from '../features/inventories/data-access/inventory.models';
import { RuntimeApi } from '../core/api/runtime.api';
import { InventoryApi } from '../features/inventories/data-access/inventory.api';
import { Component, inject, signal } from '@angular/core';
import { Router } from '@angular/router';

import { ApiService } from '../core/api/api.service';
import { Meta } from '../core/api/contracts';
import { errorMessage } from '../core/api/errors';
import { Notice } from '../shared/ui/ui';

@Component({
  selector: 'os-upload',
  imports: [Notice, InventoryUploadForm],
  template: `
    <h1 class="text-xl font-semibold">Upload data</h1>
    <p class="text-sm text-muted mb-5">CSV files up to 10 MB. Nothing leaves this server.</p>

    @if (error()) {
      <div class="mb-4">
        <os-notice kind="critical" title="Upload failed.">{{ error() }}</os-notice>
      </div>
    }

    <div class="grid gap-4 grid-cols-1 lg:grid-cols-2">
      <os-inventory-upload-form [busy]="busy()" (submitted)="uploadActivities($event)" />

      <form class="card p-5 space-y-3" (submit)="$event.preventDefault(); uploadLedger()">
        <h2 class="font-semibold">Purchase ledger → Scope 3 classification</h2>
        <p class="text-sm text-muted">
          An AP / GL export. Common ERP column names are recognised (<code class="text-xs"
            >Vendor, Memo, GL Code, Net Amount, Currency…</code
          >).
        </p>
        <label class="block text-sm"
          >Name
          <input
            class="input w-full mt-1"
            required
            [value]="runName()"
            (input)="runName.set($any($event.target).value)"
          />
        </label>
        <div class="flex gap-3">
          <label class="block text-sm"
            >Auto-accept confidence
            <input
              class="input mt-1 w-28 block"
              type="number"
              min="0"
              max="1"
              step="0.05"
              [value]="threshold()"
              (input)="threshold.set($any($event.target).valueAsNumber)"
            />
          </label>
          <label class="block text-sm"
            >Currency (if no column)
            <input
              class="input mt-1 w-24 block"
              maxlength="3"
              placeholder="USD"
              (input)="currency.set($any($event.target).value.toUpperCase())"
            />
          </label>
        </div>
        <label class="flex items-center gap-2 text-sm" [class.text-muted]="!meta()?.llm_enabled">
          <input
            type="checkbox"
            [disabled]="!meta()?.llm_enabled"
            [checked]="useLlm()"
            (change)="useLlm.set($any($event.target).checked)"
          />
          Classify remaining lines with Claude
          @if (!meta()?.llm_enabled) {
            <span class="text-xs">(not enabled on this server)</span>
          }
        </label>
        <input
          type="file"
          accept=".csv,text/csv"
          aria-label="Ledger CSV"
          required
          (change)="ledgerFile.set($any($event.target).files?.[0] ?? null)"
        />
        <div>
          <button class="btn btn-primary" type="submit" [disabled]="busy() || !ledgerFile()">
            Classify ledger
          </button>
        </div>
      </form>
    </div>
  `,
})
export class UploadPage {
  private readonly runtimeApi = inject(RuntimeApi);
  private readonly inventoryApi = inject(InventoryApi);
  private readonly api = inject(ApiService);
  private readonly router = inject(Router);

  protected readonly meta = signal<Meta | null>(null);
  protected readonly busy = signal(false);
  protected readonly error = signal('');

  protected readonly runName = signal('Purchase ledger');
  protected readonly threshold = signal(0.85);
  protected readonly currency = signal('');
  protected readonly useLlm = signal(false);
  protected readonly ledgerFile = signal<File | null>(null);

  constructor() {
    this.runtimeApi.meta().subscribe((m) => this.meta.set(m));
  }

  protected uploadActivities(request: InventoryUploadRequest): void {
    this.start();
    this.inventoryApi.uploadInventory(request.file, request.form).subscribe({
      next: (d) => this.done(['/overview', String(d.id)]),
      error: (e: unknown) => this.fail(e),
    });
  }

  protected uploadLedger(): void {
    const file = this.ledgerFile();
    if (!file) return;
    this.start();
    this.api
      .uploadLedger(file, {
        name: this.runName(),
        threshold: this.threshold(),
        use_llm: this.useLlm(),
        currency: this.currency() || undefined,
      })
      .subscribe({
        next: (r) => this.done(['/review', String(r.id)]),
        error: (e) => this.fail(e),
      });
  }

  private start(): void {
    this.busy.set(true);
    this.error.set('');
  }
  private done(route: string[]): void {
    this.busy.set(false);
    this.router.navigate(route);
  }
  private fail(e: unknown): void {
    this.busy.set(false);
    this.error.set(errorMessage(e));
  }
}
