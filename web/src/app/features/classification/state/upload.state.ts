import { Injectable, inject, signal } from '@angular/core';
import { RuntimeApi } from '../../../core/api/runtime.api';
import { errorMessage } from '../../../core/api/errors';
import { InventoryApi } from '../../inventories/data-access/inventory.api';
import { ClassificationApi } from '../data-access/classification.api';
import type {
  Meta,
  InventoryUploadRequest,
  LedgerUploadRequest,
} from '../data-access/classification.models';

/** Mixed-upload route composition: intentionally ONE busy/error pair for both forms. */
@Injectable()
export class UploadState {
  private readonly runtimeApi = inject(RuntimeApi);
  private readonly inventoryApi = inject(InventoryApi);
  private readonly api = inject(ClassificationApi);
  readonly meta = signal<Meta | null>(null);
  readonly busy = signal(false);
  readonly error = signal('');
  constructor() {
    this.runtimeApi.meta().subscribe((m) => this.meta.set(m));
  }
  uploadActivities(request: InventoryUploadRequest, onUploaded: (id: number) => void): void {
    this.start();
    this.inventoryApi.uploadInventory(request.file, request.form).subscribe({
      next: (d) => this.done(() => onUploaded(d.id)),
      error: (e: unknown) => this.fail(e),
    });
  }
  uploadLedger(request: LedgerUploadRequest, onUploaded: (id: number) => void): void {
    this.start();
    this.api.uploadLedger(request.file, request.form).subscribe({
      next: (r) => this.done(() => onUploaded(r.id)),
      error: (e: unknown) => this.fail(e),
    });
  }
  private start(): void {
    this.busy.set(true);
    this.error.set('');
  }
  private done(onComplete: () => void): void {
    this.busy.set(false);
    onComplete();
  }
  private fail(e: unknown): void {
    this.busy.set(false);
    this.error.set(errorMessage(e));
  }
}
