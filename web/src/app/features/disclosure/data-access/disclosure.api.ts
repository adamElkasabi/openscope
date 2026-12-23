import { HttpClient } from '@angular/common/http';
import { Injectable, inject } from '@angular/core';
import type { Observable } from 'rxjs';
import { params } from '../../../core/api/params';
import type { DisclosureOut, DisclosureQuery } from './disclosure.models';
@Injectable({ providedIn: 'root' })
export class DisclosureApi {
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
