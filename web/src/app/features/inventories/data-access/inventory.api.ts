import { HttpClient } from '@angular/common/http';
import { Injectable, inject } from '@angular/core';
import type { Observable } from 'rxjs';
import { params } from '../../../core/api/params';
import type { InventorySummary, InventoryDetail, Line, InventoryUpload } from './inventory.models';

@Injectable({ providedIn: 'root' })
export class InventoryApi {
  private readonly http = inject(HttpClient);
  private readonly base = '/api';
  inventories(): Observable<InventorySummary[]> {
    return this.http.get<InventorySummary[]>(`${this.base}/inventories`);
  }

  inventory(id: number): Observable<InventoryDetail> {
    return this.http.get<InventoryDetail>(`${this.base}/inventories/${id}`);
  }

  lines(id: number, scope?: number | null): Observable<Line[]> {
    return this.http.get<Line[]>(`${this.base}/inventories/${id}/lines`, {
      params: params({ scope }),
    });
  }

  uploadInventory(file: File, form: InventoryUpload): Observable<InventoryDetail> {
    const body = new FormData();
    body.append('file', file);
    body.append('name', form.name);
    body.append('gwp_set', form.gwp_set);
    if (form.reporting_year) body.append('reporting_year', String(form.reporting_year));
    if (form.derive_cat3) body.append('derive_cat3', 'true');
    return this.http.post<InventoryDetail>(`${this.base}/inventories`, body);
  }

  deleteInventory(id: number): Observable<void> {
    return this.http.delete<void>(`${this.base}/inventories/${id}`);
  }
}
