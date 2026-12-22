/** Transitional classification/planning/disclosure transport, removed through Steps 14c–14e. */
import { HttpClient } from '@angular/common/http';
import { Injectable, inject } from '@angular/core';
import type { Observable } from 'rxjs';
import { params } from './params';
import type {
  Run,
  RunLine,
  ReviewIn,
  Audit,
  ExportOut,
  Scenario,
  PathwayOut,
  DisclosureOut,
  DisclosureQuery,
} from './contracts';

@Injectable({ providedIn: 'root' })
export class ApiService {
  private readonly http = inject(HttpClient);
  private readonly base = '/api';

  runs(): Observable<Run[]> {
    return this.http.get<Run[]>(`${this.base}/classification-runs`);
  }

  run(id: number): Observable<Run> {
    return this.http.get<Run>(`${this.base}/classification-runs/${id}`);
  }

  runLines(id: number, status?: string | null): Observable<RunLine[]> {
    return this.http.get<RunLine[]>(`${this.base}/classification-runs/${id}/lines`, {
      params: params({ status }),
    });
  }

  uploadLedger(
    file: File,
    form: { name: string; threshold: number; use_llm: boolean; currency?: string },
  ): Observable<Run> {
    const body = new FormData();
    body.append('file', file);
    body.append('name', form.name);
    body.append('threshold', String(form.threshold));
    body.append('use_llm', String(form.use_llm));
    if (form.currency) body.append('currency', form.currency);
    return this.http.post<Run>(`${this.base}/classification-runs`, body);
  }

  review(runId: number, lineId: string, body: ReviewIn): Observable<RunLine> {
    return this.http.post<RunLine>(
      `${this.base}/classification-runs/${runId}/lines/${encodeURIComponent(lineId)}/review`,
      body,
    );
  }

  audit(runId: number): Observable<Audit[]> {
    return this.http.get<Audit[]>(`${this.base}/classification-runs/${runId}/audit`);
  }

  exportRun(runId: number, name: string): Observable<ExportOut> {
    return this.http.post<ExportOut>(`${this.base}/classification-runs/${runId}/export`, {
      name,
    });
  }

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
