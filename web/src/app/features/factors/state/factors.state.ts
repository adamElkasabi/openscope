import { Injectable, inject, signal } from '@angular/core';
import { FactorsApi } from '../data-access/factor.api';
import { FACTOR_PAGE_SIZE as PAGE } from '../data-access/factor.models';
import type { Factor } from '../data-access/factor.models';
import { errorMessage } from '../../../core/api/errors';

/** Per-route state. Retains existing completion-order and last-success/error behavior. */
@Injectable()
export class FactorsState {
  private readonly api = inject(FactorsApi);
  readonly q = signal('');
  readonly scope = signal('');
  readonly items = signal<Factor[]>([]);
  readonly total = signal(0);
  readonly offset = signal(0);
  readonly error = signal('');
  search(offset: number): void {
    this.api
      .factors({
        search: this.q(),
        scope: this.scope() ? Number(this.scope()) : null,
        limit: PAGE,
        offset,
      })
      .subscribe({
        next: (p) => {
          this.items.set(p.items);
          this.total.set(p.total);
          this.offset.set(offset);
          this.error.set('');
        },
        error: (e: unknown) => this.error.set(errorMessage(e)),
      });
  }
}
