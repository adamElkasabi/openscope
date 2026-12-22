/** Transitional disclosure transport, removed in Step 14e. */
import { HttpClient } from '@angular/common/http';
import { Injectable, inject } from '@angular/core';
import type { Observable } from 'rxjs';
import { params } from './params';
import type { DisclosureOut, DisclosureQuery } from './contracts';

@Injectable({ providedIn: 'root' })
export class ApiService {
  private readonly http = inject(HttpClient);
  private readonly base = '/api';

  disclosure(inventoryId: number, q: DisclosureQuery): Observable<DisclosureOut> {
    return this.http.get<DisclosureOut>(`${this.base}/inventories/${inventoryId}/disclosure`, {
      params: params({ ...q }),
    });
  }

  disclosureExportUrl(
    inventoryId: number,
    q: DisclosureQuery,
    format: 'csv' | 'md' | 'json',
  ): string {
    const p = params({ ...q, format }).toString();
    return `${this.base}/inventories/${inventoryId}/disclosure/export?${p}`;
  }
}
