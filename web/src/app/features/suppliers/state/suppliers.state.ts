import { Injectable, inject, signal } from '@angular/core';
import { errorMessage } from '../../../core/api/errors';
import { SupplierBrowser } from '../data-access/supplier.browser';
import type { Observable } from 'rxjs';
import { InventoryApi } from '../../inventories/data-access/inventory.api';
import { SuppliersApi } from '../data-access/suppliers.api';
import type {
  SupplierRequest,
  Evidence,
  History,
  Preview,
  InvitationDraft,
  InventoryOption,
} from '../data-access/suppliers.models';
@Injectable()
export class SuppliersState {
  private readonly api = inject(SuppliersApi);
  private readonly inventoryApi = inject(InventoryApi);
  private readonly browser = inject(SupplierBrowser);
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
  readonly inventories = signal<InventoryOption[]>([]);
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
    this.api.requests().subscribe({
      next: (r) => this.requests.set(r),
      error: (e) => this.error.set(errorMessage(e)),
    });
  }
  invite() {
    this.busy.set(true);
    this.error.set('');
    this.link.set('');
    this.api.invite(this.model).subscribe({
      next: (r) => {
        this.link.set(this.browser.absoluteLink(r.portal_path));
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
    this.mutate(() =>
      this.api.review(r.id, {
        decision,
        note: this.notes[r.id],
        submission_id: r.current_submission_id,
        expected_version: r.version,
      }),
    );
  }
  revoke(id: number) {
    this.mutate(() => this.api.revoke(id));
  }
  redeliver(id: number) {
    this.error.set('');
    this.busy.set(true);
    this.api.redeliver(id).subscribe({
      next: (r) => {
        this.link.set(this.browser.absoluteLink(r.portal_path));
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
    this.api
      .evidence(r.id)
      .subscribe({ next: (f) => this.files.set(f), error: (e) => this.error.set(errorMessage(e)) });
    this.api.history(r.id).subscribe({
      next: (h) => this.history.set(h),
      error: (e) => this.error.set(errorMessage(e)),
    });
  }
  download(id: number, f: Evidence) {
    this.api.download(id, f.id).subscribe({
      next: (blob) => {
        this.browser.download(blob, f.filename);
      },
      error: (e) => this.error.set(errorMessage(e)),
    });
  }
  allocate(r: SupplierRequest) {
    this.allocationRequest.set(r);
    this.preview.set(null);
    this.error.set('');
    this.inventoryApi.inventories().subscribe({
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
    this.api.preview(r.id, body).subscribe({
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
    this.api
      .apply(r.id, { ...JSON.parse(this.previewInput), preview_token: p.preview_token })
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
    this.api.reverse(this.reverseRequestId, body).subscribe({
      next: (r) => {
        this.busy.set(false);
        this.notice.set(
          'Created reversal inventory snapshot #' + r.inventory_id + '. Prior snapshots retained.',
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
  mutate(send: () => Observable<unknown>) {
    this.busy.set(true);
    this.error.set('');
    send().subscribe({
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
  patchModel(patch: Partial<InvitationDraft>): void {
    Object.assign(this.model, patch);
  }
  setNote(id: number, value: string): void {
    this.notes[id] = value;
  }
}
