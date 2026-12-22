import { Injectable, inject, signal } from '@angular/core';
import { InventoryApi } from '../data-access/inventory.api';
import type { Line } from '../data-access/inventory.models';
import { errorMessage } from '../../../core/api/errors';

@Injectable()
export class LinesState {
  private readonly api = inject(InventoryApi);
  readonly lines = signal<Line[]>([]);
  readonly error = signal('');
  load(id: number): void {
    this.api.lines(id).subscribe({
      next: (lines) => this.lines.set(lines),
      error: (error: unknown) => this.error.set(errorMessage(error)),
    });
  }
}
