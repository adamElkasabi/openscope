import { HttpClient } from '@angular/common/http';
import { Injectable, inject } from '@angular/core';
import type { Observable } from 'rxjs';
import { params } from '../../../core/api/params';
import type { Scenario, PathwayOut } from './planning.models';
@Injectable({ providedIn: 'root' })
export class PlanningApi {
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
}
