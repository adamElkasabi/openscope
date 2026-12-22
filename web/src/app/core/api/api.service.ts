/** Transitional planning/disclosure transport, removed through Steps 14d–14e. */
import { HttpClient } from '@angular/common/http';
import { Injectable, inject } from '@angular/core';
import type { Observable } from 'rxjs';
import { params } from './params';
import type { Scenario, PathwayOut, DisclosureOut, DisclosureQuery } from './contracts';

@Injectable({ providedIn: 'root' })
export class ApiService {
  private readonly http = inject(HttpClient);
  private readonly base = '/api';

  pathway(inventoryId: number, scenario: Scenario): Observable<PathwayOut> {
    return this.http.post<PathwayOut>(`${this.base}/inventories/${inventoryId}/pathway`, scenario);
  }

  targetsFile(
    inventoryId: number,
    scenario: Scenario,
    format: 'md' | 'csv' | 'json',
  ): Observable<Blob> {
    return this.http.post(`${this.base}/inventories/${inventoryId}/pathway/e1-4`, scenario, {
      params: params({ format }),
      responseType: 'blob',
    });
  }

  demoScenario(): Observable<Scenario> {
    return this.http.get<Scenario>(`${this.base}/pathway/demo-scenario`);
  }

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
