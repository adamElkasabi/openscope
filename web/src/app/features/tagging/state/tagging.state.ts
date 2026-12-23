import { Injectable, inject, signal } from '@angular/core';
import { InventoryApi } from '../../inventories/data-access/inventory.api';
import { errorMessage } from '../../../core/api/errors';
import { TaggingApi } from '../data-access/tagging.api';
import { TaggingDownload } from '../data-access/tagging.download';
import type { InventorySummary, Catalog, Tagging, Validation } from '../data-access/tagging.models';
@Injectable()
export class TaggingState {
  private readonly inventoryApi = inject(InventoryApi);
  private readonly api = inject(TaggingApi);
  private readonly downloads = inject(TaggingDownload);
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
    this.api.catalog().subscribe({
      next: (c) => this.catalog.set(c),
      error: (e) => this.error.set(errorMessage(e)),
    });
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
    this.api.coverage(this.inventoryId, this.params()).subscribe({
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
    this.api.validate(this.inventoryId, this.params()).subscribe({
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
    this.api.download(this.inventoryId, bundle, this.params()).subscribe({
      next: (blob) => {
        this.downloads.save(blob, bundle);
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
