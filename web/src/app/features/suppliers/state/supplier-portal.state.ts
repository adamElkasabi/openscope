import { Injectable, inject, signal } from '@angular/core';
import { errorMessage } from '../../../core/api/errors';
import { SupplierBrowser } from '../data-access/supplier.browser';
import { SupplierPortalApi } from '../data-access/supplier-portal.api';
import { SupplierPortalCapability } from '../data-access/supplier-portal.capability';
import type { Portal, Submission } from '../data-access/supplier-portal.models';
import type { Evidence } from '../data-access/suppliers.models';
@Injectable()
export class SupplierPortalState {
  private readonly api = inject(SupplierPortalApi);
  private readonly capability = inject(SupplierPortalCapability);
  private readonly browser = inject(SupplierBrowser);
  private readonly token = this.capability.token;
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
    if (this.token) this.capability.clearFragment();
    this.refresh();
  }
  editable() {
    return ['invited', 'changes_requested'].includes(this.portal()?.status ?? '');
  }
  refresh() {
    if (!this.token) {
      this.error.set('Open the complete private invitation link supplied by your customer.');
      return;
    }
    this.api.request(this.token).subscribe({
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
    const selection = this.browser.uploadSelection(event);
    if (!selection) return;
    this.busy.set(true);
    this.error.set('');
    this.api.upload(this.token, selection.file).subscribe({
      next: () => {
        this.busy.set(false);
        selection.reset();
        this.notice.set(
          'Evidence quarantined. Ask your customer to run the scan worker, then refresh scan status.',
        );
        this.refresh();
      },
      error: (e) => {
        this.busy.set(false);
        selection.reset();
        this.error.set(errorMessage(e));
      },
    });
  }
  withdraw(f: Evidence) {
    this.api.withdraw(this.token, f.id).subscribe({
      next: () => {
        this.attach(f.id, false);
        this.refresh();
      },
      error: (e) => this.error.set(errorMessage(e)),
    });
  }
  download(f: Evidence) {
    this.api.download(this.token, f.id).subscribe({
      next: (blob) => {
        this.browser.download(blob, f.filename);
      },
      error: (e) => this.error.set(errorMessage(e)),
    });
  }
  submit() {
    this.busy.set(true);
    this.error.set('');
    this.api
      .submit(this.token, { ...this.model, evidence_url: this.evidenceUrl.trim() || null })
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
  patchModel(patch: Partial<Submission>): void {
    Object.assign(this.model, patch);
  }
}
